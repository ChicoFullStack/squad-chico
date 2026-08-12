from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPT_DIR))

from validate_ci import validate_project  # noqa: E402


PIN = "0123456789abcdef0123456789abcdef01234567"


def valid_workflow() -> str:
    return f"""name: CI
on:
  push:
  pull_request:
permissions:
  contents: read
concurrency:
  group: ci-${{{{ github.ref }}}}
  cancel-in-progress: true
jobs:
  test:
    timeout-minutes: 20
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@{PIN}
        with:
          persist-credentials: false
      - uses: actions/setup-node@{PIN}
        with:
          node-version: "22.22.0"
      - uses: actions/setup-python@{PIN}
        with:
          python-version: "3.13.14"
      - run: npm ci
      - run: echo checksum | sha256sum --check && actionlint
      - run: python skills/run-quality-gates/scripts/run_quality_gates.py . --profile fast
      - run: python skills/run-quality-gates/scripts/run_quality_gates.py . --profile full
      - run: npx playwright install --with-deps chromium
      - uses: actions/upload-artifact@{PIN}
        with:
          retention-days: 7
"""


class ValidateCiTests(unittest.TestCase):
    def write_workflow(self, root: Path, content: str) -> None:
        workflows = root / ".github" / "workflows"
        workflows.mkdir(parents=True)
        (workflows / "ci.yml").write_text(content, encoding="utf-8")

    def test_accepts_hardened_workflow(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.write_workflow(root, valid_workflow())
            report = validate_project(root)
            self.assertTrue(report["passed"])
            self.assertEqual(report["findings"], [])

    def test_rejects_mutable_action_and_checkout_credentials(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            content = valid_workflow().replace(f"actions/checkout@{PIN}", "actions/checkout@v6").replace("          persist-credentials: false\n", "")
            self.write_workflow(root, content)
            codes = {finding["id"] for finding in validate_project(root)["findings"]}
            self.assertIn("MUTABLE_ACTION_REF", codes)
            self.assertIn("CHECKOUT_CREDENTIALS", codes)

    def test_inspects_uses_after_a_named_step(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            content = valid_workflow().replace(
                f"      - uses: actions/checkout@{PIN}",
                "      - name: Checkout\n        uses: actions/checkout@v6",
            )
            self.write_workflow(root, content)
            codes = {finding["id"] for finding in validate_project(root)["findings"]}
            self.assertIn("MUTABLE_ACTION_REF", codes)

    def test_requires_safe_credentials_on_every_checkout(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            unsafe_step = f"""      - name: Second checkout
        uses: actions/checkout@{PIN}
"""
            content = valid_workflow().replace("      - uses: actions/setup-node@", unsafe_step + "      - uses: actions/setup-node@")
            self.write_workflow(root, content)
            findings = validate_project(root)["findings"]
            checkout_findings = [finding for finding in findings if finding["id"] == "CHECKOUT_CREDENTIALS"]
            self.assertEqual(len(checkout_findings), 1)

    def test_rejects_privileged_trigger_and_secret(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            content = valid_workflow().replace("  pull_request:\n", "  pull_request_target:\n") + "# ${{ secrets.DEPLOY_TOKEN }}\n"
            self.write_workflow(root, content)
            codes = {finding["id"] for finding in validate_project(root)["findings"]}
            self.assertIn("UNSAFE_TRIGGER", codes)
            self.assertIn("SECRET_REFERENCE", codes)

    def test_requires_job_timeout_and_exact_runtimes(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            content = valid_workflow().replace("    timeout-minutes: 20\n", "").replace("22.22.0", "22")
            self.write_workflow(root, content)
            codes = {finding["id"] for finding in validate_project(root)["findings"]}
            self.assertIn("JOB_TIMEOUT_MISSING", codes)
            self.assertIn("NODE_VERSION_NOT_PINNED", codes)

    def test_rejects_moving_runner_and_publish_commands(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            content = valid_workflow().replace("ubuntu-24.04", "ubuntu-latest") + "      - run: npm publish\n"
            self.write_workflow(root, content)
            codes = {finding["id"] for finding in validate_project(root)["findings"]}
            self.assertIn("RUNNER_NOT_PINNED", codes)
            self.assertIn("PUBLISH_COMMAND", codes)

    def test_rejects_job_write_permissions(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            content = valid_workflow().replace(
                "    timeout-minutes: 20\n",
                "    permissions:\n      pull-requests: write\n    timeout-minutes: 20\n",
            )
            self.write_workflow(root, content)
            codes = {finding["id"] for finding in validate_project(root)["findings"]}
            self.assertIn("JOB_WRITE_PERMISSION", codes)

    def test_comments_do_not_satisfy_required_commands(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            content = valid_workflow().replace("      - run: echo checksum | sha256sum --check && actionlint\n", "      # actionlint sha256sum --check\n")
            self.write_workflow(root, content)
            codes = {finding["id"] for finding in validate_project(root)["findings"]}
            self.assertIn("ACTIONLINT_MISSING", codes)
            self.assertIn("ACTIONLINT_CHECKSUM_MISSING", codes)

    def test_reports_missing_workflow(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            report = validate_project(Path(temp))
            self.assertFalse(report["passed"])
            self.assertEqual(report["findings"][0]["id"], "WORKFLOW_MISSING")


if __name__ == "__main__":
    unittest.main()
