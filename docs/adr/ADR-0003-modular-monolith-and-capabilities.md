# ADR-0003: Capability-Oriented Modular Monolith

## Metadata
- **ID:** ADR-0003
- **Status:** Accepted
- **Scope:** Monorepo (`apps/`, `packages/`, `platforms/`, `kernel/`, `engine/`, `capabilities/`, `dxs/`, `tools/`)
- **Related:** `PROJECT_CONTEXT.md` (AD-001, AD-002, AD-004, AD-005), `docs/architecture/CAPABILITY_PACKAGE_STANDARD.md`

## Context
Splitting an early-stage enterprise platform into premature microservices creates distributed failure modes, schema drift, and high operational overhead. Conversely, an unstructured monolith degrades into spaghetti coupling.

## Decision
Organize EAOS as a **Capability-Oriented Modular Monolith** inside a single authoritative repository (`D:\EAOS`):
- Each business capability owns an isolated specification in `capabilities/{id}/` and a Hexagonal implementation in `packages/{id}/` with its own `pyproject.toml` workspace member.
- Cross-cutting runtime infrastructure lives in `platforms/`, `kernel/`, and `engine/`; developer experience and AST verification live in `dxs/`.
- External entrypoints (`apps/api`, `apps/aide`, `apps/cli`) stay decoupled from internal package implementations.

## Consequences
- Enables atomic cross-capability refactoring, unified `pytest`/`mypy`/`ruff` gates, and future extraction of any capability into an independent service if scale demands it.
