#!/usr/bin/env python3
"""Static contract validator for Opensquad pipelines."""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable

try:
    import yaml
except ImportError as exc:  # pragma: no cover
    raise SystemExit("PyYAML is required: python -m pip install pyyaml") from exc


FRONTMATTER_RE = re.compile(r"^---\s*\r?\n(.*?)\r?\n---\s*(?:\r?\n|$)", re.DOTALL)
CONTEXT_RE = re.compile(r"^## Context Loading\s*$\r?\n(.*?)(?=^##\s|\Z)", re.DOTALL | re.MULTILINE)
OUTPUT_PATH_RE = re.compile(r"squads/[A-Za-z0-9._-]+/output/[A-Za-z0-9._/{}/-]+")
SUPPORTED_EXECUTIONS = {"inline", "subagent"}
SUPPORTED_EXTERNAL_ACTIONS = {"network", "publication", "script_execution"}
LEVEL_RANK = {"error": 2, "warning": 1}


@dataclass(frozen=True)
class Issue:
    code: str
    level: str
    squad: str
    step: str | None
    message: str
    evidence: str
    remediation: str


@dataclass
class Step:
    name: str
    path: Path
    metadata: dict[str, Any]
    body: str


class PipelineValidator:
    def __init__(self, project_root: Path, selected_squad: str | None = None):
        self.root = project_root.resolve()
        self.selected_squad = selected_squad
        self.issues: list[Issue] = []
        self.checked_squads: list[str] = []

    def add(
        self,
        code: str,
        level: str,
        squad: str,
        step: str | None,
        message: str,
        evidence: str,
        remediation: str,
    ) -> None:
        self.issues.append(Issue(code, level, squad, step, message, evidence, remediation))

    @staticmethod
    def load_yaml(path: Path) -> Any:
        return yaml.safe_load(path.read_text(encoding="utf-8-sig"))

    @staticmethod
    def parse_markdown(path: Path) -> tuple[dict[str, Any] | None, str]:
        text = path.read_text(encoding="utf-8-sig")
        match = FRONTMATTER_RE.match(text)
        if not match:
            return None, text
        parsed = yaml.safe_load(match.group(1))
        metadata = parsed if isinstance(parsed, dict) else None
        return metadata, text[match.end() :]

    @staticmethod
    def values(value: Any) -> list[str]:
        if isinstance(value, str):
            return [value]
        if isinstance(value, list):
            return [item for item in value if isinstance(item, str)]
        return []

    @staticmethod
    def normalize_path(value: str) -> str:
        return value.replace("\\", "/").strip("`'\".,:;()[]")

    def validate(self) -> dict[str, Any]:
        squads_dir = self.root / "squads"
        if not squads_dir.is_dir():
            self.add(
                "SQUADS_DIRECTORY_MISSING",
                "error",
                self.selected_squad or "*",
                None,
                "Diretório squads não encontrado.",
                str(squads_dir),
                "Executar na raiz de um workspace Opensquad.",
            )
            return self.report()

        candidates = sorted(path for path in squads_dir.iterdir() if path.is_dir())
        if self.selected_squad:
            candidates = [path for path in candidates if path.name == self.selected_squad]
            if not candidates:
                self.add(
                    "SQUAD_NOT_FOUND",
                    "error",
                    self.selected_squad,
                    None,
                    "Squad solicitado não existe.",
                    self.selected_squad,
                    "Informar um código de squad existente.",
                )
        for squad_dir in candidates:
            self.validate_squad(squad_dir)
        return self.report()

    def validate_squad(self, squad_dir: Path) -> None:
        squad = squad_dir.name
        self.checked_squads.append(squad)
        pipeline_path = squad_dir / "pipeline" / "pipeline.yaml"
        party_path = squad_dir / "squad-party.csv"
        if not pipeline_path.exists():
            self.add(
                "PIPELINE_FILE_MISSING",
                "error",
                squad,
                None,
                "pipeline.yaml não existe.",
                pipeline_path.as_posix(),
                "Criar a definição do pipeline.",
            )
            return
        try:
            pipeline = self.load_yaml(pipeline_path)
        except (OSError, yaml.YAMLError) as exc:
            self.add(
                "PIPELINE_YAML_INVALID",
                "error",
                squad,
                None,
                "pipeline.yaml não pôde ser interpretado.",
                str(exc),
                "Corrigir o YAML.",
            )
            return
        if not isinstance(pipeline, dict):
            self.add(
                "PIPELINE_SCHEMA_INVALID",
                "error",
                squad,
                None,
                "pipeline.yaml deve conter um objeto.",
                type(pipeline).__name__,
                "Definir steps e checkpoints como listas.",
            )
            return

        step_names = pipeline.get("steps")
        if not isinstance(step_names, list) or not all(isinstance(item, str) for item in step_names):
            self.add(
                "PIPELINE_STEPS_INVALID",
                "error",
                squad,
                None,
                "steps deve ser uma lista de nomes.",
                repr(step_names),
                "Declarar os nomes dos arquivos de etapa sem extensão.",
            )
            return
        duplicates = sorted(name for name, count in Counter(step_names).items() if count > 1)
        if duplicates:
            self.add(
                "PIPELINE_STEPS_DUPLICATED",
                "error",
                squad,
                None,
                "O pipeline contém etapas duplicadas.",
                ", ".join(duplicates),
                "Manter cada etapa uma única vez.",
            )

        party = self.load_party(squad, party_path)
        steps = self.load_steps(squad_dir, step_names)
        self.validate_checkpoints(squad, pipeline, steps)
        self.validate_checkpoint_decisions(squad, steps)
        self.validate_step_contracts(squad_dir, party, steps)
        self.validate_artifact_graph(squad, steps)
        self.validate_publication_gates(squad, steps)
        self.validate_review_loops(squad, steps)

    def load_party(self, squad: str, party_path: Path) -> dict[str, dict[str, str]]:
        if not party_path.exists():
            self.add(
                "SQUAD_PARTY_MISSING",
                "error",
                squad,
                None,
                "squad-party.csv não existe.",
                party_path.as_posix(),
                "Criar o manifesto de agentes.",
            )
            return {}
        with party_path.open(encoding="utf-8-sig", newline="") as handle:
            return {
                row["id"]: row
                for row in csv.DictReader(handle)
                if row.get("id")
            }

    def load_steps(self, squad_dir: Path, names: Iterable[str]) -> list[Step]:
        squad = squad_dir.name
        steps: list[Step] = []
        for name in names:
            path = squad_dir / "pipeline" / "steps" / f"{name}.md"
            if not path.exists():
                self.add(
                    "STEP_FILE_MISSING",
                    "error",
                    squad,
                    name,
                    "Arquivo de etapa não encontrado.",
                    path.as_posix(),
                    "Criar a etapa ou retirar seu nome do pipeline.",
                )
                continue
            try:
                metadata, body = self.parse_markdown(path)
            except (OSError, yaml.YAMLError) as exc:
                self.add(
                    "STEP_FRONTMATTER_INVALID",
                    "error",
                    squad,
                    name,
                    "Frontmatter inválido.",
                    str(exc),
                    "Corrigir o YAML entre delimitadores ---.",
                )
                continue
            if metadata is None:
                self.add(
                    "STEP_FRONTMATTER_MISSING",
                    "error",
                    squad,
                    name,
                    "Etapa sem frontmatter.",
                    path.as_posix(),
                    "Adicionar type ou execution/agent.",
                )
                metadata = {}
            steps.append(Step(name, path, metadata, body))
        return steps

    def validate_checkpoints(
        self, squad: str, pipeline: dict[str, Any], steps: list[Step]
    ) -> None:
        configured = pipeline.get("checkpoints", []) or []
        configured_set = {item for item in configured if isinstance(item, str)}
        actual = {step.name for step in steps if step.metadata.get("type") == "checkpoint"}
        for name in sorted(configured_set - actual):
            self.add(
                "CHECKPOINT_DECLARATION_MISMATCH",
                "error",
                squad,
                name,
                "Pipeline lista checkpoint cujo arquivo não é checkpoint.",
                name,
                "Definir type: checkpoint ou remover da lista checkpoints.",
            )
        for name in sorted(actual - configured_set):
            self.add(
                "CHECKPOINT_NOT_LISTED",
                "warning",
                squad,
                name,
                "Etapa checkpoint não aparece na lista checkpoints.",
                name,
                "Adicionar à lista para manter o manifesto explícito.",
            )

    def validate_checkpoint_decisions(self, squad: str, steps: list[Step]) -> None:
        for step in steps:
            decision = step.metadata.get("decision")
            if decision is None:
                continue
            if step.metadata.get("type") != "checkpoint" or decision != "approval":
                self.add(
                    "CHECKPOINT_DECISION_UNSUPPORTED",
                    "error",
                    squad,
                    step.name,
                    "Decision contract is supported only for approval checkpoints.",
                    f"type={step.metadata.get('type')!r}; decision={decision!r}",
                    "Use type: checkpoint and decision: approval, or remove decision.",
                )
                continue
            inputs = self.values(step.metadata.get("inputFile"))
            outputs = self.values(step.metadata.get("outputFile"))
            if len(inputs) != 1 or len(outputs) != 1 or step.metadata.get("on_reject") is None:
                self.add(
                    "APPROVAL_CONTRACT_INCOMPLETE",
                    "error",
                    squad,
                    step.name,
                    "Approval checkpoint must bind one input, produce one output, and declare on_reject.",
                    f"inputs={inputs!r}; outputs={outputs!r}; on_reject={step.metadata.get('on_reject')!r}",
                    "Declare one inputFile, one outputFile and a prior on_reject target.",
                )

    def validate_step_contracts(
        self,
        squad_dir: Path,
        party: dict[str, dict[str, str]],
        steps: list[Step],
    ) -> None:
        squad = squad_dir.name
        for step in steps:
            meta = step.metadata
            external_actions = self.values(meta.get("externalActions"))
            unsupported_actions = sorted(set(external_actions) - SUPPORTED_EXTERNAL_ACTIONS)
            if unsupported_actions:
                self.add(
                    "STEP_EXTERNAL_ACTION_UNSUPPORTED",
                    "error",
                    squad,
                    step.name,
                    "Step declares unsupported external actions.",
                    repr(unsupported_actions),
                    f"Use only: {', '.join(sorted(SUPPORTED_EXTERNAL_ACTIONS))}.",
                )
            if meta.get("type") == "checkpoint":
                continue
            execution = meta.get("execution")
            agent_id = meta.get("agent")
            legacy_assignee = meta.get("assignee")
            if execution not in SUPPORTED_EXECUTIONS:
                self.add(
                    "STEP_EXECUTION_UNSUPPORTED",
                    "error",
                    squad,
                    step.name,
                    "Etapa não possui execution suportado.",
                    f"type={meta.get('type')!r}, execution={execution!r}",
                    "Usar execution: inline ou subagent.",
                )
            if not isinstance(agent_id, str):
                self.add(
                    "STEP_AGENT_MISSING",
                    "error",
                    squad,
                    step.name,
                    "Etapa executável não declara agent.",
                    f"agent={agent_id!r}, assignee={legacy_assignee!r}",
                    "Declarar um agente do squad-party.csv.",
                )
                if isinstance(legacy_assignee, str) and legacy_assignee in party:
                    self.validate_agent(squad_dir, step, legacy_assignee, party[legacy_assignee])
            elif agent_id not in party:
                self.add(
                    "STEP_AGENT_UNKNOWN",
                    "error",
                    squad,
                    step.name,
                    "Agente não pertence ao squad-party.csv.",
                    agent_id,
                    "Corrigir agent ou o manifesto.",
                )
            else:
                self.validate_agent(squad_dir, step, agent_id, party[agent_id])
            if not self.values(meta.get("outputFile")):
                self.add(
                    "STEP_OUTPUT_UNDECLARED",
                    "warning",
                    squad,
                    step.name,
                    "Etapa executável não declara outputFile.",
                    step.path.as_posix(),
                    "Declarar o artefato ou documentar que a etapa só produz efeito externo/arquivos dinâmicos.",
                )

    def validate_agent(
        self,
        squad_dir: Path,
        step: Step,
        agent_id: str,
        row: dict[str, str],
    ) -> None:
        squad = squad_dir.name
        raw_path = (row.get("path") or "").replace("./", "")
        path = squad_dir / raw_path
        if not path.exists():
            self.add(
                "AGENT_FILE_MISSING",
                "error",
                squad,
                step.name,
                "Arquivo do agente não existe.",
                path.as_posix(),
                "Corrigir o path no squad-party.csv.",
            )
            return
        try:
            metadata, _ = self.parse_markdown(path)
        except (OSError, yaml.YAMLError) as exc:
            metadata = None
            evidence = str(exc)
        else:
            evidence = path.as_posix()
        if metadata is None:
            self.add(
                "AGENT_FRONTMATTER_MISSING",
                "error",
                squad,
                step.name,
                "Agente não possui frontmatter válido.",
                evidence,
                "Adicionar id, name, execution, skills e tasks quando aplicável.",
            )
            return
        for task in self.values(metadata.get("tasks")):
            direct_path = path.parent / task
            sidecar_path = path.parent / agent_id / task
            if not direct_path.exists() and not sidecar_path.exists():
                self.add(
                    "AGENT_TASK_MISSING",
                    "error",
                    squad,
                    step.name,
                    "Task declarada pelo agente não existe.",
                    f"{agent_id}: {task}; checked {direct_path.as_posix()} and {sidecar_path.as_posix()}",
                    "Criar a task ou corrigir o caminho relativo.",
                )

    def validate_artifact_graph(self, squad: str, steps: list[Step]) -> None:
        producers: dict[str, int] = {}
        for index, step in enumerate(steps):
            for raw in self.values(step.metadata.get("outputFile")):
                path = self.normalize_path(raw)
                if path in producers:
                    self.add(
                        "ARTIFACT_MULTIPLE_PRODUCERS",
                        "error",
                        squad,
                        step.name,
                        "Mais de uma etapa produz o mesmo artefato.",
                        path,
                        "Usar outputs distintos ou consolidar o produtor.",
                    )
                producers[path] = index

        for index, step in enumerate(steps):
            explicit = {
                self.normalize_path(raw)
                for raw in self.values(step.metadata.get("inputFile"))
            }
            implicit = set(self.context_outputs(step.body))
            for path in sorted(explicit | implicit):
                if f"squads/{squad}/output/" not in path:
                    continue
                producer = producers.get(path)
                source = "inputFile" if path in explicit else "Context Loading"
                if producer is None:
                    self.add(
                        "ARTIFACT_PRODUCER_MISSING",
                        "error",
                        squad,
                        step.name,
                        "Artefato consumido sem produtor declarado.",
                        f"{source}: {path}",
                        "Adicionar outputFile em uma etapa anterior ou tornar a entrada externa explícita.",
                    )
                elif producer >= index:
                    self.add(
                        "ARTIFACT_PRODUCER_NOT_PRIOR",
                        "error",
                        squad,
                        step.name,
                        "Artefato é produzido depois de ser consumido.",
                        f"{path}; produtor={steps[producer].name}",
                        "Mover o produtor/checkpoint antes do consumidor.",
                    )

    def validate_publication_gates(self, squad: str, steps: list[Step]) -> None:
        approval_outputs = {
            self.normalize_path(raw)
            for step in steps
            if step.metadata.get("type") == "checkpoint"
            and step.metadata.get("decision") == "approval"
            for raw in self.values(step.metadata.get("outputFile"))
        }
        for step in steps:
            if step.metadata.get("agent") != "publisher":
                continue
            inputs = {
                self.normalize_path(raw)
                for raw in self.values(step.metadata.get("inputFile"))
            }
            if not inputs.intersection(approval_outputs):
                self.add(
                    "PUBLICATION_APPROVAL_MISSING",
                    "error",
                    squad,
                    step.name,
                    "Publisher does not consume an explicit approval artifact.",
                    f"inputs={sorted(inputs)!r}; approval_outputs={sorted(approval_outputs)!r}",
                    "Use an output from a prior decision: approval checkpoint as inputFile.",
                )
            context = set(self.context_outputs(step.body))
            missing = [
                suffix
                for suffix in ("quality-report.json", "review-report.md")
                if not any(path.endswith(suffix) for path in context)
            ]
            if missing:
                self.add(
                    "PUBLICATION_EVIDENCE_MISSING",
                    "error",
                    squad,
                    step.name,
                    "Publisher context omits quality or review evidence.",
                    f"missing={missing!r}; context={sorted(context)!r}",
                    "Load deterministic quality and editorial review artifacts in Context Loading.",
                )

    def context_outputs(self, body: str) -> list[str]:
        match = CONTEXT_RE.search(body)
        if not match:
            return []
        return [self.normalize_path(value) for value in OUTPUT_PATH_RE.findall(match.group(1))]

    def validate_review_loops(self, squad: str, steps: list[Step]) -> None:
        positions = {step.name: index for index, step in enumerate(steps)}
        for index, step in enumerate(steps):
            target = step.metadata.get("on_reject")
            if target is None:
                continue
            resolved: str | None = None
            if isinstance(target, int):
                prefix = f"step-{target:02d}-"
                resolved = next((name for name in positions if name.startswith(prefix)), None)
            elif isinstance(target, str):
                resolved = target if target in positions else None
            if resolved is None:
                self.add(
                    "REVIEW_TARGET_UNKNOWN",
                    "error",
                    squad,
                    step.name,
                    "on_reject não aponta para uma etapa existente.",
                    repr(target),
                    "Usar o nome completo ou número de uma etapa válida.",
                )
            elif positions[resolved] >= index:
                self.add(
                    "REVIEW_TARGET_NOT_PRIOR",
                    "error",
                    squad,
                    step.name,
                    "on_reject aponta para a própria etapa ou uma etapa posterior.",
                    resolved,
                    "Apontar para a etapa criadora anterior.",
                )

    def report(self) -> dict[str, Any]:
        ordered = sorted(
            self.issues,
            key=lambda issue: (-LEVEL_RANK[issue.level], issue.squad, issue.step or "", issue.code),
        )
        counts = Counter(issue.level for issue in ordered)
        return {
            "schema_version": "1.0",
            "valid": counts["error"] == 0,
            "squads_checked": self.checked_squads,
            "summary": {"error": counts["error"], "warning": counts["warning"]},
            "issues": [asdict(issue) for issue in ordered],
        }


