# Maya ToolVault P9.3 — P8 Source Provenance and Admission Review

Status: SOURCE VERIFIED / ARCHIVE_ONLY / ADMISSION REVIEW / TAKE=0
Source: [PR #1](https://github.com/VladChok/maya-toolkit/pull/1) @ `9c64efe6cc28da33f694effbcdebd72838070852`
Report date: 2026-10-09
Authoritative library update: [registry at 610ea1bd](https://github.com/VladChok/maya-toolkit/blob/610ea1bd2a89eb8a359e35196a48f17fd5d3741f/contracts/REGISTRY-maya-toolvault-library-v0.1.json)

## PR verification

At review: OPEN, merged=false, base main, exact head `9c64efe6cc28da33f694effbcdebd72838070852`, 11 changed files (10 Python scripts and README). All 10 Python files were retrieved at the head SHA and their Git blob SHAs recorded in the library registry. Recovery README classifies files ARCHIVE_ONLY and reports 10/10 AST PASS, original source SHA256 checked pre-export, 8 absolute paths redacted, Export Gate PASS. These are *source author attestations*, not independent reproduction during this review. No Maya script was executed.

## Source provenance findings

- All ten inspected files use Python standard-library imports. No explicit third-party attribution/license/SPDX markers were found in the inspected script header/code scan. **Absence of such markers is not evidence of original ownership.**
- Generalized preflight, hashing, planning, journaling, rollback and isolated-sandbox concepts are common techniques. No external authorship can be established solely from similarity or lack of attribution.
- Original SHA256 values / per-file source-to-redacted-export reconciliation manifest are not in the inspected PR README. Git blob hashes identify exact committed *redacted* versions, not original raw bytes. Do not equate Git blob SHA with SHA256.
- GitHub repository-level license recognition and dependency rights were not established. Third-party code fragment clearance, author attribution requirements and license admission remain **NOT PROVEN**.
- README indicates 8 machine-specific paths replaced by `<LOCAL_PATH>`; archived copies contain these placeholders and cannot be assumed compatible with historical test outputs.

## Source-level architecture classification

| P8 phase | Source | Mechanism found | Verdict | Evidence/limit |
|---|---|---|---|---|
| P8.2 | [preflight](https://github.com/VladChok/maya-toolkit/blob/9c64efe6cc28da33f694effbcdebd72838070852/toolvault/recovery/p8/scripts/maya_toolvault_p82_preflight_fixed.py) | manifest schema, SHA256, destination collision states | ADAPT | Root placeholder and P8 package assumptions |
| P8.3 | [static audit](https://github.com/VladChok/maya-toolkit/blob/9c64efe6cc28da33f694effbcdebd72838070852/toolvault/recovery/p8/scripts/maya_toolvault_p83_static_audit.py) | Python AST and import discovery, hash checks | ADAPT | 302-file historical fixture expectation |
| P8.4 | [plan](https://github.com/VladChok/maya-toolkit/blob/9c64efe6cc28da33f694effbcdebd72838070852/toolvault/recovery/p8/scripts/maya_toolvault_p84_plan.py) | fail-closed install plan, confinement, symlink guards | ADAPT | historical package paths/counts |
| P8.5 | [staging](https://github.com/VladChok/maya-toolkit/blob/9c64efe6cc28da33f694effbcdebd72838070852/toolvault/recovery/p8/scripts/maya_toolvault_p85_staging.py) | CREATE_ONLY blueprint, rollback policy DELETE_ONLY_IF_SHA256_MATCHES | REFERENCE | draft/report, not an install transaction |
| P8.6 | [dry run](https://github.com/VladChok/maya-toolkit/blob/9c64efe6cc28da33f694effbcdebd72838070852/toolvault/recovery/p8/scripts/maya_toolvault_p86_dry_run.py) | schema and SHA preflight, no apply mode | ADAPT | requires P8.5 contract / environment |
| P8.7 | [transaction sandbox](https://github.com/VladChok/maya-toolkit/blob/9c64efe6cc28da33f694effbcdebd72838070852/toolvault/recovery/p8/scripts/maya_toolvault_p87_transaction_test.py) | write-ahead intent, exclusive creation, verify, journal, hash-bound rollback | REFERENCE | sandbox only; results not present |
| P8.8 | [fault tests](https://github.com/VladChok/maya-toolkit/blob/9c64efe6cc28da33f694effbcdebd72838070852/toolvault/recovery/p8/scripts/maya_toolvault_p88_fault_tests.py) | interruption, destination exists, modified-file preserve, links | REFERENCE | sandbox only; no logs included |
| P8.9 | [transactional installer](https://github.com/VladChok/maya-toolkit/blob/9c64efe6cc28da33f694effbcdebd72838070852/toolvault/recovery/p8/scripts/maya_toolvault_p89_installer.py) | actual install/rollback subcommands, confirmation, journal, SHA, exclusive writes | REFERENCE | **EXECUTABLE SIDE EFFECTS**; archive-only label is not a technical lock |
| P8.10 | [validate](https://github.com/VladChok/maya-toolkit/blob/9c64efe6cc28da33f694effbcdebd72838070852/toolvault/recovery/p8/scripts/maya_toolvault_p810_validate.py) | dynamically imports installer and exercises transaction routines in temp sandbox | REFERENCE | **imports executable module**, must not run without permission |
| P8.11 | [final gate](https://github.com/VladChok/maya-toolkit/blob/9c64efe6cc28da33f694effbcdebd72838070852/toolvault/recovery/p8/scripts/maya_toolvault_p811_final_gate.py) | exact installer SHA256 pin, invokes installer `preflight` via subprocess | REFERENCE | test pin may differ after redaction; not a new runtime proof |

**No DIRECT code admission.** ADAPT means conceptual candidate requiring contract, rights and security reviews. The registered source set is metadata and evidence only.

## Important technical observations

1. P8.9 has explicit `install` and `rollback` commands. Never treat `ARCHIVE_ONLY` as execution prevention.
2. P8.10 uses `importlib.util.spec_from_file_location` and `exec_module` to load installer; this review deliberately did not execute it.
3. P8.11 executes P8.9 `preflight` through subprocess and requires a fixed `TESTED_SHA256`. Historical hash checks cannot validate a redacted copy without recalculated proof.
4. Hardcoded old fixture expectations include 291 PlugIt, 10 ziRail, 1 Quick Copy Paste = 302 items. That is historical fixture coupling, not an extensible ToolVault inventory contract.
5. Source-root `<LOCAL_PATH>` substitutions require explicit normalization and validation in a separately authorized implementation, not manual search-and-replace.
6. Per-file Git blobs are identifiers of archived redacted content; evidence for original raw-file SHA256 is still missing.

## Admission & PR verdict

**ACCEPT WITH CONDITIONS — ARCHIVE REGISTRATION ONLY.** This permits cataloguing *references to* the source set and maintaining it as an unmerged research PR. It does **not** approve merging the PR into main, running files, shipping an installer, copying donor code, or promoting compatibility claims.

Conditions before any future merge or code admission:
- Produce provenance ledger and original-to-redacted SHA256 map under approved privacy boundaries;
- Verify rights, attribution, third-party fragments and licensing;
- Security-review P8.9/P8.10/P8.11 command execution, journal trust and source-root constraints;
- Pin exact tested copies and separately run authorized isolated fixture tests;
- Keep P8 user-observed acceptances distinct from restored source verification.

## Missing evidence & next bounded task

Still **NOT PROVEN**: original raw SHA256 ledger, pre-export audit artifacts, actual P8.7–P8.11 test logs, P8.12/P8.15/P8.19 transaction journals, P8.12–P8.20 runtime reports, runtime parity after redaction, full code provenance and redistribution permissions.

Recommend **P9.4 — Evidence Linkage Audit**: metadata-only review of original SHA256 ledger and sanitized runtime report index, mapping `original SHA256 → redacted SHA256 → Git blob → test assertion → environment`. No raw proprietary logs or absolute user paths uploaded; no execution. A subsequent explicit authorization is required for code integration.

## Ownership

- `maya-toolkit`: original source recovery PR and historical source reference registry.
- `maya-toolkit` installed-state authority: must remain separate from donor/recovery registry; no replacement authorized here.
- `structura`: Architect/Friday admission decisions and cross-project handoff.
- Third-party authors retain their original rights; unknown provenance stays UNKNOWN.

## STOP

P9.3 RESEARCH ONLY / SOURCE ADMISSION REVIEW / NO MERGE / TAKE=0.
