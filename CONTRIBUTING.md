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

### 3.1 Conventional PR Titles & Commits (CI Enforced)
All Pull Request titles and commit messages must follow **Conventional Commits**:

```text
<type>(<optional-scope>): <concise imperative summary>
```

Allowed types: `feat`, `fix`, `docs`, `refactor`, `security`, `perf`, `test`, `build`, `ci`, `chore`, `revert`.
Examples:
- `feat(governance): enforce 5-board veto audit logging`
- `fix(api): return 503 on /ready when vault adapter is degraded`
- `docs(architecture): add ADR-0042 for dual-mode knowledge vault`

### 3.2 Branching & PR Lifecycle
1. Branch from `main` using a descriptive prefix (`feat/...`, `fix/...`, `docs/...`, `chore/...`, `release/...`). Never push unverified commits directly to `main`.
2. Open a **Draft PR** early if you want architectural feedback; mark **Ready for review** once all local gates pass.
3. Fill out the default [Pull Request Template](.github/PULL_REQUEST_TEMPLATE.md). For specialized flows, append `?template=constitutional_amendment.md` or `?template=release.md` to the GitHub PR URL.
4. Automated **PR Governance Gate** (`.github/workflows/pr-governance.yml`) will validate your title/description, auto-assign `area:*` and `size/*` labels, flag `constitutional-review` when critical paths are touched, and post a blast-radius summary.
5. **Merge Policy:** Prefer **Squash and merge** for feature/fix PRs (keeping `main` linear and auditable) and **Create a merge commit** or fast-forward only for signed release promotions. Delete merged feature branches promptly.

### 3.3 Required Status Checks & Review Rules
- Every PR targeting `main` must pass:
  - `PR Governance Gate`
  - `Lint, Type Check, DXS & Contract Tests`
  - `Build & Push Production API Image`
  - `Static Application Security Testing (SAST)`
- Changes touching `ARCHITECTURE_CONSTITUTION.md`, `GOVERNANCE.md`, `SECURITY.md`, `kernel/`, `packages/governance/`, `packages/identity/`, `infra/`, or `.github/` require explicit **CODEOWNERS / Constitutional ARB approval**.
