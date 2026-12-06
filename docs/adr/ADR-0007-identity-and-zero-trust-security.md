# ADR-0007: Identity Hexagonal Boundary, Production JWT Secret & Observability

## Metadata
- **ID:** ADR-0007
- **Status:** Accepted
- **Scope:** `packages/identity/`, `observability/`, `infra/compose/docker-compose.prod.yml`
- **Related:** `ARCHITECTURE_CONSTITUTION.md` (P5, P10), `docs/operations/03_Secret_Rotation_Key_Management.md`

## Context
Previous audits revealed Hexagonal boundary violations in `packages/identity` (duplicate `UserRepository` ports, Pydantic in `domain/`, container importing concrete adapters, ephemeral random JWT secret on restart, and stubbed Postgres adapter) as well as a missing centralized log backend (Loki).

## Decision
1. **Strict Identity Hexagonal Isolation:** Unify on `packages/identity/ports/repository.py`, keep `domain/` free of Pydantic/SQLAlchemy, isolate `IdentityContainer` to Ports only, and wire concrete adapters in `packages/identity/composition.py` (`create_identity_container()`).
2. **Real Persistence & Fail-Safe Secrets:** Implement `PostgresUserRepository` using SQLAlchemy Core (`eaos_identity_users`), and require `EAOS_JWT_SECRET` in `HMACJWTService` whenever `EAOS_ENV=production` (ephemeral fallback allowed only in development with warning).
3. **Full Observability Stack:** Pair OTEL + Prometheus + Grafana with **Grafana Loki v3** (`observability/loki/loki-config.yaml`, Grafana datasource provisioning, and `eaos-loki-prod` in `docker-compose.prod.yml`).

## Verification
- Verified by `tests/test_identity_package.py` (`13/13 PASS`), `mypy --strict packages/identity` (0 errors), and YAML validation on all Loki/Compose files.
