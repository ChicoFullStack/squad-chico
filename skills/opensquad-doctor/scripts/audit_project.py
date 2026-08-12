#!/usr/bin/env python3
"""Read-only structural auditor for Opensquad projects."""

from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError as exc:  # pragma: no cover - environment failure
    raise SystemExit("PyYAML is required: python -m pip install pyyaml") from exc


SEVERITY_RANK = {"critical": 4, "high": 3, "medium": 2, "low": 1}
SEVERITY_PENALTY = {"critical": 25, "high": 12, "medium": 5, "low": 2}
SUPPORTED_EXECUTIONS = {"inline", "subagent"}
NATIVE_SKILLS = {"web_search", "web_fetch"}
EXCLUDED_SCAN_PARTS = {
    ".git",
    ".cache",
    "__pycache__",
    "coverage",
    "dist",
    "node_modules",
    "playwright-report",
    "test-results",
}
FRONTMATTER_RE = re.compile(r"^---\s*\r?\n(.*?)\r?\n---\s*(?:\r?\n|$)", re.DOTALL)


@dataclass(frozen=True)
class Finding:
    id: str
    severity: str
    category: str
    title: str
    evidence: str
    remediation: str


class OpensquadDoctor:
    def __init__(self, project_root: Path):
        self.root = project_root.resolve()
        self.findings: list[Finding] = []
        self.pipeline_sizes: dict[str, int] = {}
        self.flat_squads: list[Path] = []

    def add(
        self,
        finding_id: str,
        severity: str,
        category: str,
        title: str,
        evidence: str,
        remediation: str,
    ) -> None:
        self.findings.append(
            Finding(finding_id, severity, category, title, evidence, remediation)
        )

    def relative(self, path: Path) -> str:
        try:
            return path.resolve().relative_to(self.root).as_posix()
        except ValueError:
            return str(path)

    def load_yaml(self, path: Path) -> Any:
        return yaml.safe_load(path.read_text(encoding="utf-8-sig"))

    def load_frontmatter(self, path: Path) -> dict[str, Any] | None:
        text = path.read_text(encoding="utf-8-sig")
        match = FRONTMATTER_RE.match(text)
        if not match:
            return None
        parsed = yaml.safe_load(match.group(1))
        return parsed if isinstance(parsed, dict) else None

    def audit(self) -> dict[str, Any]:
        self.check_project_shape()
        self.check_git_and_secrets()
        self.check_backups()
        self.check_dependency_manifests()
        self.check_squads()
        self.check_dashboard_contract()
        self.check_memory()
        self.check_outputs()
        return self.build_report()

    def check_project_shape(self) -> None:
        required = ["_opensquad", "skills", "squads"]
        missing = [name for name in required if not (self.root / name).is_dir()]
        if missing:
            self.add(
                "PROJECT_STRUCTURE_MISSING",
                "critical",
                "project",
                "A raiz não possui a estrutura mínima do Opensquad",
                f"Diretórios ausentes: {', '.join(missing)}",
                "Executar o auditor na raiz correta ou restaurar os diretórios obrigatórios.",
            )

    def check_git_and_secrets(self) -> None:
        git_dir = self.root / ".git"
        env_path = self.root / ".env"
        ignore_path = self.root / ".gitignore"

        if not git_dir.exists():
            self.add(
                "GIT_NOT_INITIALIZED",
                "high",
                "version-control",
                "O projeto não está versionado localmente",
                ".git não foi encontrado na raiz.",
                "Inicializar Git antes de alterações estruturais.",
            )
        else:
            result = subprocess.run(
                ["git", "rev-parse", "--verify", "HEAD"],
                cwd=self.root,
                capture_output=True,
                text=True,
                check=False,
            )
            if result.returncode != 0:
                self.add(
                    "GIT_BASELINE_COMMIT_MISSING",
                    "medium",
                    "version-control",
                    "O repositório ainda não possui um commit de baseline",
                    "git rev-parse --verify HEAD falhou.",
                    "Revisar arquivos ignorados e criar o primeiro commit antes de refatorar.",
                )

        if env_path.exists():
            if not ignore_path.exists():
                self.add(
                    "GITIGNORE_MISSING_WITH_ENV",
                    "critical",
                    "security",
                    ".env existe sem proteção de .gitignore",
                    ".env foi encontrado e .gitignore está ausente.",
                    "Criar .gitignore contendo .env antes de adicionar arquivos ao Git.",
                )
            else:
                rules = {
                    line.strip()
                    for line in ignore_path.read_text(encoding="utf-8").splitlines()
                    if line.strip() and not line.lstrip().startswith("#")
                }
                if ".env" not in rules and ".env*" not in rules and ".env.*" not in rules:
                    self.add(
                        "ENV_NOT_IGNORED",
                        "critical",
                        "security",
                        ".env não está coberto pelo .gitignore",
                        "Nenhuma regra .env, .env* ou .env.* foi encontrada.",
                        "Adicionar uma regra explícita para .env.",
                    )

        if git_dir.exists():
            tracked = subprocess.run(
                ["git", "ls-files", "--error-unmatch", ".env"],
                cwd=self.root,
                capture_output=True,
                text=True,
                check=False,
            )
            if tracked.returncode == 0:
                self.add(
                    "ENV_TRACKED_BY_GIT",
                    "critical",
                    "security",
                    ".env está rastreado pelo Git",
                    "git ls-files confirmou .env no índice.",
                    "Remover .env do índice, rotacionar segredos expostos e manter apenas .env.example.",
                )

    def check_backups(self) -> None:
        backups = [
            path
            for path in self.root.rglob("*.bak")
            if not EXCLUDED_SCAN_PARTS.intersection(path.parts)
        ]
        if backups:
            sample = ", ".join(self.relative(path) for path in backups[:3])
            self.add(
                "BACKUP_FILES_PRESENT",
                "low",
                "hygiene",
                f"Existem {len(backups)} arquivos .bak no workspace",
                f"Exemplos: {sample}",
                "Preservar pelo Git e remover backups redundantes em uma mudança separada.",
            )

    def check_dependency_manifests(self) -> None:
        for package_path in self.root.rglob("package.json"):
            if "node_modules" in package_path.parts:
                continue
            lock_path = package_path.with_name("package-lock.json")
            if not lock_path.exists():
                continue
            try:
                package = json.loads(package_path.read_text(encoding="utf-8-sig"))
                lock = json.loads(lock_path.read_text(encoding="utf-8-sig"))
            except (OSError, json.JSONDecodeError) as exc:
                self.add(
                    "DEPENDENCY_MANIFEST_INVALID",
                    "high",
                    "dependencies",
                    "Manifesto npm inválido",
                    f"{self.relative(package_path)}: {exc}",
                    "Corrigir o JSON e regenerar o lockfile de forma controlada.",
                )
                continue
            declared: dict[str, str] = {}
            for key in ("dependencies", "devDependencies", "optionalDependencies"):
                declared.update(package.get(key, {}) or {})
            locked_root = (lock.get("packages", {}).get("", {}) or {})
            locked_declared: dict[str, str] = {}
            for key in ("dependencies", "devDependencies", "optionalDependencies"):
                locked_declared.update(locked_root.get(key, {}) or {})
            drift = {
                name: (spec, locked_declared.get(name))
                for name, spec in declared.items()
                if locked_declared.get(name) != spec
            }
            if drift:
                details = ", ".join(
                    f"{name}: package={values[0]} lock={values[1]}"
                    for name, values in sorted(drift.items())
                )
                self.add(
                    "PACKAGE_LOCK_SPEC_DRIFT",
                    "medium",
                    "dependencies",
                    "package.json e package-lock.json declaram faixas diferentes",
                    f"{self.relative(package_path)} — {details}",
                    "Executar npm install de forma consciente e revisar o diff do lockfile.",
                )

    def check_squads(self) -> None:
        squads_dir = self.root / "squads"
        if not squads_dir.is_dir():
            return
        for squad_dir in sorted(path for path in squads_dir.iterdir() if path.is_dir()):
            squad_yaml = squad_dir / "squad.yaml"
            pipeline_yaml = squad_dir / "pipeline" / "pipeline.yaml"
            if not squad_yaml.exists():
                self.add(
                    "SQUAD_CONFIG_MISSING",
                    "high",
                    "squad",
                    "Diretório de squad sem squad.yaml",
                    self.relative(squad_dir),
                    "Adicionar squad.yaml ou remover o diretório inválido após revisão.",
                )
                continue
            try:
                raw_config = self.load_yaml(squad_yaml)
            except (OSError, yaml.YAMLError) as exc:
                self.add(
                    "SQUAD_CONFIG_INVALID",
                    "critical",
                    "squad",
                    "squad.yaml inválido",
                    f"{self.relative(squad_yaml)}: {exc}",
                    "Corrigir o YAML antes de executar o squad.",
                )
                continue
            if not isinstance(raw_config, dict):
                continue
            nested = raw_config.get("squad")
            config = nested if isinstance(nested, dict) else raw_config
            if not isinstance(nested, dict):
                self.flat_squads.append(squad_yaml)
            self.check_skill_dependencies(squad_dir, config)
            party = self.load_party(squad_dir)
            self.check_agents(squad_dir, party)
            self.check_pipeline(squad_dir, pipeline_yaml, party)
            self.check_state(squad_dir)

    def check_skill_dependencies(self, squad_dir: Path, config: dict[str, Any]) -> None:
        for skill in config.get("skills", []) or []:
            if not isinstance(skill, str) or skill in NATIVE_SKILLS:
                continue
            skill_file = self.root / "skills" / skill / "SKILL.md"
            if not skill_file.exists():
                self.add(
                    "SQUAD_SKILL_MISSING",
                    "critical",
                    "skills",
                    "O squad declara uma skill não instalada",
                    f"{squad_dir.name}: {skill}",
                    f"Instalar a skill {skill} ou remover a referência após revisar o requisito.",
                )

    def load_party(self, squad_dir: Path) -> dict[str, dict[str, str]]:
        party_path = squad_dir / "squad-party.csv"
        if not party_path.exists():
            self.add(
                "SQUAD_PARTY_MISSING",
                "critical",
                "agents",
                "O squad não possui squad-party.csv",
                self.relative(party_path),
                "Criar o manifesto dos agentes.",
            )
            return {}
        with party_path.open(encoding="utf-8-sig", newline="") as handle:
            return {
                row["id"]: row
                for row in csv.DictReader(handle)
                if row.get("id")
            }

    def check_agents(self, squad_dir: Path, party: dict[str, dict[str, str]]) -> None:
        for agent_id, row in party.items():
            raw_path = (row.get("path") or "").replace("./", "")
            agent_path = squad_dir / raw_path
            if not agent_path.exists():
                self.add(
                    "AGENT_FILE_MISSING",
                    "critical",
                    "agents",
                    "Agente listado sem arquivo",
                    f"{squad_dir.name}/{agent_id}: {self.relative(agent_path)}",
                    "Criar o arquivo do agente ou corrigir squad-party.csv.",
                )
                continue
            try:
                metadata = self.load_frontmatter(agent_path)
            except (OSError, yaml.YAMLError) as exc:
                metadata = None
                self.add(
                    "AGENT_FRONTMATTER_INVALID",
                    "high",
                    "agents",
                    "Frontmatter de agente inválido",
                    f"{self.relative(agent_path)}: {exc}",
                    "Corrigir o frontmatter YAML.",
                )
            if metadata is None:
                self.add(
                    "AGENT_FRONTMATTER_MISSING",
                    "high",
                    "agents",
                    "Agente sem frontmatter operacional",
                    self.relative(agent_path),
                    "Adicionar id, name, execution, skills e tasks quando aplicável.",
                )

    def check_pipeline(
        self,
        squad_dir: Path,
        pipeline_path: Path,
        party: dict[str, dict[str, str]],
    ) -> None:
        if not pipeline_path.exists():
            self.add(
                "PIPELINE_CONFIG_MISSING",
                "critical",
                "pipeline",
                "O squad não possui pipeline.yaml",
                self.relative(pipeline_path),
                "Criar a definição do pipeline.",
            )
            return
        try:
            pipeline = self.load_yaml(pipeline_path)
        except (OSError, yaml.YAMLError) as exc:
            self.add(
                "PIPELINE_CONFIG_INVALID",
                "critical",
                "pipeline",
                "pipeline.yaml inválido",
                f"{self.relative(pipeline_path)}: {exc}",
                "Corrigir o YAML antes de executar o squad.",
            )
            return
        step_names = pipeline.get("steps", []) if isinstance(pipeline, dict) else []
        if not isinstance(step_names, list):
            step_names = []
        self.pipeline_sizes[squad_dir.name] = len(step_names)
        steps: list[tuple[str, Path, dict[str, Any]]] = []
        for step_name in step_names:
            step_path = squad_dir / "pipeline" / "steps" / f"{step_name}.md"
            if not step_path.exists():
                self.add(
                    "PIPELINE_STEP_MISSING",
                    "critical",
                    "pipeline",
                    "Etapa declarada sem arquivo",
                    f"{squad_dir.name}: {step_name}",
                    "Criar o arquivo da etapa ou remover a referência do pipeline.",
                )
                continue
            try:
                meta = self.load_frontmatter(step_path) or {}
            except (OSError, yaml.YAMLError) as exc:
                self.add(
                    "PIPELINE_STEP_FRONTMATTER_INVALID",
                    "critical",
                    "pipeline",
                    "Frontmatter de etapa inválido",
                    f"{self.relative(step_path)}: {exc}",
                    "Corrigir o YAML da etapa.",
                )
                meta = {}
            steps.append((str(step_name), step_path, meta))

        outputs: dict[str, int] = {}
        for index, (_, _, meta) in enumerate(steps):
            raw_output = meta.get("outputFile")
            output_files = [raw_output] if isinstance(raw_output, str) else (
                [item for item in raw_output if isinstance(item, str)]
                if isinstance(raw_output, list)
                else []
            )
            for output in output_files:
                outputs[output.replace("\\", "/")] = index

        for index, (step_name, step_path, meta) in enumerate(steps):
            step_type = meta.get("type")
            execution = meta.get("execution")
            if step_type != "checkpoint" and execution not in SUPPORTED_EXECUTIONS:
                self.add(
                    "PIPELINE_STEP_UNSUPPORTED_EXECUTOR",
                    "critical",
                    "pipeline",
                    "Etapa sem modo de execução suportado",
                    f"{self.relative(step_path)}: type={step_type!r}, execution={execution!r}",
                    "Usar type: checkpoint ou execution: inline/subagent e declarar agent.",
                )
            agent = meta.get("agent")
            if isinstance(agent, str) and agent not in party:
                self.add(
                    "PIPELINE_AGENT_UNKNOWN",
                    "critical",
                    "pipeline",
                    "Etapa referencia agente fora do squad-party.csv",
                    f"{step_name}: {agent}",
                    "Adicionar o agente ao manifesto ou corrigir a etapa.",
                )
            if "assignee" in meta and "agent" not in meta:
                self.add(
                    "PIPELINE_ASSIGNEE_WITHOUT_AGENT",
                    "high",
                    "pipeline",
                    "Etapa usa assignee sem o contrato agent/execution",
                    f"{step_name}: assignee={meta.get('assignee')}",
                    "Migrar a etapa para agent e execution suportados.",
                )
            raw_input = meta.get("inputFile")
            input_files = [raw_input] if isinstance(raw_input, str) else (
                [item for item in raw_input if isinstance(item, str)]
                if isinstance(raw_input, list)
                else []
            )
            for input_file in input_files:
                normalized = input_file.replace("\\", "/")
                producer = outputs.get(normalized)
                if producer is None and "/output/" in normalized:
                    self.add(
                        "PIPELINE_INPUT_WITHOUT_PRODUCER",
                        "high",
                        "pipeline",
                        "Entrada de output não possui produtor declarado",
                        f"{step_name}: {input_file}",
                        "Declarar um outputFile anterior ou tornar a entrada um checkpoint explícito.",
                    )
                elif producer is not None and producer > index:
                    self.add(
                        "PIPELINE_INPUT_PRODUCED_LATER",
                        "critical",
                        "pipeline",
                        "Uma etapa consome um arquivo produzido apenas mais tarde",
                        f"{step_name} consome {input_file}; produtor está na posição {producer + 1}",
                        "Reordenar o checkpoint/produtor antes do consumidor.",
                    )

    def check_state(self, squad_dir: Path) -> None:
        state_path = squad_dir / "state.json"
        if not state_path.exists():
            return
        try:
            state = json.loads(state_path.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError) as exc:
            self.add(
                "STATE_INVALID_JSON",
                "critical",
                "state",
                "state.json inválido",
                f"{self.relative(state_path)}: {exc}",
                "Restaurar o estado a partir do contrato do runner.",
            )
            return
        step = state.get("step", {}) if isinstance(state, dict) else {}
        expected_total = self.pipeline_sizes.get(squad_dir.name)
        if expected_total is not None and step.get("total") != expected_total:
            self.add(
                "STATE_PIPELINE_TOTAL_MISMATCH",
                "high",
                "state",
                "state.json e pipeline divergem no total de etapas",
                f"{squad_dir.name}: state={step.get('total')} pipeline={expected_total}",
                "Reinicializar o estado a partir do pipeline atual.",
            )
        if state.get("status") == "idle" and state.get("startedAt"):
            self.add(
                "STATE_IDLE_WITH_START_TIME",
                "medium",
                "state",
                "Squad idle mantém startedAt preenchido",
                f"{self.relative(state_path)}: startedAt={state.get('startedAt')}",
                "Limpar startedAt ao encerrar ou preservar um completedAt separado.",
            )
        if step.get("current") == 0 and step.get("label"):
            self.add(
                "STATE_ZERO_WITH_STEP_LABEL",
                "low",
                "state",
                "Estado inicial aponta para uma etapa nominal",
                f"{self.relative(state_path)}: label={step.get('label')}",
                "Usar label vazio quando current for zero.",
            )

    def check_dashboard_contract(self) -> None:
        watcher = self.root / "dashboard" / "src" / "plugin" / "squadWatcher.ts"
        if not watcher.exists() or not self.flat_squads:
            return
        text = watcher.read_text(encoding="utf-8-sig")
        if "parsed?.squad" in text:
            evidence = ", ".join(self.relative(path) for path in self.flat_squads)
            self.add(
                "DASHBOARD_SQUAD_SCHEMA_MISMATCH",
                "high",
                "dashboard",
                "Dashboard espera squad aninhado, mas existem configurações planas",
                f"squadWatcher usa parsed?.squad; configs planas: {evidence}",
                "Normalizar o schema ou aceitar explicitamente ambos os formatos no dashboard.",
            )

    def check_memory(self) -> None:
        for runs_path in self.root.glob("squads/*/_memory/runs.md"):
            text = runs_path.read_text(encoding="utf-8-sig")
            if "System.Object[]" in text:
                self.add(
                    "MEMORY_SERIALIZATION_ARTIFACT",
                    "high",
                    "memory",
                    "Histórico de runs contém artefatos de serialização",
                    self.relative(runs_path),
                    "Corrigir a escrita tabular e reconstruir as linhas afetadas a partir dos runs.",
                )

    def check_outputs(self) -> None:
        for output_dir in self.root.glob("squads/*/output"):
            runs = sorted(path for path in output_dir.iterdir() if path.is_dir())
            if not runs:
                continue
            latest = runs[-1]
            files = [path for path in latest.rglob("*") if path.is_file()]
            if files and not (latest / "state.json").exists():
                self.add(
                    "LATEST_RUN_WITHOUT_STATE",
                    "medium",
                    "runs",
                    "A execução mais recente possui artefatos sem estado próprio",
                    self.relative(latest),
                    "Persistir state.json dentro do run ou registrar claramente a interrupção.",
                )
            images = [path for path in files if path.suffix.lower() in {".jpg", ".jpeg", ".png"}]
            reviews = [path for path in files if path.name == "review-report.md"]
            if images and not reviews:
                self.add(
                    "LATEST_IMAGES_WITHOUT_REVIEW",
                    "medium",
                    "runs",
                    "Imagens recentes não possuem relatório de revisão",
                    f"{self.relative(latest)}: {len(images)} imagem(ns)",
                    "Executar revisão textual e visual antes da aprovação ou publicação.",
                )

    def build_report(self) -> dict[str, Any]:
        ordered = sorted(
            self.findings,
            key=lambda finding: (-SEVERITY_RANK[finding.severity], finding.id, finding.evidence),
        )
        summary = Counter(finding.severity for finding in ordered)
        score = max(
            0,
            100 - sum(SEVERITY_PENALTY[finding.severity] for finding in ordered),
        )
        worst = max((SEVERITY_RANK[item.severity] for item in ordered), default=0)
        health = "critical" if worst >= 4 else "degraded" if worst >= 2 else "healthy"
        return {
            "schema_version": "1.0",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "project_root": str(self.root),
            "health": health,
            "score": score,
            "summary": {level: summary.get(level, 0) for level in SEVERITY_RANK},
            "findings": [asdict(finding) for finding in ordered],
        }


