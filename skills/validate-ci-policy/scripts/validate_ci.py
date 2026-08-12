#!/usr/bin/env python3
"""Validate GitHub Actions workflows against the Squad Chico CI policy."""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path


ACTION_RE = re.compile(r"^\s*(?:-\s*)?uses:\s*[\"']?([^\"'\s#]+)", re.MULTILINE)
FULL_SHA_RE = re.compile(r"^[0-9a-fA-F]{40}$")
JOB_RE = re.compile(r"^  ([A-Za-z0-9_-]+):\s*(?:#.*)?$")
REMOTE_SHELL_RE = re.compile(r"(?:curl|wget)[^\n|]*\|\s*(?:ba)?sh\b", re.IGNORECASE)
PUBLISH_COMMAND_RE = re.compile(r"(?mi)^\s*(?!#)(?:run:\s*)?.*\b(?:npm\s+publish|npm\s+run\s+publish|docker\s+push|kubectl\s+apply|gh\s+release|vercel\s+deploy)\b")


@dataclass(frozen=True)
class Finding:
    id: str
    severity: str
    file: str
    line: int
    evidence: str
    remediation: str


def line_number(content: str, needle: str) -> int:
    index = content.find(needle)
    return content.count("\n", 0, max(index, 0)) + 1


def add(
    findings: list[Finding],
    code: str,
    file: Path,
    content: str,
    evidence: str,
    remediation: str,
    needle: str = "",
) -> None:
    findings.append(Finding(code, "error", file.as_posix(), line_number(content, needle) if needle else 1, evidence, remediation))


def top_level_block(content: str, key: str) -> str | None:
    lines = content.splitlines()
    for index, line in enumerate(lines):
        if re.fullmatch(rf"{re.escape(key)}:\s*(?:#.*)?", line):
            block = [line]
            for child in lines[index + 1 :]:
                if child and not child[0].isspace() and not child.lstrip().startswith("#"):
                    break
                block.append(child)
            return "\n".join(block)
    return None


def job_names_without_timeout(content: str) -> list[str]:
    lines = content.splitlines()
    in_jobs = False
    jobs: dict[str, list[str]] = {}
    current: str | None = None
    for line in lines:
        if line == "jobs:":
            in_jobs = True
            continue
        if in_jobs and line and not line[0].isspace() and not line.lstrip().startswith("#"):
            break
        if not in_jobs:
            continue
        match = JOB_RE.fullmatch(line)
        if match:
            current = match.group(1)
            jobs[current] = []
        elif current is not None:
            jobs[current].append(line)
    return [name for name, body in jobs.items() if not any(re.match(r"^    timeout-minutes:\s*\d+", line) for line in body)]


def job_permission_writes(content: str) -> list[str]:
    lines = content.splitlines()
    offenders: list[str] = []
    current_job: str | None = None
    in_jobs = False
    for index, line in enumerate(lines):
        if line == "jobs:":
            in_jobs = True
            continue
        if in_jobs and line and not line[0].isspace() and not line.lstrip().startswith("#"):
            break
        if not in_jobs:
            continue
        match = JOB_RE.fullmatch(line)
        if match:
            current_job = match.group(1)
            continue
        if current_job is None or not re.match(r"^    permissions:\s*", line):
            continue
        if re.search(r"\bwrite-all\b", line):
            offenders.append(current_job)
            continue
        for child in lines[index + 1 :]:
            if child and not child.startswith("      "):
                break
            if re.match(r"^      \S+:\s*write\s*(?:#.*)?$", child):
                offenders.append(current_job)
                break
    return offenders


