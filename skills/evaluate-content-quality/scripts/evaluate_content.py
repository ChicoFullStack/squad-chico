#!/usr/bin/env python3
"""Deterministic quality checks for Instagram carousel publication inputs."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

try:
    import yaml
    from PIL import Image
except ImportError as exc:  # pragma: no cover
    raise SystemExit("PyYAML and Pillow are required: python -m pip install -r requirements-dev.txt") from exc


SCHEMA_VERSION = "1.0"
FENCED_YAML_RE = re.compile(r"`{1,3}ya?ml\s*(.*?)`{1,3}", re.DOTALL | re.IGNORECASE)
WORD_RE = re.compile(r"\b[\wÀ-ÿ]+(?:[-'][\wÀ-ÿ]+)?\b", re.UNICODE)
CTA_RE = re.compile(
    r"\b(salve|salvar|comente|comentar|compartilhe|compartilhar|siga|seguir|clique|clicar|envie|enviar|responda|responder)\b",
    re.IGNORECASE,
)
ALLOWED_TONES = {
    "inspirador-etereo",
    "autoritario-estoico",
    "misterioso-profundo",
    "provocativo-disruptivo",
    "educativo-pratico",
    "descontraido-moderno",
}
ALLOWED_NATURES = {"reflexao", "opiniao", "educativo"}
PROHIBITED_PHRASES = {
    "alta performance",
    "arrasta pra cima",
    "bora pra cima",
    "hack infalivel",
    "mindset vencedor",
    "segredo do sucesso",
}


@dataclass(frozen=True)
class Check:
    id: str
    level: str
    passed: bool
    message: str
    evidence: str


def normalize(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value)
    return "".join(char for char in decomposed if not unicodedata.combining(char)).lower()


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def load_yaml_document(path: Path) -> tuple[dict[str, Any], bytes]:
    raw = path.read_bytes()
    text = raw.decode("utf-8-sig")
    match = FENCED_YAML_RE.search(text)
    candidate = match.group(1) if match else text
    parsed = yaml.safe_load(candidate)
    if not isinstance(parsed, dict):
        raise ValueError(f"YAML root must be an object: {path}")
    return parsed, raw


def publication_fingerprint(content: bytes, images: list[Path]) -> str:
    digest = hashlib.sha256()
    digest.update(b"content\0")
    digest.update(content)
    for path in sorted(images, key=lambda item: item.name.lower()):
        digest.update(b"\0image\0")
        digest.update(path.name.encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
    return digest.hexdigest()


class Evaluator:
    def __init__(self, content: Path, visual_assets: Path | None, images_dir: Path | None):
        self.content_path = content.resolve()
        self.visual_assets_path = visual_assets.resolve() if visual_assets else None
        self.images_dir = images_dir.resolve() if images_dir else None
        self.checks: list[Check] = []

    def check(self, check_id: str, passed: bool, message: str, evidence: str, level: str = "error") -> None:
        self.checks.append(Check(check_id, level, passed, message, evidence))

    def evaluate(self) -> dict[str, Any]:
        data, content_bytes = load_yaml_document(self.content_path)
        metadata = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}
        feed = data.get("instagram_feed") if isinstance(data.get("instagram_feed"), dict) else {}
        slides = feed.get("slides") if isinstance(feed.get("slides"), list) else []
        slides = [item for item in slides if isinstance(item, dict)]
        caption = feed.get("legenda_do_post") if isinstance(feed.get("legenda_do_post"), str) else ""

        self.check("SLIDE_COUNT", 4 <= len(slides) <= 6, "Carousel must contain 4-6 slides.", str(len(slides)))
        numbers = [slide.get("numero") for slide in slides]
        self.check("SLIDE_SEQUENCE", numbers == list(range(1, len(slides) + 1)), "Slide numbers must be sequential.", repr(numbers))

        all_text: list[str] = [caption]
        for index, slide in enumerate(slides, start=1):
            text = slide.get("texto_imagem") if isinstance(slide.get("texto_imagem"), str) else ""
            visual = slide.get("instrucao_visual") if isinstance(slide.get("instrucao_visual"), str) else ""
            alt = slide.get("texto_alternativo") if isinstance(slide.get("texto_alternativo"), str) else ""
            all_text.append(text)
            words = WORD_RE.findall(text)
            self.check(f"SLIDE_{index}_TEXT", bool(text.strip()), "Slide text is required.", f"slide={index}")
            self.check(f"SLIDE_{index}_WORD_LIMIT", 1 <= len(words) <= 50, "Slide text must contain at most 50 words.", f"slide={index}; words={len(words)}")
            self.check(f"SLIDE_{index}_VISUAL", bool(visual.strip()), "Visual instruction is required.", f"slide={index}")
            self.check(f"SLIDE_{index}_ALT_LENGTH", 20 <= len(alt.strip()) <= 200, "Alternative text must contain 20-200 characters.", f"slide={index}; chars={len(alt.strip())}")
            self.check(f"SLIDE_{index}_ALT_DISTINCT", bool(alt.strip()) and normalize(alt) != normalize(text), "Alternative text must describe the visual instead of copying exposed text.", f"slide={index}")

        last_text = str(slides[-1].get("texto_imagem", "")) if slides else ""
        ctas = CTA_RE.findall(normalize(last_text))
        self.check("CTA_SINGLE", len(ctas) == 1, "Last slide must contain exactly one CTA action.", f"actions={ctas}")
        self.check("CAPTION_LENGTH", 1 <= len(caption) <= 2200, "Caption must contain 1-2200 characters.", f"chars={len(caption)}")

        tone = metadata.get("tom_de_voz") if isinstance(metadata.get("tom_de_voz"), str) else ""
        nature = metadata.get("natureza") if isinstance(metadata.get("natureza"), str) else ""
        self.check("TONE_DECLARED", tone in ALLOWED_TONES, "A supported tone must be declared.", tone or "missing")
        self.check("NATURE_DECLARED", nature in ALLOWED_NATURES, "A supported content nature must be declared.", nature or "missing")
        normalized_text = normalize("\n".join(all_text))
        found_phrases = sorted(phrase for phrase in PROHIBITED_PHRASES if phrase in normalized_text)
        self.check("TONE_ANTI_PATTERNS", not found_phrases, "Generic coaching/corporate anti-patterns are prohibited.", repr(found_phrases))

        sources = metadata.get("fontes") if isinstance(metadata.get("fontes"), list) else []
        valid_sources = 0
        for source in sources:
            if not isinstance(source, dict):
                continue
            title = source.get("titulo")
            url = source.get("url")
            parsed = urlparse(url) if isinstance(url, str) else None
            if isinstance(title, str) and title.strip() and parsed and parsed.scheme == "https" and parsed.netloc:
                valid_sources += 1
        self.check("SOURCES_FORMAT", valid_sources == len(sources), "Every source must have a title and HTTPS URL.", f"valid={valid_sources}; total={len(sources)}")
        self.check("EDUCATIONAL_SOURCES", nature != "educativo" or valid_sources > 0, "Educational content requires at least one source.", f"nature={nature}; valid={valid_sources}")

        images: list[Path] = []
        image_records: list[dict[str, Any]] = []
        scope = "content"
        if self.images_dir is not None or self.visual_assets_path is not None:
            scope = "publication"
            self.evaluate_visual_assets(slides)
            images, image_records = self.evaluate_images(slides)

        counts = Counter(check.level for check in self.checks if not check.passed)
        passed = counts["error"] == 0
        return {
            "checks": [asdict(item) for item in self.checks],
            "content_sha256": sha256_bytes(content_bytes),
            "images": image_records,
            "input_fingerprint": publication_fingerprint(content_bytes, images),
            "normalized": {
                "caption": caption,
                "nature": nature,
                "slide_count": len(slides),
                "tone": tone,
            },
            "passed": passed,
            "schema_version": SCHEMA_VERSION,
            "scope": scope,
            "summary": {
                "checks": len(self.checks),
                "errors": counts["error"],
                "warnings": counts["warning"],
            },
        }

    def evaluate_visual_assets(self, slides: list[dict[str, Any]]) -> None:
        if self.visual_assets_path is None or not self.visual_assets_path.is_file():
            self.check("VISUAL_ASSETS_FILE", False, "Visual assets file is required for publication scope.", str(self.visual_assets_path))
            return
        try:
            data, _ = load_yaml_document(self.visual_assets_path)
        except (OSError, UnicodeError, ValueError, yaml.YAMLError) as exc:
            self.check("VISUAL_ASSETS_PARSE", False, "Visual assets YAML is invalid.", str(exc))
            return
        visual = data.get("visual_assets") if isinstance(data.get("visual_assets"), dict) else {}
        prompts = visual.get("prompts") if isinstance(visual.get("prompts"), list) else []
        valid = sum(
            1
            for item in prompts
            if isinstance(item, dict)
            and isinstance(item.get("foco_legibilidade"), str)
            and bool(item["foco_legibilidade"].strip())
        )
        self.check("VISUAL_PROMPT_COUNT", len(prompts) == len(slides), "Visual assets must contain one prompt per slide.", f"prompts={len(prompts)}; slides={len(slides)}")
        self.check("VISUAL_LEGIBILITY", valid == len(prompts) and bool(prompts), "Every visual prompt must define legibility focus.", f"valid={valid}; prompts={len(prompts)}")

    def evaluate_images(self, slides: list[dict[str, Any]]) -> tuple[list[Path], list[dict[str, Any]]]:
        if self.images_dir is None or not self.images_dir.is_dir():
            self.check("IMAGES_DIRECTORY", False, "Images directory is required for publication scope.", str(self.images_dir))
            return [], []
        images = sorted(
            (path for path in self.images_dir.iterdir() if path.is_file() and path.suffix.lower() in {".jpg", ".jpeg"}),
            key=lambda item: item.name.lower(),
        )
        self.check("IMAGE_COUNT", len(images) == len(slides), "There must be one JPEG per slide.", f"images={len(images)}; slides={len(slides)}")
        records: list[dict[str, Any]] = []
        valid_names = True
        valid_dimensions = True
        valid_formats = True
        for index, path in enumerate(images, start=1):
            valid_names = valid_names and path.stem.lower() == f"slide_{index:02d}"
            try:
                with Image.open(path) as image:
                    width, height = image.size
                    image_format = image.format
            except (OSError, ValueError):
                width, height, image_format = 0, 0, None
            valid_dimensions = valid_dimensions and (width, height) == (1080, 1350)
            valid_formats = valid_formats and image_format == "JPEG"
            records.append(
                {
                    "filename": path.name,
                    "format": image_format,
                    "height": height,
                    "sha256": sha256_bytes(path.read_bytes()),
                    "width": width,
                }
            )
        self.check("IMAGE_NAMES", valid_names and bool(images), "Images must be sequentially named slide_01.jpg, slide_02.jpg, ...", repr([path.name for path in images]))
        self.check("IMAGE_DIMENSIONS", valid_dimensions and bool(images), "Every image must be 1080x1350.", repr([(item["filename"], item["width"], item["height"]) for item in records]))
        self.check("IMAGE_FORMAT", valid_formats and bool(images), "Every image must be a valid JPEG.", repr([(item["filename"], item["format"]) for item in records]))
        return images, records


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Content Quality Report",
        "",
        f"- Result: **{'PASS' if report['passed'] else 'FAIL'}**",
        f"- Scope: `{report['scope']}`",
        f"- Checks: {report['summary']['checks']}",
        f"- Errors: {report['summary']['errors']}",
        f"- Warnings: {report['summary']['warnings']}",
        f"- Fingerprint: `{report['input_fingerprint']}`",
        "",
    ]
    for check in report["checks"]:
        if check["passed"]:
            continue
        lines.append(f"- [{check['level'].upper()}] {check['id']}: {check['message']} ({check['evidence']})")
    return "\n".join(lines) + "\n"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--content", type=Path, required=True)
    parser.add_argument("--visual-assets", type=Path)
    parser.add_argument("--images-dir", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--format", choices=("json", "markdown"), default="json")
    parser.add_argument("--fail-on", choices=("none", "error", "warning"), default="error")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = parse_args(argv)
    try:
        report = Evaluator(args.content, args.visual_assets, args.images_dir).evaluate()
    except (OSError, UnicodeError, ValueError, yaml.YAMLError) as exc:
        report = {
            "passed": False,
            "schema_version": SCHEMA_VERSION,
            "scope": "invalid",
            "summary": {"checks": 0, "errors": 1, "warnings": 0},
            "error": str(exc),
        }
    output = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n" if args.format == "json" else render_markdown(report)
    sys.stdout.write(output)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if args.fail_on == "none":
        return 0
    if args.fail_on == "warning" and (report["summary"]["errors"] or report["summary"]["warnings"]):
        return 2
    return 2 if args.fail_on == "error" and report["summary"]["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
