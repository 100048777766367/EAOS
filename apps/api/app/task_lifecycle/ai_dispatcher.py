"""Multi-Provider AI Dispatcher (Gemini, Groq, OpenRouter, Ollama)."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Final

ROOT_DIR: Final[Path] = Path(__file__).resolve().parents[4]

DEFAULT_SYSTEM_INSTRUCTION: Final[str] = (
    "You are the EAOS Autonomous Principal Software Engineer "
    "& Architect ({target_agent}).\n"
    "Enforce 20 Constitution Rules (R1->R20), Hexagonal boundaries, "
    "and Python 3.14+ typing standards.\n"
    "When modifying or creating code, format every file block as:\n"
    "### FILE: <relative_path>\n"
    "```<language>\n"
    "<complete_code>\n"
    "```\n"
    "Always write complete, self-contained, production-ready code."
)


def _is_valid_key(key: str | None) -> bool:
    """Validate if an API key candidate is non-empty and well-formed."""
    if not key:
        return False
    k = key.strip().strip("'\"")
    return (
        len(k) >= 20
        and not k.startswith("YOUR_")
        and not k.startswith(".")
    )


def _sanitize_secret(text: str, secrets: list[str]) -> str:
    """Sanitize any raw API keys from logs, error messages, and URLs."""
    sanitized = text
    for sec in secrets:
        if sec and len(sec) >= 10:
            sanitized = sanitized.replace(sec, f"{sec[:4]}...{sec[-4:]}")
    return re.sub(r"key=[a-zA-Z0-9_\-]+", "key=[REDACTED]", sanitized)


def _load_all_env() -> dict[str, str]:
    """Load .env values without overriding non-empty environment values."""
    loaded: dict[str, str] = {}
    candidates = [ROOT_DIR / ".env", Path.cwd() / ".env"]

    for candidate in candidates:
        if not candidate.exists() or not candidate.is_file():
            continue

        try:
            lines = candidate.read_text(
                encoding="utf-8-sig",
            ).splitlines()

            pending_key: str | None = None
            pending_value: list[str] = []

            def commit() -> None:
                nonlocal pending_key
                nonlocal pending_value

                if pending_key is None:
                    return

                value = "\n".join(pending_value).strip()
                value = value.strip("'\"")

                if pending_key and value:
                    current = os.environ.get(pending_key, "").strip()

                    if not current:
                        os.environ[pending_key] = value
                        loaded[pending_key] = value

                pending_key = None
                pending_value = []

            for raw_line in lines:
                line = raw_line.strip()

                if not line or line.startswith("#"):
                    continue

                if line.startswith("export "):
                    line = line[7:].strip()

                if "=" not in line:
                    if pending_key is not None:
                        pending_value.append(line)
                    continue

                commit()

                key, value = line.split("=", 1)
                key = key.strip()
                value = value.strip()

                if not key:
                    continue

                pending_key = key
                pending_value = [value]

            commit()

        except Exception:
            continue

    return loaded


_load_all_env()


def call_gemini_api(
    prompt: str,
    target_agent: str,
    api_key: str,
    model_candidate: str,
    timeout: float = 20.0,
) -> str:
    """Call Google Gemini REST API via HTTPS with header authorization."""
    clean_key = api_key.strip().strip("'\"")
    models_to_try = [
        model_candidate.replace("models/", "").strip(),
        "gemini-2.5-flash",
        "gemini-flash-latest",
        "gemini-3.7-flash",
        "gemini-2.5-pro",
        "gemini-1.5-flash",
    ]
    last_err: Exception | None = None

    for model in dict.fromkeys(models_to_try):
        if not model:
            continue
        clean_model = model.replace("models/", "").strip()
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{clean_model}:generateContent"
        )
        instruction = DEFAULT_SYSTEM_INSTRUCTION.format(
            target_agent=target_agent
        )
        payload = json.dumps({
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "systemInstruction": {
                "parts": [{"text": instruction}]
            },
            "generationConfig": {
                "temperature": 0.2,
                "maxOutputTokens": 8192,
            },
        }).encode("utf-8")

        req = urllib.request.Request(
            url,
            data=payload,
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": clean_key,
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = resp.read().decode("utf-8")
                data = json.loads(body)
                candidates = data.get("candidates", [])
                if candidates and "content" in candidates[0]:
                    parts = candidates[0]["content"].get("parts", [])
                    if parts and "text" in parts[0]:
                        return str(parts[0]["text"]).strip()
        except urllib.error.HTTPError as exc:
            error_detail = ""
            try:
                error_detail = exc.read().decode(
                    "utf-8", errors="replace"
                )
            except Exception:
                pass
            sanitized = _sanitize_secret(error_detail, [clean_key])
            last_err = RuntimeError(
                f"Gemini HTTP {exc.code} ({clean_model}): {sanitized[:250]}"
            )
        except Exception as exc:
            sanitized_exc = _sanitize_secret(str(exc), [clean_key])
            last_err = RuntimeError(
                f"Gemini Network Error ({clean_model}): {sanitized_exc}"
            )

    raise RuntimeError(f"Gemini API Execution Failed: {last_err}")


def call_openai_compat_api(
    url: str,
    prompt: str,
    target_agent: str,
    api_key: str,
    model: str,
    timeout: float = 20.0,
) -> str:
    """Call OpenAI-compatible APIs (Groq, OpenRouter, DeepSeek, vLLM)."""
    clean_key = api_key.strip().strip("'\"")
    instruction = DEFAULT_SYSTEM_INSTRUCTION.format(
        target_agent=target_agent
    )
    payload = json.dumps({
        "model": model,
        "messages": [
            {"role": "system", "content": instruction},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2,
    }).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {clean_key}",
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return str(data["choices"][0]["message"]["content"]).strip()
    except urllib.error.HTTPError as exc:
        err_body = ""
        try:
            err_body = exc.read().decode("utf-8", errors="replace")
        except Exception:
            pass
        sanitized = _sanitize_secret(err_body, [clean_key])
        raise RuntimeError(
            f"OpenAI-Compat HTTP {exc.code} ({model}): {sanitized[:250]}"
        ) from exc
    except Exception as exc:
        sanitized_exc = _sanitize_secret(str(exc), [clean_key])
        raise RuntimeError(
            f"OpenAI-Compat Network Error ({model}): {sanitized_exc}"
        ) from exc


def call_ollama_api(
    prompt: str,
    target_agent: str,
    base_url: str,
    requested_model: str,
    timeout: float = 20.0,
) -> str:
    """Call local Ollama server instance."""
    base = base_url.rstrip("/")
    url = f"{base}/api/generate"
    instruction = DEFAULT_SYSTEM_INSTRUCTION.format(
        target_agent=target_agent
    )
    payload = json.dumps({
        "model": requested_model,
        "prompt": prompt,
        "system": instruction,
        "stream": False,
        "options": {"temperature": 0.2},
    }).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return str(data.get("response", "")).strip()
    except Exception as exc:
        raise RuntimeError(
            f"Ollama Error ({requested_model}): {exc}"
        ) from exc


def dispatch_live_ai(
    prompt: str,
    target_agent: str,
    model_override: str | None = None,
) -> str:
    """Multi-Provider AI Fallback Engine with Multi-Key Rotation."""
    raw_keys = (
        os.getenv("GEMINI_API_KEYS", "")
        + ","
        + os.getenv("GEMINI_API_KEY", "")
        + ","
        + os.getenv("GOOGLE_API_KEY", "")
    )
    gemini_keys = [
        k.strip() for k in raw_keys.split(",") if _is_valid_key(k)
    ]
    gemini_model = (
        model_override
        or os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
    )

    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    openrouter_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    ollama_url = os.getenv("OLLAMA_BASE_URL", "").strip()

    errors: list[str] = []

    # Priority 1: Gemini (Multi-Key Rotation)
    for idx, key in enumerate(gemini_keys):
        try:
            return call_gemini_api(
                prompt, target_agent, key, gemini_model
            )
        except Exception as exc:
            errors.append(f"Gemini[Key #{idx + 1}]: {exc}")

    # Priority 2: Groq (LLaMA 3.3 70B)
    if _is_valid_key(groq_key):
        try:
            return call_openai_compat_api(
                "https://api.groq.com/openai/v1/chat/completions",
                prompt,
                target_agent,
                groq_key,
                "llama-3.3-70b-versatile",
            )
        except Exception as exc:
            errors.append(f"Groq: {exc}")

    # Priority 3: OpenRouter
    if _is_valid_key(openrouter_key):
        try:
            return call_openai_compat_api(
                "https://openrouter.ai/api/v1/chat/completions",
                prompt,
                target_agent,
                openrouter_key,
                "meta-llama/llama-3.3-70b-instruct",
            )
        except Exception as exc:
            errors.append(f"OpenRouter: {exc}")

    # Priority 4: Ollama Local Node
    if ollama_url and not ollama_url.endswith("99999"):
        try:
            return call_ollama_api(
                prompt,
                target_agent,
                ollama_url,
                os.getenv("OLLAMA_MODEL", "nemotron-mini:latest"),
            )
        except Exception as exc:
            errors.append(f"Ollama: {exc}")

    bullet_errors = (
        "\n  - ".join(errors) if errors else "No valid API keys configured."
    )
    raise RuntimeError(
        f"All AI Providers Failed for [{target_agent}]:\n  - {bullet_errors}"
    )


_dispatch_live_ai = dispatch_live_ai
_call_gemini_api = call_gemini_api
_call_openai_compat_api = call_openai_compat_api
_call_ollama_api = call_ollama_api
_is_valid_key = _is_valid_key
_load_all_env = _load_all_env
