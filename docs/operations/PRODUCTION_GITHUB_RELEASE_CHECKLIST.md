# 🚀 EAOS Production & GitHub Release Checklist (Stages 5–6)

> **Authority:** `ARCHITECTURE_CONSTITUTION.md` v3.0  
> **Scope:** Public Enterprise GitHub release hygiene, CI/CD quality gates, hardened Docker Production Stack, and live Prometheus + Loki + Grafana observability.

---

## 1. Pre-Push GitHub Hygiene

Verify zero secrets, local `.env` files, workstation dumps, or backup directories are tracked before pushing:

```bash
uv run python scripts/verify_release_readiness.py
```

Confirm `.env` is never tracked (only `.env.example` with `EAOS_VAULT_PROVIDER=docs` is committed):

```bash
git ls-files .env
```

If any local reference file was accidentally staged, untrack it **without deleting the local file**:

```bash
git rm --cached <file>
```

---

## 2. Automated CI/CD Quality Gates (`.github/workflows/`)

- `ci.yml`: Ruff (`0 errors`), MyPy Strict (Core + Routers + Telemetry + DXS), `python -m tools.cli.main validate`, verified Pytest contract/unit/DXS suite, `docker compose config --quiet`, and `scripts/verify_release_readiness.py --ci`.
- `docker.yml`: Builds hardened `infra/docker/Dockerfile.prod` (non-root user `eaos`, `.dockerignore`, `/health` `HEALTHCHECK`); pushes to GHCR only on `main` or `v*.*.*` tags.
- `release.yml`: Runs pre-release readiness & test gates before `uv build` and GitHub Release publication.
- `security.yml` & `codeql.yml`: Automated SAST (`bandit`), pinned Trivy filesystem scan (`0.28.0`), and CodeQL.

Run the complete local pre-PR gate:

```bash
uv run ruff check .
uv run python -m tools.cli.main validate
uv run python -m tools.cli.main benchmark
```

---

## 3. Production Docker Stack & Live Telemetry

### Step 3.1 — Configure Production Secrets (never commit `.env.prod`)

```bash
cp .env.example .env.prod
# Rotate ALL placeholders in .env.prod before starting production:
# - EAOS_JWT_SECRET (>= 32 random bytes, required when EAOS_ENV=production)
# - DB_PASSWORD, NEO4J_AUTH, MINIO_ROOT_PASSWORD, GRAFANA_ADMIN_PASSWORD
```

### Step 3.2 — Validate & Start Core + Telemetry Stack

```bash
docker compose -f infra/compose/docker-compose.prod.yml config --quiet

docker compose --env-file .env.prod -f infra/compose/docker-compose.prod.yml up -d --build \
  eaos-postgres-prod eaos-redis-prod eaos-loki-prod \
  eaos-prometheus-prod eaos-grafana-prod eaos-api-prod
```

### Step 3.3 — Verify Live Probes & Governance Endpoints

```bash
curl -fsS http://127.0.0.1:8000/health
curl -fsS http://127.0.0.1:8000/ready
curl -fsS http://127.0.0.1:8000/metrics
curl -fsS http://127.0.0.1:8000/governance/constitution/council
curl -fsS http://127.0.0.1:8000/governance/boards/audit
```

---

## 4. Observability & Continuous Feedback (Stage 6)

- **Prometheus:** `http://127.0.0.1:9090` (scrapes `eaos-api-prod:8000/metrics` every 15s via `observability/prometheus/prometheus.yaml`).
- **Grafana:** `http://127.0.0.1:3000` (auto-provisioned with `EAOS Prometheus` and `EAOS Loki` datasources).
- **Loki:** `http://127.0.0.1:3100/ready`.
- **Automated Degradation Reflection:** Posting metrics with `value >= 500.0` to `POST /telemetry/ingest` records the gauge in `TelemetryService` and triggers `AnalyzeReflectionUseCase`.

---

## 5. Release Tagging & Fast Rollback

```bash
git tag -a v3.0.0 -m "EAOS v3.0.0 Production Release"
git push origin v3.0.0
```
