from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPT_DIR))

from observe_runs import ObservabilityError, analyze_events, build_report, emit_event, load_lines  # noqa: E402


def event_args(events: Path, name: str, timestamp: str, **overrides: object) -> Namespace:
    values: dict[str, object] = {
        "events": events,
        "run_id": "2026-08-12-120000",
        "squad": "demo",
        "event": name,
        "step_id": None,
        "step_index": None,
        "step_total": 2,
        "agent_id": None,
        "attempt": 1,
        "cause_code": None,
        "cause_summary": None,
        "recovery_action": None,
        "timestamp": timestamp,
    }
    values.update(overrides)
    return Namespace(**values)


def emit_successful_run(events: Path) -> None:
    emit_event(event_args(events, "run.started", "2026-08-12T12:00:00Z"))
    emit_event(event_args(events, "step.started", "2026-08-12T12:00:01Z", step_id="write", step_index=1, agent_id="writer"))
    emit_event(event_args(events, "step.completed", "2026-08-12T12:00:04Z", step_id="write", step_index=1, agent_id="writer"))
    emit_event(event_args(events, "checkpoint.waiting", "2026-08-12T12:00:05Z", step_id="approve", step_index=2))
    emit_event(event_args(events, "checkpoint.resumed", "2026-08-12T12:00:08Z", step_id="approve", step_index=2))
    emit_event(event_args(events, "run.completed", "2026-08-12T12:00:09Z"))


