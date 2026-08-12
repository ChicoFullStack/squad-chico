#!/usr/bin/env python3
"""Deterministically simulate an Opensquad pipeline without external effects."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import shutil
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path, PurePosixPath
from typing import Any

try:
    import yaml
except ImportError as exc:  # pragma: no cover
    raise SystemExit("PyYAML is required: python -m pip install pyyaml") from exc


SCHEMA_VERSION = "1.0"
RUN_ID = "dry-run-0001"
FRONTMATTER_RE = re.compile(r"^---\s*\r?\n(.*?)\r?\n---\s*(?:\r?\n|$)", re.DOTALL)
SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")
EXTERNAL_ACTION_PATTERNS = (
    ("script_execution", re.compile(r"generate_images\.py|\b(?:python|node|bash|pwsh)\s+[^\n`]+", re.IGNORECASE)),
    ("publication", re.compile(r"instagram-publisher|public(?:ar|a[cç][aã]o)|postar\s+no\s+instagram", re.IGNORECASE)),
    ("network", re.compile(r"\b(?:curl|wget|web_search|web_fetch)\b|\bfetch\s*\(|graph\s+api", re.IGNORECASE)),
)
ALLOWED_EXTERNAL_ACTIONS = {item[0] for item in EXTERNAL_ACTION_PATTERNS}


class SimulationError(RuntimeError):
    """Raised when the pipeline cannot be simulated safely."""


@dataclass(frozen=True)
class Step:
    name: str
    metadata: dict[str, Any]
    body: str


class LogicalClock:
    def __init__(self) -> None:
        self._origin = datetime(2000, 1, 1, tzinfo=timezone.utc)
        self._ticks = 0

    def next(self) -> str:
        value = self._origin + timedelta(seconds=self._ticks)
        self._ticks += 1
        return value.isoformat().replace("+00:00", "Z")


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def values(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [item for item in value if isinstance(item, str)]
    return []


def parse_step(path: Path) -> tuple[dict[str, Any], str]:
    text = path.read_text(encoding="utf-8-sig")
    match = FRONTMATTER_RE.match(text)
    if not match:
        raise SimulationError(f"Step without YAML frontmatter: {path}")
    metadata = yaml.safe_load(match.group(1))
    if not isinstance(metadata, dict):
        raise SimulationError(f"Invalid YAML frontmatter: {path}")
    return metadata, text[match.end() :]


def choose_squad(root: Path, requested: str | None) -> str:
    if requested:
        if not SAFE_NAME_RE.fullmatch(requested):
            raise SimulationError(f"Invalid squad name: {requested!r}")
        return requested
    squads_dir = root / "squads"
    candidates = sorted(
        path.name
        for path in squads_dir.iterdir()
        if path.is_dir() and (path / "pipeline" / "pipeline.yaml").is_file()
    ) if squads_dir.is_dir() else []
    if len(candidates) != 1:
        raise SimulationError("Use --squad when the workspace does not contain exactly one pipeline.")
    return candidates[0]


def load_pipeline(root: Path, squad: str) -> tuple[list[Step], list[str], list[dict[str, str]]]:
    squad_dir = root / "squads" / squad
    pipeline_path = squad_dir / "pipeline" / "pipeline.yaml"
    party_path = squad_dir / "squad-party.csv"
    if not pipeline_path.is_file():
        raise SimulationError(f"Pipeline not found: {pipeline_path}")
    if not party_path.is_file():
        raise SimulationError(f"Squad party not found: {party_path}")

    pipeline = yaml.safe_load(pipeline_path.read_text(encoding="utf-8-sig"))
    if not isinstance(pipeline, dict) or not isinstance(pipeline.get("steps"), list):
        raise SimulationError(f"Invalid pipeline manifest: {pipeline_path}")
    step_names = pipeline["steps"]
    if not step_names or any(not isinstance(item, str) or not SAFE_NAME_RE.fullmatch(item) for item in step_names):
        raise SimulationError("pipeline.yaml.steps must be a non-empty list of safe step names.")
    if len(step_names) != len(set(step_names)):
        raise SimulationError("pipeline.yaml.steps contains duplicates.")

    steps: list[Step] = []
    for name in step_names:
        path = squad_dir / "pipeline" / "steps" / f"{name}.md"
        if not path.is_file():
            raise SimulationError(f"Step file not found: {path}")
        metadata, body = parse_step(path)
        steps.append(Step(name, metadata, body))

    checkpoints = values(pipeline.get("checkpoints"))
    checkpoint_steps = [step.name for step in steps if step.metadata.get("type") == "checkpoint"]
    if checkpoints != checkpoint_steps:
        raise SimulationError("pipeline checkpoints do not match checkpoint steps in execution order.")

    with party_path.open(encoding="utf-8-sig", newline="") as handle:
        party = [row for row in csv.DictReader(handle) if row.get("id")]
    agent_ids = {row["id"] for row in party}
    for step in steps:
        if step.metadata.get("type") == "checkpoint":
            continue
        if step.metadata.get("execution") not in {"inline", "subagent"}:
            raise SimulationError(f"Unsupported execution in {step.name}.")
        if step.metadata.get("agent") not in agent_ids:
            raise SimulationError(f"Unknown agent in {step.name}: {step.metadata.get('agent')!r}")
    return steps, checkpoints, party


def canonical_output_path(raw: str, squad: str) -> PurePosixPath:
    normalized = PurePosixPath(raw.replace("\\", "/"))
    prefix = PurePosixPath("squads") / squad / "output"
    try:
        relative = normalized.relative_to(prefix)
    except ValueError as exc:
        raise SimulationError(f"Output outside squads/{squad}/output: {raw}") from exc
    if not relative.parts or ".." in relative.parts:
        raise SimulationError(f"Unsafe output path: {raw}")
    return relative


def assert_safe_output(root: Path, output_root: Path) -> None:
    root = root.resolve()
    output = output_root.resolve()
    protected = [root / ".git", root / "skills", root / "squads", root / "_opensquad", root / "dashboard"]
    if output == root or any(output == path.resolve() or output.is_relative_to(path.resolve()) for path in protected):
        raise SimulationError(f"Simulation output overlaps a protected project path: {output}")
    if output.is_relative_to(root):
        test_results = (root / "test-results").resolve()
        if output != test_results and not output.is_relative_to(test_results):
            raise SimulationError(
                f"Project-local simulation output is allowed only under test-results: {output}"
            )
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise SimulationError(f"Simulation output must be a new or empty directory: {output}")


def principal(step: Step) -> str:
    return "checkpoint" if step.metadata.get("type") == "checkpoint" else str(step.metadata["agent"])


def detect_blocked_actions(step: Step) -> list[dict[str, str]]:
    if step.metadata.get("type") == "checkpoint":
        return []
    declared = values(step.metadata.get("externalActions"))
    unknown = sorted(set(declared) - ALLOWED_EXTERNAL_ACTIONS)
    if unknown:
        raise SimulationError(f"Unknown externalActions in {step.name}: {unknown!r}")
    if declared:
        return [
            {"action": action, "step": step.name, "status": "blocked_by_dry_run"}
            for action in declared
        ]
    found: list[dict[str, str]] = []
    for action, pattern in EXTERNAL_ACTION_PATTERNS:
        if pattern.search(step.body) or (action == "publication" and step.metadata.get("agent") == "publisher"):
            found.append(
                {
                    "action": action,
                    "step": step.name,
                    "status": "blocked_by_dry_run",
                }
            )
    return found


def synthetic_artifact(step: Step, canonical: str, status: str) -> str:
    if canonical.lower().endswith(".json"):
        return json.dumps(
            {
                "canonical_output": canonical,
                "simulation": True,
                "source_step": step.name,
                "status": status,
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        ) + "\n"
    return (
        "---\n"
        "simulation: true\n"
        f"source_step: {step.name}\n"
        f"canonical_output: {canonical}\n"
        f"status: {status}\n"
        "---\n\n"
        "Synthetic dry-run artifact. No agent, script, network, credential, or publication was used.\n"
    )


def synthetic_approval(step: Step, canonical: str, subject_path: str, subject_bytes: bytes) -> str:
    subject_hash = hashlib.sha256(subject_bytes).hexdigest()
    return (
        "approval:\n"
        f"  checkpoint: {step.name}\n"
        "  decision: approved\n"
        f"  subject_path: {subject_path}\n"
        f"  subject_sha256: {subject_hash}\n"
        "  synthetic: true\n"
        f"  output: {canonical}\n"
    )


def simulate(root: Path, squad: str | None, output_root: Path) -> dict[str, Any]:
    root = root.resolve()
    squad = choose_squad(root, squad)
    assert_safe_output(root, output_root)
    output_root.mkdir(parents=True, exist_ok=True)
    steps, checkpoints, party = load_pipeline(root, squad)
    clock = LogicalClock()
    artifacts: dict[str, str] = {}
    blocked_actions: list[dict[str, str]] = []
    step_receipts: list[dict[str, Any]] = []
    handoffs: list[dict[str, Any]] = []
    state_history: list[dict[str, Any]] = []
    event_history: list[dict[str, Any]] = []
    receipt_files: list[Path] = []
    group_versions: dict[str, int] = {}
    def operational_event(name: str, step: Step | None = None, index: int | None = None) -> None:
        previous_hash = event_history[-1]["event_sha256"] if event_history else None
        is_checkpoint = bool(step and step.metadata.get("type") == "checkpoint")
        record: dict[str, Any] = {
            "agent_id": None if not step or is_checkpoint else str(step.metadata["agent"]),
            "attempt": 1,
            "event_name": name,
            "previous_event_sha256": previous_hash,
            "run_id": RUN_ID,
            "schema_version": SCHEMA_VERSION,
            "sequence": len(event_history) + 1,
            "severity": "INFO",
            "squad": squad,
            "step_id": step.name if step else None,
            "step_index": index,
            "step_total": len(steps),
            "timestamp": clock.next(),
        }
        unsigned = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        record["event_sha256"] = hashlib.sha256(unsigned.encode("utf-8")).hexdigest()
        event_history.append(record)

    def state_event(event: str, index: int, label: str, active: str | None, handoff: dict[str, Any] | None) -> None:
        states = []
        for party_index, row in enumerate(party):
            agent_id = row["id"]
            if active == agent_id:
                status = "working"
            elif any(receipt.get("agent") == agent_id for receipt in step_receipts):
                status = "done"
            else:
                status = "idle"
            states.append(
                {
                    "desk": {"col": (party_index % 3) + 1, "row": (party_index // 3) + 1},
                    "icon": row.get("icon", ""),
                    "id": agent_id,
                    "name": row.get("displayName") or row.get("name") or agent_id,
                    "status": status,
                }
            )
        timestamp = clock.next()
        state_history.append(
            {
                "agents": states,
                "event": event,
                "failure": None,
                "handoff": handoff,
                "runId": RUN_ID,
                "startedAt": "2000-01-01T00:00:00Z" if event != "initialized" else None,
                "status": "running" if event != "completed" else "completed",
                "step": {"current": index, "label": label, "total": len(steps)},
                "updatedAt": timestamp,
            }
        )

    operational_event("run.started")
    state_event("initialized", 0, "", None, None)
    for index, step in enumerate(steps, start=1):
        is_checkpoint = step.metadata.get("type") == "checkpoint"
        agent = None if is_checkpoint else str(step.metadata["agent"])
        operational_event("checkpoint.waiting" if is_checkpoint else "step.started", step, index)
        state_event("step_started", index, step.name, agent, handoffs[-1] if handoffs else None)

        input_paths = values(step.metadata.get("inputFile"))
        resolved_inputs: list[str] = []
        for raw in input_paths:
            if raw not in artifacts:
                raise SimulationError(f"Input for {step.name} has no prior simulated artifact: {raw}")
            resolved = artifacts[raw]
            if not (output_root / resolved).is_file() or not (output_root / resolved).read_bytes():
                raise SimulationError(f"Input for {step.name} is empty: {raw}")
            resolved_inputs.append(resolved)

        actions = detect_blocked_actions(step)
        blocked_actions.extend(actions)
        status = "auto_approved" if is_checkpoint else "simulated"
        if actions:
            status = "simulated_with_blocked_actions"
        if agent == "publisher":
            status = "blocked_by_dry_run"

        output_paths: list[str] = []
        step_group_versions: dict[str, int] = {}
        for raw in values(step.metadata.get("outputFile")):
            relative = canonical_output_path(raw, squad)
            if is_checkpoint:
                simulated = PurePosixPath("artifacts") / RUN_ID / relative
            else:
                group = relative.parent.as_posix()
                if group not in step_group_versions:
                    group_versions[group] = group_versions.get(group, 0) + 1
                    step_group_versions[group] = group_versions[group]
                simulated = PurePosixPath("artifacts") / RUN_ID / relative.parent / f"v{step_group_versions[group]}" / relative.name
            destination = output_root / Path(*simulated.parts)
            destination.parent.mkdir(parents=True, exist_ok=True)
            if is_checkpoint and step.metadata.get("decision") == "approval" and input_paths:
                subject_relative = artifacts[input_paths[0]]
                subject = output_root / subject_relative
                destination.write_text(
                    synthetic_approval(step, raw, subject_relative, subject.read_bytes()),
                    encoding="utf-8",
                )
            else:
                destination.write_text(synthetic_artifact(step, raw, status), encoding="utf-8")
            artifacts[raw] = simulated.as_posix()
            output_paths.append(simulated.as_posix())

        receipt = {
            "agent": agent,
            "agent_dispatch": "not_attempted",
            "blocked_actions": [item["action"] for item in actions],
            "checkpoint": is_checkpoint,
            "execution": "checkpoint" if is_checkpoint else step.metadata["execution"],
            "inputs": resolved_inputs,
            "outputs": output_paths,
            "status": status,
            "step": step.name,
        }
        step_receipts.append(receipt)
        step_receipt_path = output_root / "steps" / f"{index:02d}-{step.name}.json"
        write_json(step_receipt_path, receipt)
        receipt_files.append(step_receipt_path)
        if is_checkpoint:
            checkpoint_path = output_root / "checkpoints" / f"{index:02d}-{step.name}.json"
            write_json(
                checkpoint_path,
                {"decision": "approved_for_simulation", "step": step.name, "synthetic": True},
            )
            receipt_files.append(checkpoint_path)
            operational_event("checkpoint.resumed", step, index)
        else:
            operational_event("step.completed", step, index)

        if index < len(steps):
            next_step = steps[index]
            handoff = {
                "completedAt": clock.next(),
                "from": principal(step),
                "message": f"Synthetic output from {step.name} is ready for {next_step.name}.",
                "sequence": index,
                "to": principal(next_step),
            }
            handoffs.append(handoff)
            handoff_path = output_root / "handoffs" / f"{index:02d}-{step.name}.json"
            write_json(handoff_path, handoff)
            receipt_files.append(handoff_path)
            operational_event("handoff.completed", step, index)
            state_event("handoff_delivering", index, step.name, None, handoff)
            next_agent = None if next_step.metadata.get("type") == "checkpoint" else str(next_step.metadata["agent"])
            state_event("handoff_working", index + 1, next_step.name, next_agent, handoff)

    final_handoff = handoffs[-1] if handoffs else None
    operational_event("run.completed")
    state_event("completed", len(steps), steps[-1].name, None, final_handoff)
    final_state = state_history[-1]
    final_state["agents"] = [{**agent, "status": "done"} for agent in final_state["agents"]]
    final_state["completedAt"] = final_state["updatedAt"]
    state_path = output_root / "state.json"
    write_json(state_path, final_state)
    receipt_files.append(state_path)
    history_path = output_root / "state-history.jsonl"
    history_path.write_text(
        "".join(json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n" for item in state_history),
        encoding="utf-8",
    )
    events_path = output_root / "events.jsonl"
    events_path.write_text(
        "".join(json.dumps(item, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n" for item in event_history),
        encoding="utf-8",
    )
    blocked_path = output_root / "blocked-actions.json"
    write_json(blocked_path, blocked_actions)
    receipt_files.extend((history_path, events_path, blocked_path))

    missing = [path for path in artifacts.values() if not (output_root / path).is_file() or not (output_root / path).read_bytes()]
    invalid_receipts: list[str] = []
    for path in receipt_files:
        try:
            content = path.read_text(encoding="utf-8")
            if not content:
                raise ValueError("empty")
            if path.suffix == ".jsonl":
                records = [json.loads(line) for line in content.splitlines()]
                expected = len(state_history) if path == history_path else len(event_history)
                if len(records) != expected:
                    raise ValueError("state history count mismatch")
            else:
                json.loads(content)
        except (OSError, ValueError, json.JSONDecodeError):
            invalid_receipts.append(path.relative_to(output_root).as_posix())
    effects = {
        "agent_dispatches": 0,
        "credential_reads": 0,
        "network_calls": 0,
        "publications": 0,
        "subprocesses": 0,
    }
    publication_receipts = [item for item in step_receipts if item.get("agent") == "publisher"]
    passed = (
        len(step_receipts) == len(steps)
        and len(handoffs) == max(0, len(steps) - 1)
        and not missing
        and not invalid_receipts
        and all(item["status"] == "blocked_by_dry_run" for item in publication_receipts)
        and all(value == 0 for value in effects.values())
    )
    report = {
        "artifacts": artifacts,
        "blocked_actions": blocked_actions,
        "effects": effects,
        "run_id": RUN_ID,
        "schema_version": SCHEMA_VERSION,
        "squad": squad,
        "status": "passed" if passed else "failed",
        "steps": step_receipts,
        "summary": {
            "artifacts": len(artifacts),
            "checkpoints": len(checkpoints),
            "handoffs": len(handoffs),
            "events": len(event_history),
            "missing_artifacts": len(missing),
            "invalid_receipts": len(invalid_receipts),
            "steps": len(step_receipts),
        },
    }
    write_json(output_root / "simulation-report.json", report)
    return report


def render_markdown(report: dict[str, Any], kept_at: str | None = None) -> str:
    summary = report["summary"]
    lines = [
        "# Squad Simulation Report",
        "",
        f"- Result: **{str(report['status']).upper()}**",
        f"- Squad: `{report['squad']}`",
        f"- Steps: {summary['steps']}",
        f"- Checkpoints: {summary['checkpoints']}",
        f"- Handoffs: {summary['handoffs']}",
        f"- Operational events: {summary['events']}",
        f"- Artifacts: {summary['artifacts']}",
        f"- Publications attempted: {report['effects']['publications']}",
    ]
    if kept_at:
        lines.append(f"- Artifacts kept at: `{kept_at}`")
    return "\n".join(lines) + "\n"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_root", nargs="?", default=".")
    parser.add_argument("--squad")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    parser.add_argument("--keep", action="store_true")
    parser.add_argument("--output-dir", type=Path)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = parse_args(argv)
    temporary = args.output_dir is None
    output_root = args.output_dir or Path(tempfile.mkdtemp(prefix="opensquad-dry-run-"))
    keep = args.keep or not temporary
    try:
        report = simulate(Path(args.project_root), args.squad, output_root)
        if args.format == "json":
            payload = dict(report)
            if keep:
                payload["output_root"] = str(output_root.resolve())
            sys.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
        else:
            sys.stdout.write(render_markdown(report, str(output_root.resolve()) if keep else None))
        return 0 if report["status"] == "passed" else 2
    except (OSError, SimulationError, yaml.YAMLError) as exc:
        if args.format == "json":
            sys.stdout.write(json.dumps({"status": "error", "error": str(exc)}, ensure_ascii=False) + "\n")
        else:
            sys.stdout.write(f"Simulation error: {exc}\n")
        return 2
    finally:
        if temporary and not keep:
            shutil.rmtree(output_root)


if __name__ == "__main__":
    raise SystemExit(main())
