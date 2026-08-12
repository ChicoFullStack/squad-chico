from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPT_DIR))

from audit_project import OpensquadDoctor, render_markdown  # noqa: E402


class OpensquadDoctorTests(unittest.TestCase):
    def make_project(self, root: Path) -> None:
        (root / "_opensquad").mkdir()
        (root / "skills").mkdir()
        steps_dir = root / "squads" / "demo" / "pipeline" / "steps"
        steps_dir.mkdir(parents=True)
        (root / "squads" / "demo" / "_memory").mkdir()
        (root / "squads" / "demo" / "output").mkdir()
        (root / ".gitignore").write_text(".env\nnode_modules/\n", encoding="utf-8")
        (root / ".env").write_text("SECRET=do-not-read\n", encoding="utf-8")
        (root / "squads" / "demo" / "squad.yaml").write_text(
            "name: Demo\ndescription: Test\nskills: []\n", encoding="utf-8"
        )
        (root / "squads" / "demo" / "squad-party.csv").write_text(
            "id,name,title,path\nworker,Worker,Worker,./agents/worker.agent.md\n",
            encoding="utf-8",
        )
        agents = root / "squads" / "demo" / "agents"
        agents.mkdir()
        (agents / "worker.agent.md").write_text(
            "---\nid: worker\nname: Worker\nexecution: inline\nskills: []\n---\n# Worker\n",
            encoding="utf-8",
        )

    def test_detects_pipeline_contract_failures(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_project(root)
            steps = root / "squads" / "demo" / "pipeline" / "steps"
            (root / "squads" / "demo" / "pipeline" / "pipeline.yaml").write_text(
                "squad: demo\nsteps:\n  - consume\n  - collect\n  - publish\n",
                encoding="utf-8",
            )
            (steps / "consume.md").write_text(
                "---\nexecution: inline\nagent: worker\ninputFile: squads/demo/output/focus.md\n---\n",
                encoding="utf-8",
            )
            (steps / "collect.md").write_text(
                "---\ntype: checkpoint\noutputFile: squads/demo/output/focus.md\n---\n",
                encoding="utf-8",
            )
            (steps / "publish.md").write_text(
                "---\ntype: task\nassignee: worker\n---\n", encoding="utf-8"
            )

            report = OpensquadDoctor(root).audit()
            ids = {finding["id"] for finding in report["findings"]}

            self.assertIn("PIPELINE_INPUT_PRODUCED_LATER", ids)
            self.assertIn("PIPELINE_STEP_UNSUPPORTED_EXECUTOR", ids)
            self.assertIn("PIPELINE_ASSIGNEE_WITHOUT_AGENT", ids)
            serialized = json.dumps(report, ensure_ascii=False)
            self.assertNotIn("do-not-read", serialized)

    def test_detects_missing_input_producer_and_memory_artifact(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_project(root)
            steps = root / "squads" / "demo" / "pipeline" / "steps"
            (root / "squads" / "demo" / "pipeline" / "pipeline.yaml").write_text(
                "squad: demo\nsteps:\n  - review\n", encoding="utf-8"
            )
            (steps / "review.md").write_text(
                "---\nexecution: inline\nagent: worker\ninputFile: squads/demo/output/visual-assets.md\n---\n",
                encoding="utf-8",
            )
            (root / "squads" / "demo" / "_memory" / "runs.md").write_text(
                "System.Object[]\n", encoding="utf-8"
            )

            report = OpensquadDoctor(root).audit()
            ids = {finding["id"] for finding in report["findings"]}

            self.assertIn("PIPELINE_INPUT_WITHOUT_PRODUCER", ids)
            self.assertIn("MEMORY_SERIALIZATION_ARTIFACT", ids)

    def test_markdown_and_cli_json_are_machine_readable(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_project(root)
            (root / "squads" / "demo" / "pipeline" / "pipeline.yaml").write_text(
                "squad: demo\nsteps: []\n", encoding="utf-8"
            )
            report = OpensquadDoctor(root).audit()
            markdown = render_markdown(report)
            self.assertIn("# Opensquad Health Report", markdown)

            result = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT_DIR / "audit_project.py"),
                    str(root),
                    "--format",
                    "json",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            parsed = json.loads(result.stdout)
            self.assertEqual(parsed["schema_version"], "1.0")
            self.assertIn(parsed["health"], {"healthy", "degraded", "critical"})

    def test_accepts_utf8_bom_in_operational_files(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_project(root)
            pipeline = root / "squads" / "demo" / "pipeline" / "pipeline.yaml"
            step = root / "squads" / "demo" / "pipeline" / "steps" / "work.md"
            pipeline.write_text("squad: demo\nsteps:\n  - work\n", encoding="utf-8-sig")
            step.write_text(
                "---\nexecution: inline\nagent: worker\n---\n# Work\n",
                encoding="utf-8-sig",
            )
            (root / "squads" / "demo" / "state.json").write_text(
                json.dumps(
                    {
                        "squad": "demo",
                        "status": "idle",
                        "step": {"current": 0, "total": 1, "label": ""},
                        "agents": [],
                        "handoff": None,
                        "startedAt": None,
                        "updatedAt": "2026-01-01T00:00:00Z",
                    }
                ),
                encoding="utf-8-sig",
            )

            report = OpensquadDoctor(root).audit()
            ids = {finding["id"] for finding in report["findings"]}

            self.assertNotIn("PIPELINE_STEP_UNSUPPORTED_EXECUTOR", ids)
            self.assertNotIn("STATE_INVALID_JSON", ids)

    def test_backup_count_excludes_generated_directories(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_project(root)
            (root / "squads" / "demo" / "pipeline" / "pipeline.yaml").write_text(
                "squad: demo\nsteps: []\n", encoding="utf-8"
            )
            (root / "kept.bak").write_text("backup", encoding="utf-8")
            (root / "dist").mkdir()
            (root / "dist" / "copied.bak").write_text("generated", encoding="utf-8")

            report = OpensquadDoctor(root).audit()
            finding = next(
                item for item in report["findings"] if item["id"] == "BACKUP_FILES_PRESENT"
            )

            self.assertIn("1 arquivos .bak", finding["title"])
            self.assertNotIn("copied.bak", finding["evidence"])

    def test_accepts_multiple_declared_outputs_as_input_producers(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_project(root)
            pipeline = root / "squads" / "demo" / "pipeline"
            (pipeline / "pipeline.yaml").write_text(
                "squad: demo\nsteps:\n  - produce\n  - consume\n",
                encoding="utf-8",
            )
            (pipeline / "steps" / "produce.md").write_text(
                "---\nexecution: inline\nagent: worker\noutputFile:\n"
                "  - squads/demo/output/quality.json\n"
                "  - squads/demo/output/review.md\n---\n",
                encoding="utf-8",
            )
            (pipeline / "steps" / "consume.md").write_text(
                "---\nexecution: inline\nagent: worker\n"
                "inputFile: squads/demo/output/review.md\n---\n",
                encoding="utf-8",
            )

            report = OpensquadDoctor(root).audit()
            ids = {finding["id"] for finding in report["findings"]}

            self.assertNotIn("PIPELINE_INPUT_WITHOUT_PRODUCER", ids)


if __name__ == "__main__":
    unittest.main()
