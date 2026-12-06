# Contributing to EAOS

Thank you for contributing to the **Enterprise Architecture Operating System (EAOS)**. All contributions must uphold [ARCHITECTURE_CONSTITUTION.md](ARCHITECTURE_CONSTITUTION.md) v3.0 and pass automated verification gates.

---

## 1. Architectural Rules

- **Preserve Monorepo Boundaries:** Keep domain logic isolated inside `packages/` and `kernel/`. Keep `apps/aide` a thin presentation layer; business execution and governance live in `apps/api`, `kernel/`, and `packages/`.
- **Architecture First (`P4`):** Any significant architectural or contract change requires an ADR in `docs/adr/` indexed in `docs/ADR_INDEX.md`.
- **Python 3.14+ Strict Standard:** Full type annotations (`mypy --strict` clean), Pydantic v2 models, Ruff clean (`0` errors).
- **Zero-Fake Discipline:** Never merge hardcoded stub responses or bypassed policy checks into production routes or verification tools.
- **No Personal / Experimental Leaks:** Never commit `.env`, API tokens, workstation backups, model weights (`*.pt`), or scratch dumps.

---

## 2. Local Development & Mandatory Pre-PR Checks

```bash
# Install locked dependencies
uv sync --frozen --all-groups

# 1. Lint check (must be 0 errors)
uv run ruff check .

# 2. Strict type checks (core, routers, telemetry, DXS)
uv run mypy kernel apps/api dxs platforms/telemetry/observability.py \
  scripts/verify_release_readiness.py tools/cli/main.py --ignore-missing-imports

# 3. DXS validation & AST boundary checks
uv run python -m tools.cli.main validate

# 4. Contract, unit, and CLI tests
uv run pytest tests/unit/tools/ tests/contract/ tests/test_autonomous_swe_lifecycle.py \
  tests/test_obsidian_vault.py tests/test_identity_package.py dxs/tests/test_cli.py -q

# 5. Release hygiene, Docker Compose schema & live API smoke probes
uv run python scripts/verify_release_readiness.py
```

---

## 3. Commit & Pull Request Standards

- Use **Conventional Commits** (`feat(scope): ...`, `fix(scope): ...`, `docs(scope): ...`, `chore(scope): ...`).
- Open Pull Requests against `main` from a focused feature or release branch (never push unverified work directly to `main`).
- Include exact verification command outputs in your PR description.
