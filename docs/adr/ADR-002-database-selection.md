# ADR-002: PostgreSQL + pgvector Primary Multi-Model Persistence

## Metadata
- **ID:** ADR-002
- **Status:** Accepted
- **Scope:** `packages/*`, `infra/compose/docker-compose.prod.yml`
- **Governed By:** `ARCHITECTURE_CONSTITUTION.md` (P5, P12)

## Context
EAOS requires transactional ACID storage for capability entities, identity records, and audit state, alongside JSONB flexibility and vector similarity search, while preserving zero-friction local testing when external databases are offline.

## Decision
1. Use **PostgreSQL 16 (`pgvector/pgvector:pg16`)** as the primary relational and vector persistence engine in production (`PostgresUserRepository`, `PostgresKnowledgeRepository`, `PostgresRLSAdapter`).
2. Pair PostgreSQL with **Redis 7** (Splay cache / rate limiting), **Qdrant** (dedicated high-scale RAG vectors), **Neo4j** (knowledge ontology graph), and **MinIO** (S3 object evidence).
3. Maintain pure `InMemory*` port implementations as graceful fallback adapters for local development and isolated unit testing.

## Consequences
- **Pros:** Unifies relational integrity, JSONB, RLS tenancy, and baseline vector storage in one engine while keeping tests fast and deterministic via `InMemory*` adapters.
- **Cons:** High-volume vector workloads should offload HNSW queries to Qdrant.

## Verification
- `infra/compose/docker-compose.prod.yml` defines `pgvector/pgvector:pg16` with healthchecks; `PostgresUserRepository` implements `UserRepository` port using SQLAlchemy Core.
