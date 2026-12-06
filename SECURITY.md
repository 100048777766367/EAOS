# Security Policy

## Supported Versions

Security updates and patches are actively maintained for the following EAOS baselines:

| Version | Supported |
| :--- | :---: |
| `3.0.x` (Centennial Baseline) | ✅ Supported |
| `< 3.0` (Legacy Archival Baselines) | ❌ Unsupported |

## Security Architecture Baseline

- **Zero-Trust Policy Enforcement:** Critical mutations and constitutional changes are gated by OPA/Rego evaluation (`NativeRegoCompiler`) and 5-Board Constitutional Council BFT consensus (`Security Board` and `Governance Board` hold explicit VETO authority).
- **Production Secret Hygiene:** `EAOS_JWT_SECRET` is mandatory when `EAOS_ENV=production`; default development credentials are never accepted in production deployments. `.env` files, private keys, and local workstation dumps are excluded via `.gitignore`, `.dockerignore`, and `scripts/verify_release_readiness.py`.
- **Container Hardening:** `infra/docker/Dockerfile.prod` runs as non-root user (`uid 10001`), and `infra/compose/docker-compose.prod.yml` enforces `no-new-privileges:true`, `cap_drop: ALL`, and loopback-only (`127.0.0.1`) port bindings by default.
- **Automated Scanning:** GitHub Actions runs CodeQL, Bandit SAST, and Trivy filesystem vulnerability scans on `main`, PRs, and weekly schedules.

## Reporting a Vulnerability

**Please do not report security vulnerabilities via public GitHub issues.**

1. Use **GitHub Private Vulnerability Reporting** (`Security` tab → `Report a vulnerability`) on this repository.
2. Include affected module/endpoint, reproduction steps, impact assessment, and suggested mitigation if known.
3. Maintainers acknowledge security reports within **48 hours** and coordinate remediation, regression tests, and disclosure advisories.