def render_markdown(report: dict[str, Any]) -> str:
    summary = report["summary"]
    lines = [
        "# Opensquad Health Report",
        "",
        f"- Health: **{report['health']}**",
        f"- Score: **{report['score']}/100**",
        f"- Root: `{report['project_root']}`",
        f"- Generated: `{report['generated_at']}`",
        "",
        "| Severity | Count |",
        "|:--|--:|",
    ]
    for severity in ("critical", "high", "medium", "low"):
        lines.append(f"| {severity} | {summary[severity]} |")
    if not report["findings"]:
        lines.extend(["", "No findings."])
        return "\n".join(lines) + "\n"
    lines.extend(["", "## Findings", ""])
    for finding in report["findings"]:
        lines.extend(
            [
                f"### [{finding['severity'].upper()}] {finding['id']}",
                "",
                finding["title"],
                "",
                f"- Category: `{finding['category']}`",
                f"- Evidence: {finding['evidence']}",
                f"- Remediation: {finding['remediation']}",
                "",
            ]
        )
    return "\n".join(lines)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_root", nargs="?", default=".")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    parser.add_argument("--output", type=Path)
    parser.add_argument(
        "--fail-on",
        choices=("none", "critical", "high", "medium", "low"),
        default="none",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    report = OpensquadDoctor(Path(args.project_root)).audit()
    rendered = (
        json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        if args.format == "json"
        else render_markdown(report)
    )
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)
    if args.fail_on != "none":
        threshold = SEVERITY_RANK[args.fail_on]
        if any(SEVERITY_RANK[item["severity"]] >= threshold for item in report["findings"]):
            return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