def unsafe_checkout_lines(content: str) -> list[int]:
    lines = content.splitlines()
    unsafe: list[int] = []
    for index, line in enumerate(lines):
        if not re.match(r"^\s*(?:-\s*)?uses:\s*[\"']?actions/checkout@", line):
            continue
        indent = len(line) - len(line.lstrip())
        if line.lstrip().startswith("- uses:"):
            step_start = index
            step_indent = indent
        else:
            step_indent = max(indent - 2, 0)
            step_start = index
            for candidate in range(index - 1, -1, -1):
                candidate_line = lines[candidate]
                candidate_indent = len(candidate_line) - len(candidate_line.lstrip())
                if candidate_indent == step_indent and candidate_line.lstrip().startswith("-"):
                    step_start = candidate
                    break
        step_end = len(lines)
        for candidate in range(index + 1, len(lines)):
            candidate_line = lines[candidate]
            candidate_indent = len(candidate_line) - len(candidate_line.lstrip())
            if candidate_indent == step_indent and candidate_line.lstrip().startswith("-"):
                step_end = candidate
                break
            if candidate_line and candidate_indent < step_indent:
                step_end = candidate
                break
        step = "\n".join(lines[step_start:step_end])
        if not re.search(r"(?m)^\s+persist-credentials:\s*false\s*(?:#.*)?$", step):
            unsafe.append(index + 1)
    return unsafe


def validate_workflow(file: Path, root: Path) -> tuple[list[Finding], str]:
    content = file.read_text(encoding="utf-8")
    findings: list[Finding] = []
    display_file = file.relative_to(root)

    if re.search(r"(?m)^\s*pull_request_target\s*:", content):
        add(findings, "UNSAFE_TRIGGER", display_file, content, "pull_request_target is enabled.", "Use pull_request without privileged secrets.", "pull_request_target")
    if re.search(r"\bsecrets\.[A-Za-z0-9_]+", content):
        add(findings, "SECRET_REFERENCE", display_file, content, "CI references a repository secret.", "Keep validation independent of secrets.", "secrets.")
    if REMOTE_SHELL_RE.search(content):
        add(findings, "REMOTE_SHELL_PIPE", display_file, content, "Remote content is piped to a shell.", "Install tools from pinned packages or verified releases.")
    if PUBLISH_COMMAND_RE.search(content):
        add(findings, "PUBLISH_COMMAND", display_file, content, "CI contains a publication or deployment command.", "Keep publication and deployment outside this validation workflow.")
    if re.search(r"(?m)^\s*runs-on:\s*[^\n#]*latest\s*(?:#.*)?$", content):
        add(findings, "RUNNER_NOT_PINNED", display_file, content, "A job uses a moving runner alias.", "Pin an explicit supported runner image such as ubuntu-24.04.", "runs-on:")

    permissions = top_level_block(content, "permissions")
    if permissions is None or not re.search(r"(?m)^\s+contents:\s*read\s*$", permissions):
        add(findings, "LEAST_PRIVILEGE_MISSING", display_file, content, "Top-level contents: read permission is missing.", "Declare permissions with contents: read.")
    elif re.search(r"(?m)^\s+\S+:\s*write\s*$", permissions):
        add(findings, "WRITE_PERMISSION", display_file, content, "A write permission is granted.", "Remove write permissions from validation workflows.", "write")
    for job in job_permission_writes(content):
        add(findings, "JOB_WRITE_PERMISSION", display_file, content, f"Job grants a write permission: {job}", "Remove job-level write permissions from validation workflows.", f"  {job}:")

    concurrency = top_level_block(content, "concurrency")
    if concurrency is None or not re.search(r"cancel-in-progress:\s*true", concurrency):
        add(findings, "CONCURRENCY_MISSING", display_file, content, "Obsolete runs are not cancelled.", "Add top-level concurrency with cancel-in-progress: true.")

    actions = ACTION_RE.findall(content)
    for action in actions:
        if action.startswith("./"):
            continue
        if action.startswith("docker://"):
            if "@sha256:" not in action:
                add(findings, "MUTABLE_ACTION_REF", display_file, content, f"Mutable container action: {action}", "Pin the image by sha256 digest.", action)
            continue
        if "@" not in action:
            add(findings, "ACTION_REF_MISSING", display_file, content, f"Action has no ref: {action}", "Pin the action to a full commit SHA.", action)
            continue
        ref = action.rsplit("@", 1)[1]
        if not FULL_SHA_RE.fullmatch(ref):
            add(findings, "MUTABLE_ACTION_REF", display_file, content, f"Action is not pinned to a full SHA: {action}", "Replace the tag with a verified 40-character commit SHA.", action)

    for checkout_line in unsafe_checkout_lines(content):
        findings.append(
            Finding(
                "CHECKOUT_CREDENTIALS",
                "error",
                display_file.as_posix(),
                checkout_line,
                "A checkout step keeps Git credentials.",
                "Set persist-credentials: false on this checkout step.",
            )
        )

    for job in job_names_without_timeout(content):
        add(findings, "JOB_TIMEOUT_MISSING", display_file, content, f"Job has no timeout: {job}", "Add timeout-minutes to the job.", f"  {job}:")

    if not re.search(r"node-version:\s*[\"']?\d+\.\d+\.\d+", content):
        add(findings, "NODE_VERSION_NOT_PINNED", display_file, content, "Node.js is not pinned to an exact version.", "Use a complete semantic version.")
    if not re.search(r"python-version:\s*[\"']?\d+\.\d+\.\d+", content):
        add(findings, "PYTHON_VERSION_NOT_PINNED", display_file, content, "Python is not pinned to an exact version.", "Use a complete semantic version.")

    return findings, content


