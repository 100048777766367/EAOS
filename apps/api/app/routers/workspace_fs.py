"""High-Performance Workspace Filesystem and Terminal Execution Router."""

import asyncio
import os
import subprocess
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict

router = APIRouter(
    prefix="/v1/workspace", tags=["Workspace Filesystem & Terminal"]
)

ROOT_DIR = Path(__file__).resolve().parents[4]

IGNORE_DIRS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "node_modules",
    ".idea",
    ".vscode",
    "dist",
    "build",
    ".coverage",
}


def _is_safe_path(target_path: Path) -> bool:
    try:
        resolved = target_path.resolve()
        return resolved.is_relative_to(ROOT_DIR.resolve())
    except (ValueError, RuntimeError):
        return False


class SaveFileRequest(BaseModel):
    model_config = ConfigDict(frozen=True)

    path: str
    content: str


class TerminalExecRequest(BaseModel):
    model_config = ConfigDict(frozen=True)

    command: str
    cwd: str | None = None


@router.get("/files")
async def list_workspace_files() -> dict[str, Any]:
    """Scan workspace using os.walk with early directory pruning."""
    files: list[str] = []
    root_str = str(ROOT_DIR)

    for root, dirs, filenames in os.walk(root_str):
        dirs[:] = [
            d for d in dirs
            if d not in IGNORE_DIRS and not d.startswith(".")
        ]
        for filename in filenames:
            if not filename.startswith("."):
                rel_path = os.path.relpath(
                    os.path.join(root, filename), root_str
                )
                files.append(rel_path.replace("\\", "/"))

    return {
        "status": "SUCCESS",
        "root": root_str,
        "total_files": len(files),
        "files": sorted(files),
    }


@router.get("/file-content")
async def get_file_content(
    path: str = Query(..., description="Relative file path"),
) -> dict[str, Any]:
    """Read content of a specific workspace file safely."""
    clean_rel = path.strip().replace("\\", "/").lstrip("/")
    target = ROOT_DIR / clean_rel

    if not _is_safe_path(target):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access outside workspace boundary is forbidden.",
        )

    if not target.exists() or not target.is_file():
        return {
            "status": "NOT_FOUND",
            "path": clean_rel,
            "content": f"# File not found: {clean_rel}\n",
        }

    try:
        content = target.read_text(encoding="utf-8")
        return {
            "status": "SUCCESS",
            "path": clean_rel,
            "content": content,
        }
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to read file: {exc}",
        ) from exc


@router.post("/file-content", status_code=status.HTTP_200_OK)
async def save_file_content(
    payload: SaveFileRequest,
) -> dict[str, Any]:
    """Save content to a workspace file securely."""
    clean_rel = payload.path.strip().replace("\\", "/").lstrip("/")
    target = ROOT_DIR / clean_rel

    if not _is_safe_path(target):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access outside workspace boundary is forbidden.",
        )

    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(payload.content, encoding="utf-8")
        return {
            "status": "SAVED",
            "path": clean_rel,
            "bytes_written": len(payload.content.encode("utf-8")),
        }
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save file: {exc}",
        ) from exc


@router.post("/terminal/exec", status_code=status.HTTP_200_OK)
async def execute_terminal_command(
    payload: TerminalExecRequest,
) -> dict[str, Any]:
    """Execute a governed shell command inside the monorepo root."""
    cmd = payload.command.strip()
    if not cmd:
        return {
            "status": "EMPTY",
            "exit_code": 0,
            "stdout": "",
            "stderr": "",
        }

    try:
        proc = await asyncio.to_thread(
            subprocess.run,
            cmd,
            shell=True,
            cwd=str(ROOT_DIR),
            capture_output=True,
            text=True,
            timeout=60.0,
        )
        return {
            "status": "SUCCESS" if proc.returncode == 0 else "ERROR",
            "exit_code": proc.returncode,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
        }
    except subprocess.TimeoutExpired:
        return {
            "status": "TIMEOUT",
            "exit_code": 124,
            "stdout": "",
            "stderr": "Command execution timed out after 60 seconds.",
        }
    except Exception as exc:
        return {
            "status": "FAILED",
            "exit_code": 1,
            "stdout": "",
            "stderr": f"Terminal error: {exc}",
        }
