# ADR-0001: AIDE as a Thin Client Human Gateway

## Metadata
- **ID:** ADR-0001
- **Status:** Accepted
- **Scope:** `apps/aide` (`:6932`) ↔ `apps/api` (`:8000`)
- **Governed By:** `ARCHITECTURE_CONSTITUTION.md` (P4, P5, R1 `INTELLIGENCE != AUTHORITY`)

## Context
AIDE (`apps/aide`, React 19 SPA) is the enterprise IDE and Control Room surface. Duplicating orchestration, policy evaluation, or cryptographic evidence sealing inside the frontend would create split-brain authority and violate Constitutional boundaries.

## Decision
AIDE is strictly a presentation and interaction gateway (Thin Client). It communicates exclusively with `apps/api` over versioned REST and WebSocket contracts, supporting a Dual-Adapter UI mode (`MockEaosAdapter` / `RealEaosAdapter`) with zero private execution or authorization authority.

## Consequences
- Preserves Single Source of Truth and policy enforcement inside `apps/api`.
- Keeps the frontend lightweight, replaceable, and verifiable against API contracts.

## Verification
- Verified via `apps/aide` TypeScript check (`tsc --noEmit`) and Gateway REST/WS duplex contract checks.