def validate_project(root: Path) -> dict[str, object]:
    root = root.resolve()
    workflow_dir = root / ".github" / "workflows"
    workflows = sorted([*workflow_dir.glob("*.yml"), *workflow_dir.glob("*.yaml")]) if workflow_dir.is_dir() else []
    findings: list[Finding] = []
    executable_content = ""

    if not workflows:
        findings.append(Finding("WORKFLOW_MISSING", "error", ".github/workflows", 1, "No GitHub Actions workflow found.", "Create a CI workflow."))
    for workflow in workflows:
        workflow_findings, content = validate_workflow(workflow, root)
        findings.extend(workflow_findings)
        executable_content += "\n" + "\n".join(
            line for line in content.splitlines() if not line.lstrip().startswith("#")
        )

    required = {
        "FAST_GATE_MISSING": ("--profile fast", "Run the fast quality gate."),
        "FULL_GATE_MISSING": ("--profile full", "Run the full quality gate before merge."),
        "NPM_CI_MISSING": ("npm ci", "Install dependencies from lockfiles with npm ci."),
        "ACTIONLINT_MISSING": ("actionlint", "Run a checksum-verified Actionlint release."),
        "ACTIONLINT_CHECKSUM_MISSING": ("sha256sum --check", "Verify the Actionlint archive checksum before extraction."),
        "PLAYWRIGHT_INSTALL_MISSING": ("playwright install --with-deps chromium", "Install only Chromium and its Linux dependencies."),
        "FAILURE_ARTIFACT_MISSING": ("actions/upload-artifact@", "Upload failure diagnostics with a pinned action."),
        "ARTIFACT_RETENTION_MISSING": ("retention-days:", "Set explicit artifact retention."),
    }
    for code, (needle, remediation) in required.items():
        if workflows and needle not in executable_content:
            findings.append(Finding(code, "error", ".github/workflows", 1, f"Required CI contract is absent: {needle}", remediation))

    findings.sort(key=lambda item: (item.file, item.line, item.id))
    error_count = sum(item.severity == "error" for item in findings)
    return {
        "schema_version": "1.0",
        "passed": error_count == 0,
        "summary": {"errors": error_count, "warnings": len(findings) - error_count},
        "workflows": [str(path.relative_to(root)).replace("\\", "/") for path in workflows],
        "findings": [asdict(item) for item in findings],
    }


def render_markdown(report: dict[str, object]) -> str:
    summary = report["summary"]
    assert isinstance(summary, dict)
    lines = ["# CI Policy Report", "", f"- Result: **{'PASS' if report['passed'] else 'FAIL'}**", f"- Errors: {summary['errors']} | Warnings: {summary['warnings']}"]
    findings = report["findings"]
    assert isinstance(findings, list)
    for finding in findings:
        lines.extend(["", f"## {finding['id']} — {finding['severity'].upper()}", "", f"- File: `{finding['file']}:{finding['line']}`", f"- Evidence: {finding['evidence']}", f"- Remediation: {finding['remediation']}"])
    return "\n".join(lines) + "\n"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_root", nargs="?", default=".")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = parse_args(argv)
    report = validate_project(Path(args.project_root))
    if args.format == "json":
        sys.stdout.write(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    else:
        sys.stdout.write(render_markdown(report))
    return 0 if report["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
