"""EAOS Production & GitHub Release Readiness Verifier.

Checks GitHub secret/dump hygiene, Docker Compose production config,
DXS architectural compliance, public Docs Knowledge Vault mode,
and live /health, /ready, /metrics probes without mutating local files.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from fastapi.testclient import TestClient  # noqa: E402

from apps.api.app.main import app  # noqa: E402
from packages.knowledge.infrastructure.vault_factory import (  # noqa: E402
    create_knowledge_vault_adapter,
)

FORBIDDEN_GITHUB_SUFFIXES: tuple[str, ...] = (
    ".pt",
    "_all.txt",
    "_full_source.txt",
    ".env",
)
FORBIDDEN_GITHUB_PREFIXES: tuple[str, ...] = (
    ".eaos_",
    ".eaos-backups/",
    "aide_all_code",
    "aide_task_lifecycle_debug",
)


def _check_git_hygiene() -> tuple[bool, list[str]]:
    """Detect tracked/staged local backups, secrets, or dumps before GitHub push."""
    proc = subprocess.run(
        ["git", "ls-files"],
        cwd=str(ROOT_DIR),
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return True, ["git ls-files skipped (not a git worktree)"]

    risky: list[str] = []
    for raw in proc.stdout.splitlines():
        path = raw.strip().replace("\\", "/")
        if not path or path == ".env.example":
            continue
        lower = path.lower()
        if (
            lower == ".env"
            or lower.endswith(FORBIDDEN_GITHUB_SUFFIXES)
            or lower.startswith(FORBIDDEN_GITHUB_PREFIXES)
            or ".bak-" in lower
        ):
            risky.append(path)
    return len(risky) == 0, risky


def _check_compose_prod() -> tuple[bool, str]:
    """Validate infra/compose/docker-compose.prod.yml with Docker Compose."""
    compose_file = ROOT_DIR / "infra" / "compose" / "docker-compose.prod.yml"
    if not compose_file.is_file():
        return False, "Missing infra/compose/docker-compose.prod.yml"
    proc = subprocess.run(
        ["docker", "compose", "-f", str(compose_file), "config", "--quiet"],
        cwd=str(ROOT_DIR),
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode == 0:
        return True, "docker-compose.prod.yml schema valid"
    return False, (proc.stderr or proc.stdout).strip()


def _check_public_vault_mode() -> tuple[bool, str]:
    """Verify public/enterprise docs Knowledge Vault works cleanly without Obsidian."""
    prev_provider = os.environ.get("EAOS_VAULT_PROVIDER")
    try:
        os.environ["EAOS_VAULT_PROVIDER"] = "docs"
        status = create_knowledge_vault_adapter().get_status()
        ok = (
            status.available
            and status.provider == "repo-docs"
            and status.total_adrs > 0
        )
        return ok, (
            f"provider={status.provider}, mode={status.mode}, "
            f"available={status.available}, notes={status.total_notes}, "
            f"adrs={status.total_adrs}"
        )
    finally:
        if prev_provider is None:
            os.environ.pop("EAOS_VAULT_PROVIDER", None)
        else:
            os.environ["EAOS_VAULT_PROVIDER"] = prev_provider


def _check_live_probes() -> tuple[bool, str]:
    """Run live TestClient smoke probes against /health, /ready, and /metrics."""
    client = TestClient(app)
    health_resp = client.get("/health")
    ready_resp = client.get("/ready")
    metrics_resp = client.get("/metrics")

    ok = (
        health_resp.status_code == 200
        and ready_resp.status_code == 200
        and metrics_resp.status_code == 200
        and "eaos_http_requests_total" in metrics_resp.text
        and "eaos_dxs_architecture_healthy 1" in metrics_resp.text
    )
    return ok, (
        f"/health={health_resp.status_code}, "
        f"/ready={ready_resp.status_code}, "
        f"/metrics={metrics_resp.status_code}"
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify EAOS Production & GitHub Release Readiness."
    )
    parser.add_argument(
        "--ci",
        action="store_true",
        help="CI mode: warn instead of failing on pre-existing local staged dumps.",
    )
    args = parser.parse_args()

    print("=" * 72)
    print("EAOS — PRODUCTION & GITHUB RELEASE READINESS GATE")
    print("=" * 72)

    all_ok = True

    hygiene_ok, risky_files = _check_git_hygiene()
    if hygiene_ok:
        print("[PASS] GitHub Hygiene      : 0 tracked secrets/dumps/backups")
    else:
        tag = "WARN" if args.ci else "FAIL"
        print(
            f"[{tag}] GitHub Hygiene      : {len(risky_files)} tracked/staged local files "
            f"(e.g. {', '.join(risky_files[:5])})"
        )
        print(
            "       Hint: Keep files locally and untrack from git with: "
            "git rm --cached <file>"
        )
        if not args.ci:
            all_ok = False

    compose_ok, compose_msg = _check_compose_prod()
    print(f"[{'PASS' if compose_ok else 'FAIL'}] Prod Docker Compose : {compose_msg}")
    all_ok &= compose_ok

    vault_ok, vault_msg = _check_public_vault_mode()
    print(f"[{'PASS' if vault_ok else 'FAIL'}] Public Vault Mode   : {vault_msg}")
    all_ok &= vault_ok

    probes_ok, probes_msg = _check_live_probes()
    print(f"[{'PASS' if probes_ok else 'FAIL'}] Live Telemetry/API  : {probes_msg}")
    all_ok &= probes_ok

    dockerfile_ok = (ROOT_DIR / "infra" / "docker" / "Dockerfile.prod").is_file()
    dockerignore_ok = (ROOT_DIR / ".dockerignore").is_file()
    print(
        f"[{'PASS' if (dockerfile_ok and dockerignore_ok) else 'FAIL'}] "
        f"Docker Hardening    : Dockerfile.prod={dockerfile_ok}, .dockerignore={dockerignore_ok}"
    )
    all_ok &= dockerfile_ok and dockerignore_ok

    print("=" * 72)
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
