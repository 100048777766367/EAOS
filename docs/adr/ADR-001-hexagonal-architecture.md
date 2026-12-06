# ADR-001: Hexagonal Architecture (Ports & Adapters)

## Metadata
- **ID:** ADR-001
- **Status:** Accepted
- **Scope:** Global Monorepo (`packages/*`, `dxs/`, `apps/`)
- **Related:** `PROJECT_CONTEXT.md` (AD-003), `ARCHITECTURE_CONSTITUTION.md` (P5, P11)

## Context
EAOS is designed for multi-decade evolution across changing databases, web frameworks, AI providers, and deployment runtimes. Tightly coupling business domain logic to external libraries makes upgrades costly and breaks testability.

## Decision
Adopt strict **Hexagonal Architecture (Ports & Adapters)** across all bounded contexts:
1. `domain/`: Pure entities, value objects, domain exceptions, and invariants with zero framework or infrastructure dependencies.
2. `ports/`: Explicit `typing.Protocol` interfaces defining repository, security, AI, and storage contracts.
3. `application/`: Use cases and domain orchestration depending strictly on `ports/` (never concrete adapters).
4. `adapters/` & `composition.py`: Concrete implementations (SQLAlchemy/PostgreSQL, Redis, Qdrant, Obsidian, in-memory fallbacks) wired at the outer boundary.

## Consequences
- Increases structural clarity and enables instant swapping between `Postgres*` and `InMemory*` adapters.
- Requires static enforcement via DXS `ArchitectureChecker` and `tests/fitness/architecture/test_constitution_rules.py`.

## Verification
- Enforced by `tests/fitness/architecture/test_constitution_rules.py`, `tests/architecture/test_architecture_rules.py`, and `packages/identity` (`13/13` tests, `mypy --strict` 0 errors).
