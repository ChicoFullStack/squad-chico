from __future__ import annotations

import ast
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml


SCRIPT_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(SCRIPT_DIR))

from simulate_run import SimulationError, assert_safe_output, simulate  # noqa: E402


def tree_digest(path: Path) -> str:
    digest = hashlib.sha256()
    for file in sorted(item for item in path.rglob("*") if item.is_file()):
        digest.update(file.relative_to(path).as_posix().encode())
        digest.update(file.read_bytes())
    return digest.hexdigest()


def file_map(path: Path) -> dict[str, bytes]:
    return {
        file.relative_to(path).as_posix(): file.read_bytes()
        for file in path.rglob("*")
        if file.is_file()
    }


class SimulationTests(unittest.TestCase):
    def test_simulator_has_no_network_or_subprocess_imports(self) -> None:
        tree = ast.parse((SCRIPT_DIR / "simulate_run.py").read_text(encoding="utf-8"))
        forbidden = {"ftplib", "http", "requests", "socket", "subprocess", "urllib"}
        imported: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".", 1)[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".", 1)[0])
        self.assertEqual(imported & forbidden, set())

    def test_real_pipeline_simulates_all_steps_without_mutation(self) -> None:
        squad_dir = PROJECT_ROOT / "squads" / "esoteric-social-content"
        before = tree_digest(squad_dir)
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "run"
            report = simulate(PROJECT_ROOT, "esoteric-social-content", output)

            self.assertEqual(report["status"], "passed")
            self.assertEqual(report["summary"]["steps"], 9)
            self.assertEqual(report["summary"]["checkpoints"], 4)
            self.assertEqual(report["summary"]["handoffs"], 8)
            self.assertEqual(report["summary"]["artifacts"], 9)
            self.assertEqual(report["summary"]["events"], 28)
            self.assertEqual(report["summary"]["invalid_receipts"], 0)
            self.assertTrue(all((output / path).stat().st_size for path in report["artifacts"].values()))
            publisher = next(step for step in report["steps"] if step["agent"] == "publisher")
            self.assertEqual(publisher["status"], "blocked_by_dry_run")
            self.assertIn("publication", publisher["blocked_actions"])
            self.assertTrue(all(value == 0 for value in report["effects"].values()))
            approval_path = output / report["artifacts"][
                "squads/esoteric-social-content/output/publication-approval.yaml"
            ]
            approval = yaml.safe_load(approval_path.read_text(encoding="utf-8"))["approval"]
            subject_path = output / approval["subject_path"]
            self.assertTrue(approval["synthetic"])
            self.assertEqual(approval["subject_sha256"], hashlib.sha256(subject_path.read_bytes()).hexdigest())
            quality_path = output / report["artifacts"][
                "squads/esoteric-social-content/output/quality-report.json"
            ]
            self.assertTrue(json.loads(quality_path.read_text(encoding="utf-8"))["simulation"])
            events = [json.loads(line) for line in (output / "events.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertEqual(events[0]["event_name"], "run.started")
            self.assertEqual(events[-1]["event_name"], "run.completed")
            self.assertEqual([event["sequence"] for event in events], list(range(1, 29)))
            self.assertEqual(events[1]["previous_event_sha256"], events[0]["event_sha256"])
            observer = PROJECT_ROOT / "skills" / "observe-squad-runs" / "scripts" / "observe_runs.py"
            observed = subprocess.run(
                [sys.executable, str(observer), "report", str(PROJECT_ROOT), "--events", str(output / "events.jsonl"), "--squad", "esoteric-social-content", "--format", "json", "--fail-on", "error"],
                capture_output=True,
                text=True,
                check=False,
            )
            operational = json.loads(observed.stdout)
            self.assertEqual(observed.returncode, 0, observed.stderr)
            self.assertEqual(operational["health"], "healthy")
            self.assertEqual(len(operational["runs"][0]["step_durations"]), 9)
            self.assertEqual(operational["runs"][0]["summary"]["checkpoint_resumes"], 4)

        self.assertEqual(tree_digest(squad_dir), before)

    def test_output_is_deterministic_across_directories(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            first = Path(temp) / "first"
            second = Path(temp) / "second"
            simulate(PROJECT_ROOT, "esoteric-social-content", first)
            simulate(PROJECT_ROOT, "esoteric-social-content", second)
            self.assertEqual(file_map(first), file_map(second))

    def test_secrets_are_not_read_or_written(self) -> None:
        sentinel = "DO_NOT_COPY_THIS_SECRET_74f2"
        with tempfile.TemporaryDirectory() as temp, patch.dict(
            os.environ, {"INSTAGRAM_ACCESS_TOKEN": sentinel}, clear=False
        ):
            output = Path(temp) / "run"
            simulate(PROJECT_ROOT, "esoteric-social-content", output)
            combined = b"".join(file_map(output).values()).decode("utf-8")
            self.assertNotIn(sentinel, combined)

    def test_protected_project_paths_are_rejected(self) -> None:
        with self.assertRaises(SimulationError):
            assert_safe_output(PROJECT_ROOT, PROJECT_ROOT / "squads" / "simulation")
        with self.assertRaises(SimulationError):
            assert_safe_output(PROJECT_ROOT, PROJECT_ROOT)
        with self.assertRaises(SimulationError):
            assert_safe_output(PROJECT_ROOT, PROJECT_ROOT / "docs" / "simulation")
        assert_safe_output(PROJECT_ROOT, PROJECT_ROOT / "test-results" / "simulation")

    def test_nonempty_output_directory_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "run"
            output.mkdir()
            (output / "existing.txt").write_text("keep", encoding="utf-8")
            with self.assertRaises(SimulationError):
                simulate(PROJECT_ROOT, "esoteric-social-content", output)

    def test_missing_input_producer_stops_the_simulation(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "project"
            source = PROJECT_ROOT / "squads" / "esoteric-social-content"
            target = root / "squads" / "esoteric-social-content"
            shutil.copytree(source, target)
            step = target / "pipeline" / "steps" / "step-01-pesquisa-e-estrategia.md"
            content = step.read_text(encoding="utf-8-sig").replace(
                "squads/esoteric-social-content/output/research-focus.md",
                "squads/esoteric-social-content/output/missing.md",
            )
            step.write_text(content, encoding="utf-8")

            with self.assertRaisesRegex(SimulationError, "no prior simulated artifact"):
                simulate(root, "esoteric-social-content", Path(temp) / "output")

    def test_cli_returns_json_and_cleans_default_temp_directory(self) -> None:
        result = subprocess.run(
            [
                sys.executable,
                str(SCRIPT_DIR / "simulate_run.py"),
                str(PROJECT_ROOT),
                "--squad",
                "esoteric-social-content",
                "--format",
                "json",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        report = json.loads(result.stdout)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(report["status"], "passed")
        self.assertNotIn("output_root", report)


if __name__ == "__main__":
    unittest.main()
