from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPT_DIR))

from validate_pipeline import PipelineValidator  # noqa: E402


class PipelineValidatorTests(unittest.TestCase):
    def create_base(self, root: Path) -> tuple[Path, Path]:
        steps = root / "squads" / "demo" / "pipeline" / "steps"
        agents = root / "squads" / "demo" / "agents"
        steps.mkdir(parents=True)
        agents.mkdir()
        (root / "squads" / "demo" / "squad-party.csv").write_text(
            "id,name,title,path\nworker,Worker,Worker,./agents/worker.agent.md\n",
            encoding="utf-8",
        )
        (agents / "worker.agent.md").write_text(
            "---\nid: worker\nname: Worker\nexecution: inline\nskills: []\ntasks:\n  - tasks/work.md\n---\n",
            encoding="utf-8",
        )
        (agents / "tasks").mkdir()
        (agents / "tasks" / "work.md").write_text("# Work\n", encoding="utf-8")
        return steps, agents

    def test_accepts_valid_graph(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            steps, _ = self.create_base(root)
            pipeline = root / "squads" / "demo" / "pipeline" / "pipeline.yaml"
            pipeline.write_text(
                "squad: demo\ncheckpoints:\n  - collect\nsteps:\n  - collect\n  - work\n  - review\n",
                encoding="utf-8-sig",
            )
            (steps / "collect.md").write_text(
                "---\ntype: checkpoint\noutputFile: squads/demo/output/focus.md\n---\n",
                encoding="utf-8-sig",
            )
            (steps / "work.md").write_text(
                "---\nexecution: inline\nagent: worker\ninputFile: squads/demo/output/focus.md\noutputFile: squads/demo/output/content.md\n---\n",
                encoding="utf-8",
            )
            (steps / "review.md").write_text(
                "---\nexecution: inline\nagent: worker\ninputFile: squads/demo/output/content.md\noutputFile: squads/demo/output/review.md\non_reject: work\n---\n"
                "## Context Loading\n\n- `squads/demo/output/content.md` — draft\n\n## Instructions\n",
                encoding="utf-8",
            )

            report = PipelineValidator(root).validate()

            self.assertTrue(report["valid"])
            self.assertEqual(report["summary"], {"error": 0, "warning": 0})

    def test_detects_graph_and_executor_failures(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            steps, agents = self.create_base(root)
            (agents / "worker.agent.md").write_text("# no metadata\n", encoding="utf-8")
            pipeline = root / "squads" / "demo" / "pipeline" / "pipeline.yaml"
            pipeline.write_text(
                "squad: demo\ncheckpoints:\n  - collect\nsteps:\n  - consume\n  - collect\n  - publish\n  - review\n",
                encoding="utf-8",
            )
            (steps / "consume.md").write_text(
                "---\nexecution: inline\nagent: worker\ninputFile: squads/demo/output/focus.md\noutputFile: squads/demo/output/content.md\n---\n",
                encoding="utf-8",
            )
            (steps / "collect.md").write_text(
                "---\ntype: checkpoint\noutputFile: squads/demo/output/focus.md\n---\n",
                encoding="utf-8",
            )
            (steps / "publish.md").write_text(
                "---\ntype: task\nassignee: worker\n---\n", encoding="utf-8"
            )
            (steps / "review.md").write_text(
                "---\nexecution: inline\nagent: worker\noutputFile: squads/demo/output/review.md\n---\n"
                "## Context Loading\n\n- `squads/demo/output/visual-assets.md` — visuals\n\n## Instructions\n",
                encoding="utf-8",
            )

            report = PipelineValidator(root).validate()
            codes = {issue["code"] for issue in report["issues"]}

            self.assertFalse(report["valid"])
            self.assertIn("ARTIFACT_PRODUCER_NOT_PRIOR", codes)
            self.assertIn("ARTIFACT_PRODUCER_MISSING", codes)
            self.assertIn("STEP_EXECUTION_UNSUPPORTED", codes)
            self.assertIn("STEP_AGENT_MISSING", codes)
            self.assertIn("AGENT_FRONTMATTER_MISSING", codes)
            self.assertIn("STEP_OUTPUT_UNDECLARED", codes)
            missing_agent = next(
                issue for issue in report["issues"] if issue["code"] == "STEP_AGENT_MISSING"
            )
            self.assertIn("assignee='worker'", missing_agent["evidence"])

    def test_accepts_agent_sidecar_task_directory(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            steps, agents = self.create_base(root)
            direct_task = agents / "tasks" / "work.md"
            direct_task.unlink()
            (agents / "tasks").rmdir()
            sidecar = agents / "worker" / "tasks"
            sidecar.mkdir(parents=True)
            (sidecar / "work.md").write_text("# Work\n", encoding="utf-8")
            (root / "squads" / "demo" / "pipeline" / "pipeline.yaml").write_text(
                "squad: demo\nsteps:\n  - work\n", encoding="utf-8"
            )
            (steps / "work.md").write_text(
                "---\nexecution: inline\nagent: worker\noutputFile: squads/demo/output/content.md\n---\n",
                encoding="utf-8",
            )

            report = PipelineValidator(root).validate()
            codes = {issue["code"] for issue in report["issues"]}

            self.assertNotIn("AGENT_TASK_MISSING", codes)

    def test_rejects_unknown_external_action(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            steps, _ = self.create_base(root)
            (root / "squads" / "demo" / "pipeline" / "pipeline.yaml").write_text(
                "squad: demo\nsteps:\n  - work\n", encoding="utf-8"
            )
            (steps / "work.md").write_text(
                "---\nexecution: inline\nagent: worker\nexternalActions: [telepathy]\n"
                "outputFile: squads/demo/output/content.md\n---\n",
                encoding="utf-8",
            )

            report = PipelineValidator(root).validate()
            codes = {issue["code"] for issue in report["issues"]}

            self.assertIn("STEP_EXTERNAL_ACTION_UNSUPPORTED", codes)

    def test_validates_checkpoint_and_review_references(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            steps, _ = self.create_base(root)
            pipeline = root / "squads" / "demo" / "pipeline" / "pipeline.yaml"
            pipeline.write_text(
                "squad: demo\ncheckpoints:\n  - work\nsteps:\n  - work\n  - approve\n",
                encoding="utf-8",
            )
            (steps / "work.md").write_text(
                "---\nexecution: inline\nagent: worker\noutputFile: squads/demo/output/content.md\n---\n",
                encoding="utf-8",
            )
            (steps / "approve.md").write_text(
                "---\ntype: checkpoint\non_reject: missing-step\n---\n",
                encoding="utf-8",
            )

            report = PipelineValidator(root).validate()
            codes = {issue["code"] for issue in report["issues"]}

            self.assertIn("CHECKPOINT_DECLARATION_MISMATCH", codes)
            self.assertIn("CHECKPOINT_NOT_LISTED", codes)
            self.assertIn("REVIEW_TARGET_UNKNOWN", codes)

    def test_requires_complete_approval_checkpoint_contract(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            steps, _ = self.create_base(root)
            (root / "squads" / "demo" / "pipeline" / "pipeline.yaml").write_text(
                "squad: demo\ncheckpoints:\n  - approve\nsteps:\n  - approve\n",
                encoding="utf-8",
            )
            (steps / "approve.md").write_text(
                "---\ntype: checkpoint\ndecision: approval\n---\n",
                encoding="utf-8",
            )

            report = PipelineValidator(root).validate()
            codes = {issue["code"] for issue in report["issues"]}

            self.assertIn("APPROVAL_CONTRACT_INCOMPLETE", codes)

    def test_publisher_requires_approval_and_quality_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            steps, agents = self.create_base(root)
            party = root / "squads" / "demo" / "squad-party.csv"
            party.write_text(
                party.read_text(encoding="utf-8")
                + "publisher,Publisher,Publisher,./agents/publisher.agent.md\n",
                encoding="utf-8",
            )
            (agents / "publisher.agent.md").write_text(
                "---\nid: publisher\nname: Publisher\nexecution: inline\nskills: []\n---\n",
                encoding="utf-8",
            )
            (root / "squads" / "demo" / "pipeline" / "pipeline.yaml").write_text(
                "squad: demo\nsteps:\n  - publish\n",
                encoding="utf-8",
            )
            (steps / "publish.md").write_text(
                "---\nexecution: inline\nagent: publisher\noutputFile: squads/demo/output/result.md\n---\n",
                encoding="utf-8",
            )

            report = PipelineValidator(root).validate()
            codes = {issue["code"] for issue in report["issues"]}

            self.assertIn("PUBLICATION_APPROVAL_MISSING", codes)
            self.assertIn("PUBLICATION_EVIDENCE_MISSING", codes)

    def test_cli_json_and_gate(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.create_base(root)
            (root / "squads" / "demo" / "pipeline" / "pipeline.yaml").write_text(
                "squad: demo\nsteps:\n  - absent\n", encoding="utf-8"
            )
            result = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT_DIR / "validate_pipeline.py"),
                    str(root),
                    "--format",
                    "json",
                    "--fail-on",
                    "error",
                ],
                capture_output=True,
                text=True,
                check=False,
            )

            report = json.loads(result.stdout)
            self.assertEqual(result.returncode, 2)
            self.assertGreater(report["summary"]["error"], 0)


if __name__ == "__main__":
    unittest.main()
