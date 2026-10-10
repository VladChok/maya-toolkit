# MAYA TOOLKIT — UI SOURCE INVENTORY v0.1

**Status:** PARTIAL / SOURCE-BASED. Initial reference: feature branch `codex/p10-3-fixture-readonly-manager` at `afba5b6970b6f6f3b365816a8e616b708944159d`.

| Item | Current evidence | Disposition |
| --- | --- | --- |
| ToolVault architectural overview | `docs/toolvault/ARCHITECTURE-OVERVIEW.md` | Published, read before UI decisions |
| Browser Manager fixture UI | Described as present in overview | Inspect exact frontend paths and tests before cataloguing components |
| Read-only HTTP API | `toolvault/backend/read_api.py` cited in overview | Contract source; verify at current HEAD |
| UI2-B.1 Floot interactive prototype | Reported separately; no files identified in documented checkout | MISSING SOURCE / visual acceptance pending |
| UI2-B.2 Registry API reconciliation | Reported separately | MISSING SOURCE / contract review pending |
| C.0/C.0.1 and B.0/B.3 local design artifacts | Mentioned as outside Git snapshot | NOT IMPORTED |
| UI screenshots, tokens, Figma/Floot exports, component catalog | Not evidenced in inspected overview | INVENTORY NEEDED |
| C.3 production Registry UI | HOLD | Do not treat as implemented |

## Collection rules
1. Find actual files and record path, ref, owner/source, license and evidence level.
2. For external prototypes, import original export/source where permitted, not a reconstructed mock.
3. Keep raw references separate from accepted design decisions.
4. Add screenshots only when linked to an exact implementation/ref and visual acceptance state.
5. Promote reusable components only after checking dependencies, ownership, and compatibility with the actual UI stack.
6. Never copy private local paths, credentials, purchased proprietary code or personal identifiers into public docs.

## Proposed future structure (not yet populated)
- `UI-DESIGN-SYSTEM.md`: accepted tokens and interaction rules
- `UI-ARCHITECTURE.md`: verified frontend/backend/API boundary
- `UI-CURRENT-HANDOFF.md`: active UI work and gates
- `components/`: reviewed reusable component contracts and implementations
- `screens/`: verified screenshots with provenance
- `references/`: licensed/reference-only material
- `decisions/`: accepted UI decisions

**STOP:** do not claim that the proposed folders or their contents already exist. Next action is a bounded inventory and source review.
