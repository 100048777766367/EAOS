"""EAOS Enterprise Tools CLI delegating to real DXS checkers and live benchmarks."""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

from dxs.cli.main import main as dxs_cli_main
from tools.doctor.engine import EAOSDoctorEngine

ROOT_DIR = Path(__file__).resolve().parents[2]


def _run_dxs(subcommand: list[str]) -> int:
    """Delegate execution to the real DXS CLI entrypoint."""
    saved_argv = list(sys.argv)
    try:
        sys.argv = ["eaos", "--root", str(ROOT_DIR), *subcommand]
        return dxs_cli_main()
    finally:
        sys.argv = saved_argv


def run_doctor() -> int:
    """Run real DXS repository doctor and Enterprise Doctor diagnostics."""
    dxs_code = _run_dxs(["doctor"])
    engine = EAOSDoctorEngine(workspace_root=ROOT_DIR)
    report = engine.diagnose_system()
    print(
        f"[Enterprise Doctor] Score={report.overall_health_score:.1f}/100 "
        f"({report.passed_checks}/{report.total_checks} checks passed)"
    )
    return dxs_code


def run_validate() -> int:
    """Run real DXS repository validation and AST architecture checks."""
    val_code = _run_dxs(["validate"])
    diag_code = _run_dxs(["self-diagnostics"])
    return 0 if (val_code == 0 and diag_code == 0) else 1


def run_benchmark() -> int:
    """Execute real timed verification suite and DXS checks (zero mocks)."""
    targets: list[tuple[str, list[str]]] = [
        ("DXS Doctor", [sys.executable, "-m", "dxs.cli.main", "--root", str(ROOT_DIR), "doctor"]),
        (
            "DXS Self-Diagnostics",
            [sys.executable, "-m", "dxs.cli.main", "--root", str(ROOT_DIR), "self-diagnostics"],
        ),
        (
            "Core Contract Pytest",
            [
                sys.executable,
                "-m",
                "pytest",
                "dxs/tests/test_cli.py",
                "tests/contract/test_constitutional_council.py",
                "tests/contract/test_swe_agent_contracts.py",
                "-q",
                "-p",
                "no:warnings",
            ],
        ),
    ]
    print("=" * 72)
    print("EAOS — REAL BENCHMARK & QUALITY BENCH SUITE")
    print("=" * 72)
    overall_ok = True
    for label, cmd in targets:
        t0 = time.perf_counter()
        proc = subprocess.run(
            cmd,
            cwd=str(ROOT_DIR),
            capture_output=True,
            text=True,
            check=False,
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        status = "PASS" if proc.returncode == 0 else "FAIL"
        overall_ok &= proc.returncode == 0
        print(f"[{status}] {label:<24} : {elapsed_ms:8.1f} ms (exit={proc.returncode})")
        if proc.returncode != 0:
            err_tail = (proc.stderr or proc.stdout).strip().splitlines()[-3:]
            for line in err_tail:
                print(f"       {line}")
    print("=" * 72)
    return 0 if overall_ok else 1


def main(argv: list[str] | None = None) -> int:
    """Dispatch CLI commands to real DXS checkers or live benchmark."""
    args = list(argv) if argv is not None else sys.argv[1:]
    cmd = args[0] if args else "doctor"
    if cmd == "doctor":
        return run_doctor()
    if cmd == "validate":
        return run_validate()
    if cmd == "benchmark":
        return run_benchmark()
    return _run_dxs(args)


if __name__ == "__main__":
    raise SystemExit(main())
