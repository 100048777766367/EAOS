## Production Release PR Checklist

- **Target Release Version:** `vX.Y.Z`
- **Release Branch:** `release/vX.Y-...` -> `main`
- **Changelog Updated:** `CHANGELOG.md` entry verified

### Pre-Release Readiness Gates
- [ ] `uv run --frozen python scripts/verify_release_readiness.py --ci` — **5/5 PASS**
- [ ] `EAOS Enterprise CI Pipeline` — **PASS**
- [ ] `EAOS Docker Build & Publish` (`Dockerfile.prod`) — **PASS**
- [ ] `Security & Vulnerability Scanning` (Bandit + Trivy) — **PASS**
- [ ] `uv build --sdist` artifact & `SHA256SUMS.txt` verified
- [ ] Zero private workstation / experimental / secret files staged

### Post-Merge Actions
- [ ] Push annotated SemVer tag `vX.Y.Z` on `main`
- [ ] Verify GitHub Release assets (`*.tar.gz`, `SHA256SUMS.txt`) and GHCR image tag `vX.Y.Z`
