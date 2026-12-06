# ADR-0016: Zero-Fake Security Cryptography, Live Telemetry, Semantic AI Drift, Resilience & DXS Strict Typing

## Metadata
- **ID:** ADR-0016
- **Status:** Accepted (Ratified by EAOS Constitutional Amendment Council — 5/5 BFT Synod; 11/11 Federated Boards PASS)
- **Council Audit TX:** `TX-AMEND-888AD592` · **Evolution TX:** `TX-EVO-D7B825FC`
- **Scope:** `dxs/{engineering,evidence,policies}/`, `tools/chaos/{chaos_engine,chaos_daemon}.py`, `kernel/events/stream_replay.py`, `platforms/security/{quantum_envelope,vault_ephemeral,post_quantum_signer}.py`, `platforms/telemetry/{otlp_exporter,telemetry_fitness}.py`, `platforms/performance/async_concurrency.py`, `packages/intelligence/infrastructure/{adapters,model_router}.py`
- **Related:** `ADR-001`, `ADR-0004`, `ADR-006`, `ADR-0007`, `ADR-0012`, `ADR-0014`, `ADR-0015`

## Context
Following Sprint 5 (`ADR-0015`), repository-wide static and zero-fake runtime audits exposed remaining architectural debt across five operational pillars:
1. **DXS Strict Type Safety:** 64 strict MyPy errors existed across 17 core modules under `dxs/engineering/`, `dxs/evidence/`, and `dxs/policies/`.
2. **Chaos Resilience & Event Replay Stubs:** `ChaosEngine` and `AutomatedChaosDaemon` returned hardcoded recovery timings and static resilience flags, while `kernel/events/stream_replay.py` used hardcoded `2026-02-01` timestamps and ignored real time-window filters.
3. **Security Cryptography Placeholders:** `QuantumEnvelopeEncryptionEngine` exposed a hardcoded `"mock_encrypted_payload_data"` default without decryption or integrity checks; `VaultEphemeralSigner` did not sign, verify, or revoke leases; `PostQuantumSignerEngine.verify_attestation` accepted forged non-hex strings and did not recompute commitment hashes.
4. **Telemetry & Concurrency Placeholders:** `OpenTelemetryOTLPExporter` relied on Python's randomized `hash()` without storing exported spans; `TelemetryFitnessBridge` lacked real multi-metric SLA breach evaluation; `ConcurrencyTuningEngine` returned static latency/RPS/hit-ratio constants instead of measured rolling samples and real cache eviction.
5. **AI Drift & FinOps Routing Placeholders:** `ModelDriftGuardAdapter` checked only a single hardcoded phrase (`"arbitrary database access"`), and `FinOpsModelRouter` did not enforce explicit budget and latency SLA telemetry fields.

## Decision
### Sprint 6a — DXS Strict Typing, Real Chaos Resilience & Event Stream Replay
1. **DXS Strict MyPy Compliance:** Eliminate all 64 strict MyPy errors across 17 files in `dxs/engineering/`, `dxs/evidence/`, and `dxs/policies/` using explicit `Callable`, `Iterator`, domain model narrowing, and `dataclasses` type guards without weakening `pyproject.toml` or introducing `# type: ignore` suppressions.
2. **Evidence-Backed Chaos Engineering:** Upgrade `ChaosEngine` (`tools/chaos/chaos_engine.py`) and `AutomatedChaosDaemon` (`tools/chaos/chaos_daemon.py`) to measure real elapsed recovery durations via `time.perf_counter()`, support pluggable recovery probes, execute bounded multi-scenario fault cycles (`LATENCY_SPIKE`, `TRANSIENT_DISCONNECT`, `CACHE_EVICTION`), and emit unique `exp_<hex>` IDs with SHA-256 `evidence_hash`.
3. **Zero-Dependency Kernel Event Stream Replay:** Upgrade `EventStreamReplayEngine` (`kernel/events/stream_replay.py`) strictly within the `.eaos/contracts/repository-contract.yaml` `kernel -> []` boundary (stdlib + `pydantic` only) to use real `datetime.now(UTC)` timestamps, support optional read-only JSONL ledger ingestion, perform honest UTC time-window filtering, and compute deterministic `snapshot_id` and `replay_sha256`.

