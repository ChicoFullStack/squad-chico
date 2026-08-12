#!/usr/bin/env python3
"""Discover and run quality gates for an Opensquad workspace."""

from __future__ import annotations

import argparse
import json
import locale
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path


OUTPUT_TAIL_LINES = 30
ANSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
SENSITIVE_ENV_RE = re.compile(r"(TOKEN|SECRET|PASSWORD|PASSWD|API[_-]?KEY|PRIVATE[_-]?KEY|CREDENTIAL)", re.IGNORECASE)


@dataclass(frozen=True)
class Gate:
    name: str
    category: str
    command: list[str]
    cwd: Path
    required: bool = True
    skip_reason: str | None = None


@dataclass(frozen=True)
class GateResult:
    name: str
    category: str
    required: bool
    status: str
    command: list[str]
    cwd: str
    duration_seconds: float
    exit_code: int | None
    output_tail: str


def npm_executable() -> str | None:
    return shutil.which("npm.cmd") or shutil.which("npm")


def package_scripts(package_dir: Path) -> dict[str, str]:
    try:
        package = json.loads((package_dir / "package.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    scripts = package.get("scripts")
    if not isinstance(scripts, dict):
        return {}
    return {
        name: command
        for name, command in scripts.items()
        if isinstance(name, str) and isinstance(command, str)
    }


def discover_gates(root: Path, profile: str) -> list[Gate]:
    root = root.resolve()
    gates: list[Gate] = []
    python = sys.executable

    doctor = root / "skills" / "opensquad-doctor" / "scripts" / "audit_project.py"
    if doctor.exists():
        gates.append(
            Gate(
                "opensquad-doctor",
                "structure",
                [python, str(doctor), str(root), "--format", "json", "--fail-on", "high"],
                root,
            )
        )

    contracts = (
        root
        / "skills"
        / "validate-pipeline-contracts"
        / "scripts"
        / "validate_pipeline.py"
    )
    if contracts.exists():
        gates.append(
            Gate(
                "pipeline-contracts",
                "structure",
                [python, str(contracts), str(root), "--format", "json", "--fail-on", "error"],
                root,
            )
        )

    simulator = root / "skills" / "simulate-squad-run" / "scripts" / "simulate_run.py"
    if simulator.exists():
        for manifest in sorted((root / "squads").glob("*/pipeline/pipeline.yaml")):
            squad = manifest.parents[1].name
            gates.append(
                Gate(
                    f"squad-simulation-{squad}",
                    "simulation",
                    [python, str(simulator), str(root), "--squad", squad, "--format", "json"],
                    root,
                )
            )

    ci_policy = root / "skills" / "validate-ci-policy" / "scripts" / "validate_ci.py"
    if ci_policy.exists():
        gates.append(
            Gate(
                "ci-policy",
                "security",
                [python, str(ci_policy), str(root), "--format", "json"],
                root,
            )
        )

    observer = root / "skills" / "observe-squad-runs" / "scripts" / "observe_runs.py"
    if observer.exists():
        gates.append(
            Gate(
                "run-observability",
                "operations",
                [python, str(observer), "report", str(root), "--all", "--format", "json", "--fail-on", "error"],
                root,
            )
        )

    skills_dir = root / "skills"
    if skills_dir.is_dir():
        for test_dir in sorted(skills_dir.glob("*/scripts/tests")):
            if not test_dir.is_dir() or not any(test_dir.glob("test*.py")):
                continue
            skill_name = test_dir.parents[1].name
            gates.append(
                Gate(
                    f"{skill_name}-tests",
                    "tests",
                    [python, "-m", "unittest", "discover", "-s", str(test_dir), "-v"],
                    root,
                )
            )

    dashboard = root / "dashboard"
    dashboard_scripts = package_scripts(dashboard)
    npm = npm_executable()
    tsc = dashboard / "node_modules" / ".bin" / ("tsc.cmd" if os.name == "nt" else "tsc")
    if (dashboard / "tsconfig.json").exists():
        if tsc.exists():
            gates.append(
                Gate(
                    "dashboard-typecheck",
                    "typescript",
                    [str(tsc), "-p", str(dashboard / "tsconfig.json"), "--noEmit"],
                    root,
                )
            )
        else:
            gates.append(
                Gate(
                    "dashboard-typecheck",
                    "typescript",
                    [],
                    root,
                    required=True,
                    skip_reason="TypeScript compiler not found in dashboard/node_modules/.bin.",
                )
            )

    if "test" in dashboard_scripts:
        gates.append(
            Gate(
                "dashboard-unit-tests",
                "tests",
                [npm or "npm", "test"],
                dashboard,
            )
        )

    publisher_scripts_dir = root / "skills" / "instagram-publisher" / "scripts"
    publisher_scripts = package_scripts(publisher_scripts_dir)
    if "test" in publisher_scripts:
        gates.append(
            Gate(
                "instagram-publisher-tests",
                "tests",
                [npm or "npm", "test"],
                publisher_scripts_dir,
            )
        )

    if profile == "full":
        package_dirs = [root, dashboard, root / "skills" / "instagram-publisher" / "scripts"]
        for package_dir in package_dirs:
            if not (package_dir / "package.json").exists():
                continue
            package_name = "root" if package_dir == root else (
                "dashboard" if package_dir == dashboard else "publisher"
            )
            if (package_dir / "package-lock.json").exists():
                gates.append(
                    Gate(
                        f"{package_name}-dependency-audit",
                        "security",
                        [npm or "npm", "audit", "--audit-level=high"],
                        package_dir,
                    )
                )
            name = f"dependencies-{package_name}"
            if npm:
                gates.append(
                    Gate(name, "dependencies", [npm, "ls", "--depth=0"], package_dir)
                )
            else:
                gates.append(Gate(name, "dependencies", ["npm", "ls", "--depth=0"], package_dir))
        if npm and (dashboard / "package.json").exists():
            gates.append(
                Gate("dashboard-build", "build", [npm, "run", "build"], dashboard)
            )
        elif (dashboard / "package.json").exists():
            gates.append(Gate("dashboard-build", "build", ["npm", "run", "build"], dashboard))
        if "test:bundle" in dashboard_scripts:
            gates.append(
                Gate(
                    "dashboard-bundle-budget",
                    "performance",
                    [npm or "npm", "run", "test:bundle"],
                    dashboard,
                )
            )
        if "test:e2e" in dashboard_scripts:
            gates.append(
                Gate(
                    "dashboard-e2e",
                    "tests",
                    [npm or "npm", "run", "test:e2e"],
                    dashboard,
                )
            )

    return gates


def output_tail(output: str) -> str:
    lines = ANSI_RE.sub("", output).replace("\r\n", "\n").splitlines()
    return "\n".join(lines[-OUTPUT_TAIL_LINES:])


def summarize_structured_output(output: str) -> str | None:
    try:
        parsed = json.loads(output)
    except json.JSONDecodeError:
        return None
    findings = parsed.get("findings") or parsed.get("issues")
    if not findings and isinstance(parsed.get("runs"), list):
        findings = [
            item
            for run in parsed["runs"]
            if isinstance(run, dict) and isinstance(run.get("issues"), list)
            for item in run["issues"]
        ]
    if not isinstance(findings, list):
        return None
    lines = []
    for item in findings:
        if not isinstance(item, dict):
            continue
        code = item.get("id") or item.get("code") or "UNKNOWN"
        level = item.get("severity") or item.get("level") or "unknown"
        evidence = item.get("evidence") or ""
        lines.append(f"[{str(level).upper()}] {code}: {evidence}")
    return "\n".join(lines) if lines else None


def decode_output(value: bytes) -> str:
    if not value:
        return ""
    try:
        return value.decode("utf-8")
    except UnicodeDecodeError:
        return value.decode(locale.getpreferredencoding(False), errors="replace")


def run_gate(gate: Gate) -> GateResult:
    started = time.monotonic()
    if gate.skip_reason:
        status = "error" if gate.required else "skip"
        return GateResult(
            gate.name,
            gate.category,
            gate.required,
            status,
            gate.command,
            str(gate.cwd),
            0.0,
            None,
            gate.skip_reason,
        )
    try:
        result = subprocess.run(
            gate.command,
            cwd=gate.cwd,
            capture_output=True,
            check=False,
            env={
                key: value
                for key, value in os.environ.items()
                if key != "NODE_OPTIONS" and not SENSITIVE_ENV_RE.search(key)
            },
        )
        combined = "\n".join(
            part
            for part in (decode_output(result.stdout), decode_output(result.stderr))
            if part
        )
        status = "pass" if result.returncode == 0 else "fail"
        structured = summarize_structured_output(decode_output(result.stdout))
        return GateResult(
            gate.name,
            gate.category,
            gate.required,
            status,
            gate.command,
            str(gate.cwd),
            round(time.monotonic() - started, 3),
            result.returncode,
            structured or output_tail(combined),
        )
    except OSError as exc:
        return GateResult(
            gate.name,
            gate.category,
            gate.required,
            "error",
            gate.command,
            str(gate.cwd),
            round(time.monotonic() - started, 3),
            None,
            str(exc),
        )


def run_matrix(root: Path, profile: str) -> dict[str, object]:
    gates = discover_gates(root, profile)
    results = [run_gate(gate) for gate in gates]
    counts = Counter(result.status for result in results)
    passed = bool(results) and all(
        result.status == "pass" or not result.required for result in results
    )
    return {
        "schema_version": "1.0",
        "profile": profile,
        "passed": passed,
        "summary": {
            "pass": counts["pass"],
            "fail": counts["fail"],
            "skip": counts["skip"],
            "error": counts["error"],
        },
        "gates": [asdict(result) for result in results],
    }


def render_markdown(report: dict[str, object]) -> str:
    summary = report["summary"]
    assert isinstance(summary, dict)
    lines = [
        "# Quality Gate Report",
        "",
        f"- Profile: **{report['profile']}**",
        f"- Result: **{'PASS' if report['passed'] else 'FAIL'}**",
        f"- Pass: {summary['pass']} | Fail: {summary['fail']} | Error: {summary['error']} | Skip: {summary['skip']}",
        "",
        "| Gate | Category | Status | Duration |",
        "|:--|:--|:--|--:|",
    ]
    gates = report["gates"]
    assert isinstance(gates, list)
    for gate in gates:
        lines.append(
            f"| {gate['name']} | {gate['category']} | {str(gate['status']).upper()} | {gate['duration_seconds']}s |"
        )
    for gate in gates:
        if gate["status"] == "pass":
            continue
        lines.extend(
            [
                "",
                f"## {gate['name']} — {str(gate['status']).upper()}",
                "",
                "```text",
                gate["output_tail"] or "No output.",
                "```",
            ]
        )
    return "\n".join(lines) + "\n"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_root", nargs="?", default=".")
    parser.add_argument("--profile", choices=("fast", "full"), default="fast")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = parse_args(argv)
    report = run_matrix(Path(args.project_root), args.profile)
    if args.format == "json":
        sys.stdout.write(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    else:
        sys.stdout.write(render_markdown(report))
    if not report["gates"]:
        return 3
    return 0 if report["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
