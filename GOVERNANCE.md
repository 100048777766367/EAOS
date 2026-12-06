# EAOS Repository Governance Specification

> **Authority:** ARCHITECTURE_CONSTITUTION.md v3.0  
> **Status:** ACTIVE  
> **Role:** Repository Governance Baseline

## 1. Decision Authority Hierarchy
1. `ARCHITECTURE_CONSTITUTION.md` (Supreme Law)
2. Architecture Decision Records (`docs/adr/`)
3. `ENGINEERING_GUIDE.md`
4. Implementation Code

## 2. Monorepo Isolation & Packaging
- Core domain logic is strictly isolated from delivery mechanisms.
- All workspace members in `packages/` must contain valid `pyproject.toml` configurations.
- Dependencies must strictly point inward.