class ObserveRunTests(unittest.TestCase):
    def test_emitter_builds_ordered_hash_chain_and_metrics(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            events = Path(temp) / "events.jsonl"
            emit_successful_run(events)
            records, issues = load_lines(events)
            report = analyze_events(events, "demo", "fallback")

        self.assertEqual(issues, [])
        self.assertEqual([item["sequence"] for item in records], list(range(1, 7)))
        self.assertEqual(records[1]["previous_event_sha256"], records[0]["event_sha256"])
        self.assertEqual(report["health"], "healthy")
        self.assertEqual(report["status"], "completed")
        self.assertEqual(report["summary"]["run_duration_ms"], 9000)
        self.assertEqual(report["summary"]["checkpoint_resumes"], 1)
        self.assertEqual(report["step_durations"][0]["duration_ms"], 3000)
        self.assertEqual(report["step_durations"][1]["kind"], "checkpoint")
        self.assertEqual(report["step_durations"][1]["duration_ms"], 3000)

    def test_failure_requires_structured_diagnosis(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            events = Path(temp) / "events.jsonl"
            with self.assertRaisesRegex(ObservabilityError, "cause-code"):
                emit_event(event_args(events, "step.failed", "2026-08-12T12:00:02Z", step_id="write", agent_id="writer"))

            with self.assertRaisesRegex(ObservabilityError, "step-id"):
                emit_event(event_args(events, "step.failed", "2026-08-12T12:00:02Z", cause_code="STEP_FAILED", cause_summary="Falha local.", recovery_action="Iniciar novo run."))

    def test_failure_report_names_step_agent_cause_and_safe_action(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            events = Path(temp) / "events.jsonl"
            emit_event(event_args(events, "run.started", "2026-08-12T12:00:00Z"))
            emit_event(event_args(events, "step.started", "2026-08-12T12:00:01Z", step_id="write", step_index=1, agent_id="writer"))
            emit_event(event_args(
                events,
                "step.failed",
                "2026-08-12T12:00:02Z",
                step_id="write",
                step_index=1,
                agent_id="writer",
                cause_code="OUTPUT_MISSING",
                cause_summary="O artefato declarado não foi criado.",
                recovery_action="Revalidar a entrada e repetir a etapa uma vez.",
            ))
            emit_event(event_args(
                events,
                "run.failed",
                "2026-08-12T12:00:03Z",
                step_id="write",
                step_index=1,
                agent_id="writer",
                cause_code="OUTPUT_MISSING",
                cause_summary="A etapa continuou sem produzir o artefato.",
                recovery_action="Preservar o run e iniciar outro após corrigir a causa.",
            ))
            report = analyze_events(events, "demo", "fallback")

        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["failures_by_agent"], {"writer": 2})
        self.assertEqual(report["failures"][0]["step_id"], "write")
        self.assertEqual(report["failures"][0]["cause_code"], "OUTPUT_MISSING")
        self.assertIn("Revalidar", report["failures"][0]["safe_recovery_action"])

    def test_secret_and_log_injection_are_rejected_or_sanitized(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            events = Path(temp) / "events.jsonl"
            result = emit_event(event_args(events, "run.aborted", "2026-08-12T12:00:00Z", cause_code="USER_ABORTED", cause_summary="Usuário\ninterrompeu", recovery_action="Preservar\r\no run."))
            self.assertNotIn("\n", result["failure"]["cause_summary"])
            self.assertEqual(result["agent_id"], "runner")
            secret_events = Path(temp) / "secret-events.jsonl"
            with self.assertRaisesRegex(ObservabilityError, "secret"):
                emit_event(event_args(secret_events, "run.failed", "2026-08-12T12:00:01Z", cause_code="AUTH_FAILED", cause_summary="token=abc123456789xyz", recovery_action="Corrigir configuração."))

    def test_terminal_log_refuses_append_and_incomplete_run_is_error(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            events = Path(temp) / "events.jsonl"
            emit_event(event_args(events, "run.started", "2026-08-12T12:00:00Z"))
            incomplete = analyze_events(events, "demo", "fallback")
            emit_event(event_args(events, "run.completed", "2026-08-12T12:00:01Z"))
            with self.assertRaisesRegex(ObservabilityError, "terminal"):
                emit_event(event_args(events, "run.completed", "2026-08-12T12:00:02Z"))

        self.assertEqual(incomplete["status"], "incomplete")
        self.assertEqual(incomplete["health"], "critical")
        self.assertIn("RUN_TERMINAL_EVENT_MISSING", {item["code"] for item in incomplete["issues"]})

    def test_tampering_is_detected(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            events = Path(temp) / "events.jsonl"
            emit_successful_run(events)
            lines = events.read_text(encoding="utf-8").splitlines()
            changed = json.loads(lines[1])
            changed["agent_id"] = "intruder"
            lines[1] = json.dumps(changed, sort_keys=True)
            events.write_text("\n".join(lines) + "\n", encoding="utf-8")
            report = analyze_events(events, "demo", "fallback")

        codes = {item["code"] for item in report["issues"]}
        self.assertIn("EVENT_HASH_INVALID", codes)
        self.assertEqual(report["health"], "critical")

    def test_missing_legacy_telemetry_is_warning_not_invented_success(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            events = Path(temp) / "events.jsonl"
            report = analyze_events(events, "legacy", "2026-08-11-120000")

        self.assertEqual(report["status"], "legacy_unobserved")
        self.assertEqual(report["health"], "degraded")
        self.assertEqual(report["issues"][0]["code"], "TELEMETRY_MISSING")

    def test_retention_is_report_only_and_does_not_delete_runs(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "_opensquad").mkdir()
            (root / "_opensquad" / "observability.json").write_text(
                json.dumps({"schema_version": "1.0", "event_log": "events.jsonl", "local_retention_days": 30, "ci_artifact_retention_days": 7, "exporter": "none"}),
                encoding="utf-8",
            )
            old_run = root / "squads" / "demo" / "output" / "2026-01-01-000000"
            old_run.mkdir(parents=True)
            args = Namespace(project_root=root, squad=None, run_id=None, events=None, all=True, retention_days=None, now="2026-08-12T12:00:00Z")
            report = build_report(args)

            self.assertTrue(old_run.is_dir())
            self.assertEqual(report["retention"]["deleted"], 0)
            self.assertEqual(report["retention"]["action"], "report_only")
            self.assertIn("squads/demo/output/2026-01-01-000000", report["retention"]["expired_run_candidates"])

    def test_ci_retention_must_match_versioned_policy(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "_opensquad").mkdir()
            (root / "_opensquad" / "observability.json").write_text(
                json.dumps({"schema_version": "1.0", "event_log": "events.jsonl", "local_retention_days": 30, "ci_artifact_retention_days": 7, "exporter": "none"}),
                encoding="utf-8",
            )
            workflow = root / ".github" / "workflows" / "ci.yml"
            workflow.parent.mkdir(parents=True)
            workflow.write_text("retention-days: 14\n", encoding="utf-8")
            args = Namespace(project_root=root, squad=None, run_id=None, events=None, all=True, retention_days=None, now="2026-08-12T12:00:00Z")
            report = build_report(args)

        self.assertFalse(report["passed"])
        self.assertEqual(report["issues"][0]["code"], "CI_RETENTION_POLICY_MISMATCH")

    def test_cli_returns_two_for_integrity_error(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            events = Path(temp) / "events.jsonl"
            events.write_text("not-json\n", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(SCRIPT_DIR / "observe_runs.py"), "report", temp, "--events", str(events), "--format", "json", "--fail-on", "error"],
                capture_output=True,
                text=True,
                check=False,
            )
            report = json.loads(result.stdout)

        self.assertEqual(result.returncode, 2)
        self.assertFalse(report["passed"])


if __name__ == "__main__":
    unittest.main()
