## Constitutional Amendment Proposal (5-Board ARB Review)

> Use this template when proposing changes to `ARCHITECTURE_CONSTITUTION.md`, `GOVERNANCE.md`, `kernel/governance/`, OPA/Rego policies, BFT Synod quorum rules, or system-wide ADRs.

### 1. Amendment Summary
- **Amendment / ADR ID:** `ADR-XXXX`
- **Affected Principle(s):** *(e.g. P1–P12)*
- **Motivation & Architectural Rationale:**

### 2. 5-Board Constitutional Council Impact
- [ ] **Governance Board:** Policy compliance & audit trail verified
- [ ] **Security Board (VETO authority):** Zero privilege escalation, zero auth bypass
- [ ] **Architecture Board:** Monorepo plane boundaries & DXS AST rules preserved
- [ ] **Quality Board:** Contract tests & zero-regression proof attached
- [ ] **Knowledge Board:** `docs/SYSTEM_DEFINITION.md`, `docs/ADR_INDEX.md`, and runbooks updated

### 3. BFT Synod & Compatibility Impact
- **Backward Compatibility:** *(Compatible / Breaking with migration path)*
- **Rollback Strategy:**

### 4. Verification Evidence
<details>
<summary>Constitutional Council & Contract Test Output</summary>

```text
# uv run --frozen python -m pytest tests/contract/test_constitutional_council.py -q
```

</details>
