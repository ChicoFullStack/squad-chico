from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


SCRIPT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPT_DIR))

from run_quality_gates import (  # noqa: E402
    Gate,
    discover_gates,
    output_tail,
    run_gate,
    run_matrix,
    summarize_structured_output,
)


class QualityGateTests(unittest.TestCase):
    def test_discovers_fast_and_full_profiles(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            doctor = root / "skills" / "opensquad-doctor" / "scripts"
            contracts = root / "skills" / "validate-pipeline-contracts" / "scripts"
            simulator = root / "skills" / "simulate-squad-run" / "scripts"
            ci_policy = root / "skills" / "validate-ci-policy" / "scripts"
            observer = root / "skills" / "observe-squad-runs" / "scripts"
            dashboard_bin = root / "dashboard" / "node_modules" / ".bin"
            doctor.mkdir(parents=True)
            contracts.mkdir(parents=True)
            simulator.mkdir(parents=True)
            ci_policy.mkdir(parents=True)
            observer.mkdir(parents=True)
            dashboard_bin.mkdir(parents=True)
            (doctor / "audit_project.py").write_text("", encoding="utf-8")
            (contracts / "validate_pipeline.py").write_text("", encoding="utf-8")
            (simulator / "simulate_run.py").write_text("", encoding="utf-8")
            (ci_policy / "validate_ci.py").write_text("", encoding="utf-8")
            (observer / "observe_runs.py").write_text("", encoding="utf-8")
            pipeline = root / "squads" / "demo" / "pipeline"
            pipeline.mkdir(parents=True)
            (pipeline / "pipeline.yaml").write_text("steps: []\n", encoding="utf-8")
            (root / "dashboard" / "tsconfig.json").write_text("{}", encoding="utf-8")
            tsc_name = "tsc.cmd" if sys.platform == "win32" else "tsc"
            (dashboard_bin / tsc_name).write_text("", encoding="utf-8")
            (root / "package.json").write_text("{}", encoding="utf-8")
            (root / "package-lock.json").write_text("{}", encoding="utf-8")
            (root / "dashboard" / "package.json").write_text(
                json.dumps(
                    {
                        "scripts": {
                            "test": "vitest run",
                            "test:bundle": "node check-bundle.mjs",
                            "test:e2e": "playwright test",
                        }
                    }
                ),
                encoding="utf-8",
            )
            (root / "dashboard" / "package-lock.json").write_text("{}", encoding="utf-8")
            publisher = root / "skills" / "instagram-publisher" / "scripts"
            publisher.mkdir(parents=True)
            (publisher / "package.json").write_text(
                json.dumps({"scripts": {"test": "node --test"}}),
                encoding="utf-8",
            )
            (publisher / "package-lock.json").write_text("{}", encoding="utf-8")

            fast = {gate.name for gate in discover_gates(root, "fast")}
            full = {gate.name for gate in discover_gates(root, "full")}

            self.assertIn("opensquad-doctor", fast)
            self.assertIn("pipeline-contracts", fast)
            self.assertIn("squad-simulation-demo", fast)
            self.assertIn("ci-policy", fast)
            self.assertIn("run-observability", fast)
            self.assertIn("dashboard-typecheck", fast)
            self.assertIn("dashboard-unit-tests", fast)
            self.assertIn("instagram-publisher-tests", fast)
            self.assertNotIn("dashboard-e2e", fast)
            self.assertNotIn("dashboard-build", fast)
            self.assertIn("dashboard-build", full)
            self.assertIn("dashboard-e2e", full)
            self.assertIn("dashboard-bundle-budget", full)
            self.assertIn("dashboard-dependency-audit", full)
            self.assertIn("root-dependency-audit", full)
            self.assertIn("publisher-dependency-audit", full)
            self.assertIn("dependencies-root", full)
            self.assertIn("dependencies-publisher", full)

    def test_discovers_one_simulation_gate_per_squad(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            script = root / "skills" / "simulate-squad-run" / "scripts"
            script.mkdir(parents=True)
            (script / "simulate_run.py").write_text("", encoding="utf-8")
            for squad in ("alpha", "beta"):
                pipeline = root / "squads" / squad / "pipeline"
                pipeline.mkdir(parents=True)
                (pipeline / "pipeline.yaml").write_text("steps: []\n", encoding="utf-8")

            gates = {gate.name: gate for gate in discover_gates(root, "fast")}

            self.assertIn("squad-simulation-alpha", gates)
            self.assertIn("squad-simulation-beta", gates)
            self.assertIn("alpha", gates["squad-simulation-alpha"].command)

    def test_discovers_arbitrary_skill_tests(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            tests = root / "skills" / "future-validator" / "scripts" / "tests"
            tests.mkdir(parents=True)
            (tests / "test_future.py").write_text("", encoding="utf-8")

            names = {gate.name for gate in discover_gates(root, "fast")}

            self.assertIn("future-validator-tests", names)

    def test_run_gate_records_pass_fail_and_error(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            passing = Gate(
                "pass",
                "test",
                [sys.executable, "-c", "print('correções')"],
                root,
            )
            failing = Gate(
                "fail",
                "test",
                [sys.executable, "-c", "print('bad'); raise SystemExit(7)"],
                root,
            )
            missing = Gate("missing", "test", [str(root / "does-not-exist")], root)

            passed = run_gate(passing)
            failed = run_gate(failing)
            errored = run_gate(missing)

            self.assertEqual((passed.status, passed.exit_code), ("pass", 0))
            self.assertIn("correções", passed.output_tail)
            self.assertEqual((failed.status, failed.exit_code), ("fail", 7))
            self.assertIn("bad", failed.output_tail)
            self.assertEqual(errored.status, "error")
            self.assertIsNone(errored.exit_code)

    def test_matrix_runs_all_gates_after_failure(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            gates = [
                Gate("first", "test", [sys.executable, "-c", "raise SystemExit(1)"], root),
                Gate("second", "test", [sys.executable, "-c", "print('still-ran')"], root),
            ]
            with patch("run_quality_gates.discover_gates", return_value=gates):
                report = run_matrix(root, "fast")

            self.assertFalse(report["passed"])
            self.assertEqual(report["summary"]["fail"], 1)
            self.assertEqual(report["summary"]["pass"], 1)
            self.assertIn("still-ran", report["gates"][1]["output_tail"])

    def test_cli_returns_three_when_no_gates_exist(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            result = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT_DIR / "run_quality_gates.py"),
                    temp,
                    "--format",
                    "json",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            report = json.loads(result.stdout)
            self.assertEqual(result.returncode, 3)
            self.assertEqual(report["gates"], [])

    def test_output_tail_strips_ansi_sequences(self) -> None:
        self.assertEqual(output_tail("\x1b[32mPASS\x1b[39m"), "PASS")

    def test_structured_failure_summary_keeps_all_findings(self) -> None:
        payload = json.dumps(
            {
                "findings": [
                    {"id": f"ISSUE_{index}", "severity": "high", "evidence": str(index)}
                    for index in range(40)
                ]
            }
        )
        summary = summarize_structured_output(payload)
        self.assertIsNotNone(summary)
        self.assertIn("ISSUE_0", summary)
        self.assertIn("ISSUE_39", summary)

    def test_structured_summary_finds_nested_run_issues(self) -> None:
        payload = json.dumps({"runs": [{"issues": [{"code": "EVENT_HASH_INVALID", "severity": "error", "evidence": "events.jsonl:2"}]}]})
        summary = summarize_structured_output(payload)
        self.assertIsNotNone(summary)
        self.assertIn("EVENT_HASH_INVALID", summary)

    def test_required_missing_tool_is_error_and_optional_is_skip(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            required = run_gate(Gate("required", "tool", [], root, True, "missing"))
            optional = run_gate(Gate("optional", "tool", [], root, False, "missing"))
            self.assertEqual(required.status, "error")
            self.assertEqual(optional.status, "skip")

    def test_sensitive_environment_is_not_forwarded(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            gate = Gate(
                "env",
                "security",
                [
                    sys.executable,
                    "-c",
                    "import os; print(os.getenv('MY_SECRET_TOKEN', 'redacted'))",
                ],
                root,
            )
            with patch.dict("os.environ", {"MY_SECRET_TOKEN": "should-not-leak"}):
                result = run_gate(gate)
            self.assertNotIn("should-not-leak", result.output_tail)
            self.assertIn("redacted", result.output_tail)


if __name__ == "__main__":
    unittest.main()