def render_markdown(report: dict[str, Any]) -> str:
    state = "VALID" if report["valid"] else "INVALID"
    lines = [
        "# Pipeline Contract Report",
        "",
        f"- Result: **{state}**",
        f"- Squads: {', '.join(report['squads_checked']) or 'none'}",
        f"- Errors: {report['summary']['error']}",
        f"- Warnings: {report['summary']['warning']}",
        "",
    ]
    for issue in report["issues"]:
        location = issue["squad"] + (f" / {issue['step']}" if issue["step"] else "")
        lines.extend(
            [
                f"## [{issue['level'].upper()}] {issue['code']}",
                "",
                f"- Location: `{location}`",
                f"- Problem: {issue['message']}",
                f"- Evidence: {issue['evidence']}",
                f"- Remediation: {issue['remediation']}",
                "",
            ]
        )
    return "\n".join(lines)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_root", nargs="?", default=".")
    parser.add_argument("--squad")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    parser.add_argument("--fail-on", choices=("none", "error", "warning"), default="none")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    report = PipelineValidator(Path(args.project_root), args.squad).validate()
    output = (
        json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        if args.format == "json"
        else render_markdown(report)
    )
    sys.stdout.write(output)
    if args.fail_on == "error" and report["summary"]["error"]:
        return 2
    if args.fail_on == "warning" and (
        report["summary"]["error"] or report["summary"]["warning"]
    ):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
