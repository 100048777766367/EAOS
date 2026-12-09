## 1. Summary & Motivation

<!-- Concisely explain WHAT changed, WHY it is needed, and link the governing Issue / ADR. -->

- **Problem / Context:**
- **Solution / Approach:**
- **Related Issue / ADR:** Closes #<!-- issue-number --> | ADR: `docs/adr/ADR-XXXX.md` (if applicable)

---

## 2. Classification & Blast Radius

**Change Type** *(check all that apply)*:
- [ ] `feat` — New capability, domain contract, or governance control
- [ ] `fix` — Defect resolution or regression fix
- [ ] `security` — Security hardening, SAST/CVE remediation, or policy enforcement
- [ ] `refactor` — Internal structural improvement (no external contract change)
- [ ] `docs` — Architecture Constitution, System Definition, Stakeholder Model, ADR, or Runbooks
- [ ] `ci` / `chore` — Workflows, Docker/Compose, dependency hygiene, or repository governance

**Affected Architecture Plane(s)**:
- [ ] `kernel/` — Constitutional Council, OPA/Rego policy guard, Merkle/BFT Synod
- [ ] `apps/api/` — API Gateway, task lifecycle, routers, probes
- [ ] `packages/` — Hexagonal domain packages (`governance`, `identity`, `knowledge`, ...)
- [ ] `dxs/` & `tools/` — DXS validator, AST boundary checker, CLI, doctor
- [ ] `platforms/telemetry/` & `infra/` & `observability/` — Prometheus, Loki, Grafana, Docker stack
- [ ] `docs/` & `.github/` — Documentation, ADRs, CI/CD, repository policies

**Breaking Change**:
- [ ] No breaking API, schema, or constitutional changes
- [ ] **YES — Breaking change** *(migration guide and ADR required below)*

---

## 3. Constitutional, Security & Stakeholder Impact

- [ ] Does **not** weaken OPA/Rego policy gates, RBAC, or BFT Synod quorum rules
- [ ] Preserves hexagonal isolation (`kernel/` & `packages/` remain framework-pure; `apps/aide` stays thin)
- [ ] Contains **zero** hardcoded stubs, secrets, `.env` values, dumps, or private lab artifacts
- [ ] If constitutional/security-critical surfaces changed (`ARCHITECTURE_CONSTITUTION.md`, `kernel/`, `packages/governance/`, `packages/identity/`, `infra/`, `.github/`), ARB / Security review is requested

---

## 4. Mandatory Verification Checklist

- [ ] `uv run --frozen ruff check .` — **0 errors**
- [ ] `uv run --frozen mypy kernel apps/api dxs ... --ignore-missing-imports` — **0 errors**
- [ ] `uv run --frozen python -m tools.cli.main validate` — **14/14 checks + 6/6 AST rules PASS**
- [ ] `uv run --frozen python -m pytest ... -q` — **0 regressions**
- [ ] `docker compose -f infra/compose/docker-compose.prod.yml config --quiet` — valid schema
- [ ] `uv run --frozen python scripts/verify_release_readiness.py --ci` — **5/5 gates PASS**

<details>
<summary>Verification Evidence (paste concise local command output)</summary>

```text
# Paste ruff / mypy / validate / pytest / readiness summary here
```

</details>

---

## 5. Rollback & Operational Readiness

- **Rollback Procedure:** `git revert <merge-commit>` *(or specify schema/config rollback steps)*
- **Observability Impact:** *(None / New Prometheus metric / Alert or runbook updated)*
