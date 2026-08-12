#!/usr/bin/env python3
"""Emit and analyze local, append-only Opensquad run events."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "1.0"
RUN_ID_RE = re.compile(r"^\d{4}-\d{2}-\d{2}-\d{6}(?:-\d+)?$")
CODE_RE = re.compile(r"^[A-Z][A-Z0-9_]{2,63}$")
SECRET_RE = re.compile(
    r"(?i)(?:bearer\s+[a-z0-9._~-]{12,}|(?:token|password|passwd|secret|api[_-]?key|private[_-]?key)\s*[:=]\s*\S+)"
)
ALLOWED_EVENTS = {
    "run.started",
    "step.started",
    "step.completed",
    "step.failed",
    "checkpoint.waiting",
    "checkpoint.resumed",
    "handoff.completed",
    "validation.failed",
    "veto.failed",
    "retry.scheduled",
    "run.completed",
    "run.failed",
    "run.aborted",
}
FAILURE_EVENTS = {"step.failed", "validation.failed", "veto.failed", "run.failed", "run.aborted"}
STEP_FAILURE_EVENTS = {"step.failed", "validation.failed", "veto.failed"}
TERMINAL_EVENTS = {"run.completed": "completed", "run.failed": "failed", "run.aborted": "aborted"}
SEVERITY = {"error": 2, "warning": 1, "info": 0}


class ObservabilityError(ValueError):
    pass


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def parse_time(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ObservabilityError(f"Invalid ISO timestamp: {value}") from exc
    if parsed.tzinfo is None:
        raise ObservabilityError(f"Timestamp must include timezone: {value}")
    return parsed.astimezone(timezone.utc)


def clean_text(value: str | None, field: str, required: bool = False) -> str | None:
    if value is None:
        if required:
            raise ObservabilityError(f"{field} is required.")
        return None
    cleaned = re.sub(r"[\r\n\t]+", " ", value).strip()
    if required and not cleaned:
        raise ObservabilityError(f"{field} is required.")
    if len(cleaned) > 500:
        raise ObservabilityError(f"{field} exceeds 500 characters.")
    if SECRET_RE.search(cleaned):
        raise ObservabilityError(f"{field} appears to contain a secret and was not logged.")
    return cleaned or None


def canonical_hash(record: dict[str, Any]) -> str:
    payload = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def load_lines(path: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    records: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = []
    if not path.is_file():
        return records, issues
    for line_number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), start=1):
        if not line.strip():
            issues.append(issue("EVENT_EMPTY_LINE", "error", f"{path}:{line_number}", "Remove the empty JSONL record."))
            continue
        try:
            parsed = json.loads(line)
        except json.JSONDecodeError as exc:
            issues.append(issue("EVENT_INVALID_JSON", "error", f"{path}:{line_number}: {exc.msg}", "Restore the log from a trusted copy or start a new run."))
            continue
        if not isinstance(parsed, dict):
            issues.append(issue("EVENT_NOT_OBJECT", "error", f"{path}:{line_number}", "Use one JSON object per line."))
            continue
        records.append(parsed)
    return records, issues


def validate_records(records: list[dict[str, Any]], source: Path, require_terminal: bool = True) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    previous_hash: str | None = None
    expected_sequence = 1
    run_id: str | None = None
    squad: str | None = None
    previous_time: datetime | None = None
    active_operations: dict[tuple[str, int], str] = {}
    terminal_seen = False
    for offset, record in enumerate(records, start=1):
        location = f"{source}:{offset}"
        required = {"schema_version", "timestamp", "sequence", "event_name", "severity", "run_id", "squad", "previous_event_sha256", "event_sha256"}
        missing = sorted(required - record.keys())
        if missing:
            issues.append(issue("EVENT_FIELDS_MISSING", "error", f"{location}: {', '.join(missing)}", "Regenerate the event through observe_runs.py emit."))
            continue
        if record.get("schema_version") != SCHEMA_VERSION:
            issues.append(issue("EVENT_SCHEMA_UNSUPPORTED", "error", f"{location}: {record.get('schema_version')!r}", "Migrate the event log before analysis."))
        if record.get("event_name") not in ALLOWED_EVENTS:
            issues.append(issue("EVENT_NAME_UNKNOWN", "error", f"{location}: {record.get('event_name')!r}", "Use an event name from the observability contract."))
        if record.get("severity") not in {"INFO", "WARN", "ERROR"}:
            issues.append(issue("EVENT_SEVERITY_INVALID", "error", f"{location}: {record.get('severity')!r}", "Use INFO, WARN, or ERROR."))
        event_name = record.get("event_name")
        if offset == 1 and event_name != "run.started":
            issues.append(issue("RUN_START_EVENT_MISSING", "error", location, "Start a new run with run.started; do not repair this log in place."))
        if terminal_seen:
            issues.append(issue("EVENT_AFTER_TERMINAL", "error", location, "Treat events after the terminal record as invalid and start a new run."))
        if event_name in TERMINAL_EVENTS:
            terminal_seen = True
        if record.get("sequence") != expected_sequence:
            issues.append(issue("EVENT_SEQUENCE_GAP", "error", f"{location}: expected={expected_sequence} actual={record.get('sequence')}", "Treat the log as incomplete and do not resume automatically."))
        expected_sequence += 1
        current_run = record.get("run_id")
        current_squad = record.get("squad")
        if run_id is None:
            run_id, squad = current_run, current_squad
        elif current_run != run_id or current_squad != squad:
            issues.append(issue("EVENT_CORRELATION_MISMATCH", "error", f"{location}: run={current_run!r} squad={current_squad!r}", "Separate events by run and squad."))
        try:
            current_time = parse_time(str(record.get("timestamp")))
            if previous_time and current_time < previous_time:
                issues.append(issue("EVENT_TIME_REVERSED", "error", location, "Restore chronological append order."))
            previous_time = current_time
        except ObservabilityError as exc:
            issues.append(issue("EVENT_TIMESTAMP_INVALID", "error", f"{location}: {exc}", "Use a UTC ISO-8601 timestamp."))
        if record.get("previous_event_sha256") != previous_hash:
            issues.append(issue("EVENT_CHAIN_BROKEN", "error", location, "Treat the log as tampered or incomplete and start a new run."))
        claimed = record.get("event_sha256")
        unsigned = {key: value for key, value in record.items() if key != "event_sha256"}
        actual = canonical_hash(unsigned)
        if claimed != actual:
            issues.append(issue("EVENT_HASH_INVALID", "error", location, "Do not trust this log; reconcile with immutable artifacts."))
        previous_hash = claimed if isinstance(claimed, str) else None
        if record.get("event_name") in FAILURE_EVENTS:
            failure = record.get("failure")
            if not isinstance(failure, dict) or not all(failure.get(key) for key in ("cause_code", "cause_summary", "recovery_action")):
                issues.append(issue("FAILURE_DIAGNOSIS_MISSING", "error", location, "Record cause_code, cause_summary, and recovery_action before stopping."))
            if not record.get("step_id") or not record.get("agent_id"):
                issues.append(issue("FAILURE_CONTEXT_MISSING", "error", location, "Record the affected step and responsible agent or runner component."))
        step_id = record.get("step_id")
        attempt = record.get("attempt")
        operation_key = (str(step_id), int(attempt)) if isinstance(step_id, str) and isinstance(attempt, int) else None
        if event_name in {"step.started", "checkpoint.waiting"} and operation_key:
            if operation_key in active_operations:
                issues.append(issue("OPERATION_START_DUPLICATED", "error", location, "Close the prior attempt before starting the same operation again."))
            active_operations[operation_key] = str(event_name)
        if event_name in {"step.completed", "step.failed", "validation.failed", "veto.failed", "checkpoint.resumed"} and operation_key:
            expected = "checkpoint.waiting" if event_name == "checkpoint.resumed" else "step.started"
            if active_operations.get(operation_key) != expected:
                issues.append(issue("OPERATION_START_MISSING", "error", location, "Do not trust a completion or failure without its matching start event."))
            else:
                del active_operations[operation_key]
    if records and require_terminal and not terminal_seen:
        issues.append(issue("RUN_TERMINAL_EVENT_MISSING", "error", source.as_posix(), "Preserve the incomplete run and start another; do not resume automatically."))
    if terminal_seen and active_operations:
        issues.append(issue("OPERATION_TERMINAL_MISSING", "error", f"{source.as_posix()}: {sorted(active_operations)}", "Preserve the run and investigate operations left open before the terminal event."))
    return issues


def issue(code: str, severity: str, evidence: str, action: str) -> dict[str, Any]:
    return {"code": code, "severity": severity, "evidence": evidence, "safe_recovery_action": action}


def acquire_lock(lock_path: Path, timeout_seconds: float = 5.0) -> int:
    deadline = time.monotonic() + timeout_seconds
    while True:
        try:
            return os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            if time.monotonic() >= deadline:
                raise ObservabilityError(f"Event log is locked: {lock_path}")
            time.sleep(0.05)


def emit_event(args: argparse.Namespace) -> dict[str, Any]:
    if args.event not in ALLOWED_EVENTS:
        raise ObservabilityError(f"Unsupported event: {args.event}")
    if not RUN_ID_RE.fullmatch(args.run_id):
        raise ObservabilityError("run-id must use YYYY-MM-DD-HHmmss with an optional numeric suffix.")
    events = args.events.resolve()
    events.parent.mkdir(parents=True, exist_ok=True)
    lock_path = events.with_suffix(events.suffix + ".lock")
    lock_fd = acquire_lock(lock_path)
    try:
        records, parse_issues = load_lines(events)
        validation_issues = validate_records(records, events, require_terminal=False)
        if parse_issues or any(item["severity"] == "error" for item in validation_issues):
            raise ObservabilityError("Existing event log is invalid; refusing to append.")
        if records and (records[0].get("run_id") != args.run_id or records[0].get("squad") != args.squad):
            raise ObservabilityError("Event log belongs to another run or squad.")
        if records and records[-1].get("event_name") in TERMINAL_EVENTS:
            raise ObservabilityError("Event log is already terminal; refusing to append.")
        timestamp = iso(parse_time(args.timestamp)) if args.timestamp else iso(utc_now())
        step_id = clean_text(args.step_id, "step-id")
        agent_id = clean_text(args.agent_id, "agent-id")
        if args.event in STEP_FAILURE_EVENTS and not step_id:
            raise ObservabilityError("step-id is required for a step failure.")
        if args.event in FAILURE_EVENTS:
            step_id = step_id or "run"
            agent_id = agent_id or "runner"
        event: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "timestamp": timestamp,
            "sequence": len(records) + 1,
            "event_name": args.event,
            "severity": "ERROR" if args.event in FAILURE_EVENTS else "WARN" if args.event == "retry.scheduled" else "INFO",
            "run_id": args.run_id,
            "squad": clean_text(args.squad, "squad", True),
            "step_id": step_id,
            "step_index": args.step_index,
            "step_total": args.step_total,
            "agent_id": agent_id,
            "attempt": args.attempt,
            "previous_event_sha256": records[-1]["event_sha256"] if records else None,
        }
        if args.event in FAILURE_EVENTS:
            cause_code = clean_text(args.cause_code, "cause-code", True)
            if not cause_code or not CODE_RE.fullmatch(cause_code):
                raise ObservabilityError("cause-code must contain 3-64 uppercase letters, digits, or underscores.")
            event["failure"] = {
                "cause_code": cause_code,
                "cause_summary": clean_text(args.cause_summary, "cause-summary", True),
                "recovery_action": clean_text(args.recovery_action, "recovery-action", True),
            }
        event["event_sha256"] = canonical_hash(event)
        with events.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(event, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        return event
    finally:
        os.close(lock_fd)
        try:
            lock_path.unlink()
        except FileNotFoundError:
            pass


def load_policy(root: Path) -> tuple[int, int, list[dict[str, Any]]]:
    path = root / "_opensquad" / "observability.json"
    if not path.is_file():
        return 30, 7, [issue("OBSERVABILITY_POLICY_MISSING", "warning", "_opensquad/observability.json", "Create the versioned local retention policy; do not delete runs ad hoc.")]
    try:
        policy = json.loads(path.read_text(encoding="utf-8-sig"))
        days = int(policy["local_retention_days"])
        ci_days = int(policy["ci_artifact_retention_days"])
        if (
            policy.get("schema_version") != SCHEMA_VERSION
            or policy.get("event_log") != "events.jsonl"
            or policy.get("exporter") != "none"
            or not 1 <= days <= 3650
            or not 1 <= ci_days <= 90
        ):
            raise ValueError("invalid values")
        issues: list[dict[str, Any]] = []
        workflow = root / ".github" / "workflows" / "ci.yml"
        if workflow.is_file():
            declared = {int(value) for value in re.findall(r"retention-days:\s*(\d+)", workflow.read_text(encoding="utf-8-sig"))}
            if declared and declared != {ci_days}:
                issues.append(issue("CI_RETENTION_POLICY_MISMATCH", "error", f"policy={ci_days} workflow={sorted(declared)}", "Align CI retention with the versioned policy before relying on cleanup."))
        return days, ci_days, issues
    except (OSError, ValueError, KeyError, json.JSONDecodeError):
        return 30, 7, [issue("OBSERVABILITY_POLICY_INVALID", "error", "_opensquad/observability.json", "Fix the policy before cleaning any operational logs.")]


def find_runs(root: Path, squad: str | None, run_id: str | None) -> list[tuple[str, Path]]:
    squads = [root / "squads" / squad] if squad else sorted((root / "squads").glob("*"))
    found: list[tuple[str, Path]] = []
    for squad_dir in squads:
        if not squad_dir.is_dir():
            continue
        output = squad_dir / "output"
        candidates = [output / run_id] if run_id else sorted((path for path in output.glob("*") if path.is_dir()), reverse=True)
        for candidate in candidates:
            if candidate.is_dir():
                found.append((squad_dir.name, candidate))
    return found


def analyze_events(events: Path, fallback_squad: str, fallback_run: str, source_label: Path | None = None) -> dict[str, Any]:
    source = source_label or events
    records, issues = load_lines(events)
    issues.extend(validate_records(records, source))
    failures: list[dict[str, Any]] = []
    failure_agents: Counter[str] = Counter()
    starts: dict[tuple[str, int], datetime] = {}
    step_durations: list[dict[str, Any]] = []
    checkpoint_resumes = 0
    status = "unknown"
    for record in records:
        name = record.get("event_name")
        step_id = record.get("step_id")
        attempt = int(record.get("attempt") or 1)
        if name in {"step.started", "checkpoint.waiting"} and isinstance(step_id, str):
            try:
                starts[(step_id, attempt)] = parse_time(str(record["timestamp"]))
            except ObservabilityError:
                pass
        if name in {"step.completed", "step.failed", "validation.failed", "veto.failed", "checkpoint.resumed"} and isinstance(step_id, str):
            started = starts.get((step_id, attempt))
            try:
                ended = parse_time(str(record["timestamp"]))
            except ObservabilityError:
                ended = None
            step_durations.append({
                "step_id": step_id,
                "agent_id": record.get("agent_id"),
                "attempt": attempt,
                "kind": "checkpoint" if name == "checkpoint.resumed" else "step",
                "status": "failed" if name in STEP_FAILURE_EVENTS else "completed",
                "duration_ms": max(0, round((ended - started).total_seconds() * 1000)) if started and ended else None,
            })
        if name == "checkpoint.resumed":
            checkpoint_resumes += 1
        if name in FAILURE_EVENTS and isinstance(record.get("failure"), dict):
            failure = record["failure"]
            agent = record.get("agent_id") or "unassigned"
            failure_agents[str(agent)] += 1
            failures.append({
                "sequence": record.get("sequence"),
                "event_name": name,
                "step_id": step_id or "run",
                "agent_id": agent,
                "cause_code": failure.get("cause_code"),
                "probable_cause": failure.get("cause_summary"),
                "safe_recovery_action": failure.get("recovery_action"),
            })
        if name in TERMINAL_EVENTS:
            status = TERMINAL_EVENTS[name]
    if records and status == "unknown":
        status = "incomplete"
        last = records[-1]
        failures.append({
            "sequence": last.get("sequence"),
            "event_name": "run.incomplete",
            "step_id": last.get("step_id") or "unknown",
            "agent_id": last.get("agent_id") or "unassigned",
            "cause_code": "RUN_TERMINAL_EVENT_MISSING",
            "probable_cause": "A execução terminou ou foi interrompida sem um evento terminal.",
            "safe_recovery_action": "Inspecionar o último artefato íntegro e iniciar uma nova execução; não retomar automaticamente.",
        })
    if not records:
        status = "legacy_unobserved"
        issues.append(issue("TELEMETRY_MISSING", "warning", source.as_posix(), "Preserve this legacy run and instrument the next execution; do not infer successful completion."))
    run_duration = None
    if len(records) >= 2:
        try:
            run_duration = max(0, round((parse_time(records[-1]["timestamp"]) - parse_time(records[0]["timestamp"])).total_seconds() * 1000))
        except (ObservabilityError, KeyError):
            pass
    error_count = sum(item["severity"] == "error" for item in issues)
    warning_count = sum(item["severity"] == "warning" for item in issues)
    return {
        "squad": records[0].get("squad", fallback_squad) if records else fallback_squad,
        "run_id": records[0].get("run_id", fallback_run) if records else fallback_run,
        "events_path": source.as_posix(),
        "status": status,
        "health": "critical" if error_count else "degraded" if warning_count or failures else "healthy",
        "summary": {
            "events": len(records),
            "errors": error_count,
            "warnings": warning_count,
            "run_duration_ms": run_duration,
            "checkpoint_resumes": checkpoint_resumes,
            "failures": len(failures),
        },
        "step_durations": step_durations,
        "failures_by_agent": dict(sorted(failure_agents.items())),
        "failures": failures,
        "issues": issues,
    }


def retention_report(runs: list[tuple[str, Path]], days: int, now: datetime) -> dict[str, Any]:
    cutoff = now - timedelta(days=days)
    expired: list[str] = []
    for squad, run in runs:
        try:
            created = datetime.strptime(run.name[:17], "%Y-%m-%d-%H%M%S").replace(tzinfo=timezone.utc)
        except ValueError:
            continue
        if created < cutoff:
            expired.append(f"squads/{squad}/output/{run.name}")
    return {
        "policy_days": days,
        "cutoff": iso(cutoff),
        "expired_run_candidates": sorted(expired),
        "action": "report_only",
        "deleted": 0,
    }


def build_report(args: argparse.Namespace) -> dict[str, Any]:
    root = args.project_root.resolve()
    now = parse_time(args.now) if args.now else utc_now()
    policy_days, ci_policy_days, policy_issues = load_policy(root)
    days = args.retention_days or policy_days
    if args.events:
        runs = [(args.squad or "unknown", args.events.resolve().parent)]
        resolved_events = args.events.resolve()
        try:
            label = resolved_events.relative_to(root)
        except ValueError:
            label = Path(resolved_events.name)
        analyses = [analyze_events(resolved_events, args.squad or "unknown", args.run_id or resolved_events.parent.name, label)]
    else:
        runs = find_runs(root, args.squad, args.run_id)
        selected = runs if args.all else runs[:1]
        analyses = [analyze_events(run / "events.jsonl", squad, run.name, (run / "events.jsonl").relative_to(root)) for squad, run in selected]
    all_issues = policy_issues + [item for analysis in analyses for item in analysis["issues"]]
    error_count = sum(item["severity"] == "error" for item in all_issues)
    warning_count = sum(item["severity"] == "warning" for item in all_issues)
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": iso(now),
        "passed": error_count == 0,
        "health": "critical" if error_count else "degraded" if warning_count else "healthy",
        "summary": {"runs": len(analyses), "errors": error_count, "warnings": warning_count},
        "retention": {**retention_report(runs, days, now), "ci_artifact_policy_days": ci_policy_days},
        "runs": analyses,
        "issues": policy_issues,
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Squad Run Observability Report", "",
        f"- Health: **{str(report['health']).upper()}**",
        f"- Runs analyzed: {report['summary']['runs']}",
        f"- Errors: {report['summary']['errors']} | Warnings: {report['summary']['warnings']}",
        f"- Retention: {report['retention']['policy_days']} days; {len(report['retention']['expired_run_candidates'])} cleanup candidate(s); no files deleted.",
    ]
    for run in report["runs"]:
        lines.extend(["", f"## {run['squad']} / {run['run_id']}", "", f"- Status: `{run['status']}`", f"- Events: {run['summary']['events']}", f"- Duration: {run['summary']['run_duration_ms']} ms"])
        for failure in run["failures"]:
            lines.extend([
                "", f"### {failure['cause_code']}", "",
                f"- Step: `{failure['step_id']}`", f"- Agent: `{failure['agent_id']}`",
                f"- Probable cause: {failure['probable_cause']}", f"- Safe recovery: {failure['safe_recovery_action']}",
            ])
    return "\n".join(lines) + "\n"


def add_emit_parser(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser("emit", help="Append one validated event.")
    parser.add_argument("--events", type=Path, required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--squad", required=True)
    parser.add_argument("--event", required=True)
    parser.add_argument("--step-id")
    parser.add_argument("--step-index", type=int)
    parser.add_argument("--step-total", type=int)
    parser.add_argument("--agent-id")
    parser.add_argument("--attempt", type=int, default=1)
    parser.add_argument("--cause-code")
    parser.add_argument("--cause-summary")
    parser.add_argument("--recovery-action")
    parser.add_argument("--timestamp")


def add_report_parser(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser("report", help="Analyze events and retention without modifying files.")
    parser.add_argument("project_root", nargs="?", type=Path, default=Path("."))
    parser.add_argument("--squad")
    parser.add_argument("--run-id")
    parser.add_argument("--events", type=Path)
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--retention-days", type=int)
    parser.add_argument("--now")
    parser.add_argument("--format", choices=("json", "markdown"), default="markdown")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--fail-on", choices=("none", "error", "warning"), default="none")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    add_emit_parser(subparsers)
    add_report_parser(subparsers)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = parse_args(argv)
    try:
        if args.command == "emit":
            sys.stdout.write(json.dumps(emit_event(args), ensure_ascii=False, indent=2) + "\n")
            return 0
        report = build_report(args)
        rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n" if args.format == "json" else render_markdown(report)
        if args.output:
            args.output.write_text(rendered, encoding="utf-8")
        else:
            sys.stdout.write(rendered)
        if args.fail_on == "error" and report["summary"]["errors"]:
            return 2
        if args.fail_on == "warning" and (report["summary"]["errors"] or report["summary"]["warnings"]):
            return 2
        return 0
    except (OSError, ObservabilityError) as exc:
        sys.stderr.write(f"Observability error: {exc}\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