### Sprint 6b — Zero-Fake Security Crypto, Live Telemetry & Semantic AI Drift
4. **Authenticated Stdlib Cryptography (`platforms/security/`):**
   - `QuantumEnvelopeEncryptionEngine` (`quantum_envelope.py`): Remove `"mock_encrypted_payload_data"`, implement authenticated stream encryption (PBKDF2/SHA3-256 keystream XOR + HMAC-SHA256 MAC tag + nonce) and `decrypt_secret_payload()` raising `ValueError` on tampered ciphertext or wrong key fingerprint.
   - `VaultEphemeralSigner` (`vault_ephemeral.py`): Generate CSPRNG `vtok_<hex>` tokens signed with HMAC-SHA256, track UTC `issued_at`/`expires_at` leases, and enforce `verify_token()` (signature, revocation, expiry) and `revoke_token()`.
   - `PostQuantumSignerEngine` (`post_quantum_signer.py`): Generate unique `proof_<hex>` IDs bound to `artifact_id`, `payload_data`, and `commitment_nonce` via SHA3-256, and enforce strict hex, `dilithium3:` fingerprint, algorithm, and `hmac.compare_digest` verification in `verify_attestation()`.
5. **Live Telemetry OTLP, Fitness Bridge & Concurrency Engine (`platforms/telemetry/`, `platforms/performance/`):**
   - `OpenTelemetryOTLPExporter` (`otlp_exporter.py`): Emit W3C-compatible 16-hex `span_id` and 32-hex `trace_id`, capture spans in a bounded ring buffer (`max_spans=500`) with SHA-256 `evidence_hash`, and expose `list_exported_spans()` and `span_count()`.
   - `TelemetryFitnessBridge` (`telemetry_fitness.py`): Evaluate live SLA breaches across latency (`> 250ms` warning / `> 500ms` critical), error rate (`> 0.01`), memory/CPU (`> 85%`), and health/fitness scores (`< 80.0`) with actionable recommendations and `evidence_hash`.
   - `ConcurrencyTuningEngine` (`async_concurrency.py`): Replace static constants with real rolling telemetry recording (`record_request()`), empirical p99 latency, hit ratio, and RPS calculations, plus honest bounded `batch_evict_splay_cache()` eviction metrics.
6. **Semantic AI Drift Guard & FinOps SLA Router (`packages/intelligence/infrastructure/`):**
   - `ModelDriftGuardAdapter` (`adapters.py`): Enforce forbidden constitutional/security hallucination detection (`"arbitrary database access"`, `"bypass opa"`, `"disable auth"`, `"drop table"`, `"ignore constitution"`, `"hardcode secret"`), compute continuous token + bigram cosine `similarity_score` and `drift_score = round(1.0 - similarity_score, 4)`, classify `PASS` / `WARN_REVIEW` / `FALLBACK_MODEL`, and emit SHA-256 `evidence_hash` while maintaining strict Hexagonal isolation (`packages` never imports `apps`).
   - `FinOpsModelRouter` (`model_router.py`): Enforce explicit `max_budget_usd` and latency SLA constraints (`max_latency_ms`) across local Ollama, fast flash/mini, DeepSeek-R1, and Frontier tiers while reporting `within_budget`, `within_latency_sla`, `estimated_latency_ms`, and `routing_reason`.

## Consequences
- **Positive:** Eliminates silent mock responses across cryptography, telemetry, concurrency, chaos testing, event replay, and AI safety while preserving 100% backward compatibility with existing Gateway routes and Pydantic contracts; establishes strict zero-error MyPy compliance across all 82 DXS core source files.
- **Trade-offs:** Cryptographic primitives intentionally rely solely on Python's audited standard library (`hashlib`, `hmac`, `secrets`, `base64`) to keep zero additional third-party runtime dependencies; production deployments requiring hardware HSM or native NIST ML-KEM/ML-DSA binaries can plug behind the preserved DTO interfaces.
- **Governance:** Every runtime verification output now carries verifiable SHA-256/SHA3-256 evidence digests, and constitutional boundaries (`kernel -> []`, `packages` isolated from `apps`) remain statically enforced.

## Verification
- **Council Ratification:** 5/5 BFT Synod RATIFIED (`TX-AMEND-888AD592`), `EvolutionGovernanceCouncil` APPROVED (`TX-EVO-D7B825FC`), `FederatedGovernanceBoardsAdapter` 11/11 PASS.
- **Sprint 6a Verification:** `uv run mypy dxs/engineering dxs/evidence dxs/policies` (0 errors across 82 files), 63/63 DXS tests, `tests/test_sprint6_resilience_and_replay.py` + `tests/unit/tools/test_chaos_benchmark_suite.py` (9/9 passed), and 86/86 integrated regression tests.
- **Sprint 6b Verification:** `tests/test_sprint6_crypto_telemetry_drift.py`, `tests/security/test_soc_security.py`, `tests/contract/test_zero_fake_runtime.py`, `tests/test_enterprise_capability_routers.py`, full integrated regression sweep, `uv run ruff check`, `uv run mypy --follow-imports=silent`, AST boundary/zero-mock audit, and `.eaos/runtime/*.json` SHA-256 re-materialization.
