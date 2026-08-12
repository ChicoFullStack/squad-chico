from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml
from PIL import Image


SCRIPT_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(SCRIPT_DIR))

from evaluate_content import Evaluator  # noqa: E402


def base_content() -> dict:
    slides = []
    for index in range(1, 5):
        text = f"Reflexão objetiva para o slide {index}."
        if index == 4:
            text = "Salve este post para lembrar desta reflexão."
        slides.append(
            {
                "numero": index,
                "instrucao_visual": f"Cena mística escura número {index}.",
                "texto_alternativo": f"Composição escura com símbolo dourado representando a ideia do slide {index}.",
                "texto_imagem": text,
                "texto_legenda": "",
            }
        )
    return {
        "metadata": {
            "tom_de_voz": "misterioso-profundo",
            "natureza": "reflexao",
            "fontes": [],
        },
        "instagram_feed": {
            "slides": slides,
            "legenda_do_post": "Uma reflexão prática para observar durante o dia. #reflexao",
            "hashtags": ["#reflexao"],
        },
    }


def write_yaml_markdown(path: Path, data: dict) -> None:
    path.write_text(
        "```yaml\n" + yaml.safe_dump(data, allow_unicode=True, sort_keys=False) + "```\n",
        encoding="utf-8",
    )


def create_fixture(root: Path, size: tuple[int, int] = (1080, 1350)) -> tuple[Path, Path, Path]:
    content = root / "instagram-content.md"
    visual = root / "visual-assets.md"
    images = root / "images"
    images.mkdir()
    write_yaml_markdown(content, base_content())
    write_yaml_markdown(
        visual,
        {
            "visual_assets": {
                "prompts": [
                    {f"imagem_{index}": f"Prompt {index}", "foco_legibilidade": "Centro escuro e livre."}
                    for index in range(1, 5)
                ]
            }
        },
    )
    for index in range(1, 5):
        Image.new("RGB", size, "black").save(images / f"slide_{index:02d}.jpg", format="JPEG")
    return content, visual, images


def failed_ids(report: dict) -> set[str]:
    return {item["id"] for item in report["checks"] if not item["passed"]}


class ContentQualityTests(unittest.TestCase):
    def test_valid_publication_fixture_passes(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            content, visual, images = create_fixture(Path(temp))
            report = Evaluator(content, visual, images).evaluate()

        self.assertTrue(report["passed"])
        self.assertEqual(report["scope"], "publication")
        self.assertEqual(report["summary"]["errors"], 0)
        self.assertEqual(len(report["images"]), 4)
        self.assertEqual(len(report["input_fingerprint"]), 64)

    def test_text_only_scope_does_not_authorize_publication(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            content = root / "content.md"
            write_yaml_markdown(content, base_content())
            report = Evaluator(content, None, None).evaluate()

        self.assertTrue(report["passed"])
        self.assertEqual(report["scope"], "content")
        self.assertEqual(report["images"], [])

    def test_word_limit_and_multiple_ctas_fail(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            data = base_content()
            data["instagram_feed"]["slides"][1]["texto_imagem"] = "palavra " * 51
            data["instagram_feed"]["slides"][-1]["texto_imagem"] = "Salve e compartilhe este post."
            content = root / "content.md"
            write_yaml_markdown(content, data)
            report = Evaluator(content, None, None).evaluate()

        self.assertFalse(report["passed"])
        self.assertIn("SLIDE_2_WORD_LIMIT", failed_ids(report))
        self.assertIn("CTA_SINGLE", failed_ids(report))

    def test_domain_words_do_not_count_as_ctas(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            data = base_content()
            data["instagram_feed"]["slides"][-1]["texto_imagem"] = (
                "Entenda o significado do signo e salve para consultar depois."
            )
            content = root / "content.md"
            write_yaml_markdown(content, data)
            report = Evaluator(content, None, None).evaluate()

        self.assertTrue(report["passed"])
        self.assertNotIn("CTA_SINGLE", failed_ids(report))

    def test_accessibility_and_educational_sources_are_required(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            data = base_content()
            data["metadata"]["natureza"] = "educativo"
            data["instagram_feed"]["slides"][0]["texto_alternativo"] = "curto"
            content = root / "content.md"
            write_yaml_markdown(content, data)
            report = Evaluator(content, None, None).evaluate()

        self.assertIn("SLIDE_1_ALT_LENGTH", failed_ids(report))
        self.assertIn("EDUCATIONAL_SOURCES", failed_ids(report))

    def test_wrong_image_dimensions_fail(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            content, visual, images = create_fixture(Path(temp), size=(1080, 1080))
            report = Evaluator(content, visual, images).evaluate()

        self.assertFalse(report["passed"])
        self.assertIn("IMAGE_DIMENSIONS", failed_ids(report))

    def test_fingerprint_is_deterministic_and_changes_with_image(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            content, visual, images = create_fixture(Path(temp))
            first = Evaluator(content, visual, images).evaluate()["input_fingerprint"]
            second = Evaluator(content, visual, images).evaluate()["input_fingerprint"]
            Image.new("RGB", (1080, 1350), "purple").save(images / "slide_02.jpg", format="JPEG")
            changed = Evaluator(content, visual, images).evaluate()["input_fingerprint"]

        self.assertEqual(first, second)
        self.assertNotEqual(first, changed)

    def test_fingerprint_matches_publisher_implementation(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            content, visual, images = create_fixture(Path(temp))
            report = Evaluator(content, visual, images).evaluate()
            core_uri = (PROJECT_ROOT / "skills" / "instagram-publisher" / "scripts" / "publisher-core.js").as_uri()
            script = (
                f"import {{computePublicationFingerprint}} from '{core_uri}';"
                "const images=JSON.parse(process.env.QUALITY_IMAGE_PATHS);"
                "console.log(computePublicationFingerprint(process.env.QUALITY_CONTENT_PATH, images));"
            )
            environment = {
                **os.environ,
                "QUALITY_CONTENT_PATH": str(content),
                "QUALITY_IMAGE_PATHS": json.dumps([str(path) for path in sorted(images.glob("*.jpg"))]),
            }
            result = subprocess.run(
                ["node", "--input-type=module", "--eval", script],
                capture_output=True,
                text=True,
                check=False,
                env=environment,
            )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), report["input_fingerprint"])

    def test_cli_writes_machine_readable_report_and_returns_two_on_failure(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            data = base_content()
            data["metadata"]["tom_de_voz"] = "unknown"
            content = root / "content.md"
            report_path = root / "quality-report.json"
            write_yaml_markdown(content, data)
            result = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT_DIR / "evaluate_content.py"),
                    "--content",
                    str(content),
                    "--output",
                    str(report_path),
                ],
                capture_output=True,
                text=True,
                check=False,
            )

            written = json.loads(report_path.read_text(encoding="utf-8"))
        self.assertEqual(result.returncode, 2)
        self.assertFalse(written["passed"])
        self.assertIn("TONE_DECLARED", failed_ids(written))


if __name__ == "__main__":
    unittest.main()
