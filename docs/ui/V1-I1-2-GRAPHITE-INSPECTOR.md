# V1-I1.2 — Graphite Inspector Implementation Report

**Status:** IMPLEMENTED / BROWSER TESTED (Chromium 141, synthetic Registry v1) / READY FOR FRIDAY REVIEW / NOT MERGED / NOT PRODUCTION READY
**Branch:** `codex/toolvault-v1-i1-2-inspector` from V1-I1.3.1 `d6ed192dc3a66b9cef134716edee2fa7a1b79afb`
**Direction:** Graphite D2 (`V1-D2-COMPONENT-SPEC.md`: InspectorHeader, PackageVersionList, ClaimRecord, ProvenanceRecord, EvidenceList/Record, StatePanel)
**Evidence:** [`handoffs/v1-i1-2-inspector-evidence/`](../../handoffs/v1-i1-2-inspector-evidence/README.md)

## What changed in the Inspector

The Inspector body is one vertical flow (no tabs), over the unchanged P12 detail and evidence models.

| # | Block | Content (P12 field → display) |
| --- | --- | --- |
| 0 | Identity | `displayName` (title), `familyId` (monospace), `summary` or "No summary recorded.", `categoryIds` as chips, counts: registered versions / claims / family evidence total. Scope line: Registry revision, read-only, and "This record does not confirm that the tool is installed, compatible or verified on this machine." |
| 1 | Inventory | `inventoryStatus` verbatim, labelled "Registry field as published". |
| 2 | Verification | `verificationStatus` verbatim. Note: evidence grades do not set it, and the page does not re-check it. |
| 3 | Registered package versions (n) | One record per `packages[]`: version label, source kind, package license (named as package, not family license), package version id, provenance. Note: registered, not installed copies. |
| 4 | Claims (n) | One record per `claims[]`: `field: value`, scope + subject, class code, linked evidence id or "none linked", a fixed one-line reading of the class, provenance. Note: a claim is not a confirmed tool property. |
| 5 | Provenance | `familyProvenance`: origin kind, trust level, observed at, provenance id, plus the Registry revision. Note: origin and date are not runtime proof. |
| 6 | Family-scoped evidence | Grade label + code, claim text, limitations as separate lines (or "none recorded"), recorded date, evidence id, provenance ref (`originRef`). P12 cursor continuation and the R2.2 "New evidence" boundary are unchanged. New end message: "All family evidence records are shown." |
| 7 | Not provided by the Registry | The 5 unavailable fields, unchanged ("Unavailable in Registry mode"). |

Rules for what is shown:

- **No unconfirmed properties.** No Installed / Compatible / Verified wording is derived. A verified state appears only where the Registry field itself is `VERIFIED`, next to the no-re-check note.
- **UNKNOWN and empty values stay exact.** Empty lists keep their M1 wording.
- **No new fields or APIs.** `originRef` and `provenanceId` were already in the P12 models.

### Long lists

Registered versions and claims show their first 5 records, followed by **Show all N versions (5 shown)** or **Show all N claims (5 shown)**.

- The control is local (no request) and is a native button with `aria-expanded` and `aria-controls`.
- Expanding focuses the first newly shown record and reveals it in its scroll owner, following the D2 / Load-more pattern.
- Collapsing keeps focus on the toggle and keeps it in view.
- Expansion survives re-renders of the same record (for example evidence continuation). It resets for another family or revision.

### Kept from earlier slices

- Sticky identity in the Inspector heading.
- Independent pane scrolling (I1.3) and the scroll-padding / `focusin` safety net (I1.3.1).
- New evidence boundary and focus.
- M1 Back with origin restore.
- Recovery focus.
- The Inspector now follows the Comfortable / Dense control (record padding and gaps).

### 413

The detail error keeps its M1 text ("…exceeds the server display bound… It is not expanded"). A new line adds: registered versions, claims and evidence are unavailable, not empty, and nothing is listed in their place. Retry stays available.

## Diff

| File | Change |
| --- | --- |
| `toolvault/ui/registry-app.js` | New Inspector renderer (`renderModel` with section, record and bounded-list helpers); 413 explanation line; the Inspector follows density. Anchors: Inspector reading anchors are now the blocks inside sections and individual records (keyed by Registry id), not whole top-level children. An anchor that starts above the visible top is restored by the fraction already read, so reflow during resize keeps the reading point. Catalog anchors are unchanged. |
| `toolvault/ui/registry.css` | Graphite Inspector block: identity, section headings with accent bar, raised records, monospace ids, chips, limitation lines, Dense variables, record focus ring. |
| `tests/test_toolvault_registry_inspector_v12.py` | New: I01–I14. Dataset `inspector_records()`: family-001 with 30 versions / 30 claims (at the P12 limits) / 24 evidence records, VERIFIED with a runtime claim; boundary families with 6 versions and 5 claims; UNKNOWN/empty family; `huge` (31 versions → 413). |
| `handoffs/v1-i1-2-inspector-evidence/` | Capture script, `inspector-matrix.json`, 108 PNG, 8 WebM, README. |

Unchanged:

- `registry.html`;
- P12, Registry API, backend, schema, `tokens.css`, the static allow-list;
- icons (the 25 SVGs are not integrated), taxonomy;
- install / run / scan / upload / live intake / Maya;
- `main`.

## Defects found during the slice (fixed before capture)

1. **Nested list items broke `#evidence-list li` (B08: 42 ≠ 21).** Limitations were first rendered as a nested `<ul>`. They are now separate lines, so evidence records are the only list items.
2. **Reading anchor lost on resize (v131 r02).** With long identity text at 901 px, the first anchor block reflowed narrower after 901→900, and its top-offset restore hid it under the sticky heading. Fixed with fraction anchors (see Diff); I14 covers it over 1500→901→900→899→390→1180.
3. **Section headings read as two lines.** "Claims" and "(30)" were split by flex layout. They now render as one inline run, so "Claims (30)" and the existing "Registered package versions (n)" assertions match.

Harness errors corrected before the final capture:

- the I-C focus-name check;
- the expected Shift+Tab route from outside the document in I-G.

## Acceptance

| Requirement | Result | Evidence |
| --- | --- | --- |
| 1500/1180/901/900/899/390, Grid+Comfortable and Compact+Dense, long records fully expanded | PASS 12/12: 7 sections in order, no clipping or horizontal scroll, density applied, selected card placed (split) | `I-A-*`, I06 |
| Section order Inventory → Verification → Versions → Claims → Provenance → Family Evidence | PASS | I01, `I-A-*` |
| Registry records vs confirmed properties; no unconfirmed Installed/Compatible/Verified | PASS | I02, `I-D-*` |
| UNKNOWN and empty exact | PASS | I03, `I-D-*-unknown-empty` |
| Long claims / versions / evidence viewing | PASS: Show all by pointer, Enter and Space at 6 widths; focus placement checked | I04, I05, `I-B-*`, `I-show-all-*.webm` |
| Sticky identity, independent scroll, New evidence | PASS | I08, I11, `I-C-*` |
| 409 / 503 / 413 | PASS | I09, I10, `I-E-*` |
| Back and M1 context | PASS | I13, `I-H-*`, `E-back-*` |
| I1.3.1 regression: D1H, D2, resize, Tab/Shift+Tab, Back, recovery, evidence continuation | PASS: all I1.3.1 scenarios re-run unchanged | `A-*`, `C-*`, `R-*`, `F-*`, `K-*`, `B-*`, `D-*`, `E-*`, `H-*`, `G-*`, `J-*` |
| Inspector reading position across resize | PASS | I14, `I-F-resize-reading`, `I-resize-reading.webm` |

## Tests

| Suite | PASS | FAIL | BLOCKED | NOT RUN / SKIP |
| --- | --- | --- | --- | --- |
| P12 JS | 46 | 0 | 0 | 0 |
| Browser: static + B + M1 + L + S + v131 + I1.2 (90) | 90 | 0 | 0 | 0 |
| I1.2 new (I01–I14) | 14 | 0 | 0 | 0 |
| Soak of the 90 browser tests, 3× | 270 / 270 | 0 | 0 | 0 |
| Full Python suite (248 run) | 216 | 0 | 0 | 32 SKIP (Windows-only, as on baseline) |
| Evidence capture (`inspector-matrix.json`) | 70 | 0 | 2 | 3 |

Negative control: the 14 new tests run against the baseline `d6ed192` JS/CSS fail (34 failures including subtests).

## Remaining limitations

- BLOCKED: real swipe/momentum; screen reader.
- NOT RUN: real browser zoom, Firefox/Safari/Edge, live Registry.
- Claim class readings ("Reported, not reproduced", and so on) are fixed UI text per enum value. They do not add a classifier and do not change the Registry value shown next to them.
- The preview bound of 5 is a UI constant. All records are already in the bounded detail payload (≤30 per list); there is no package or claim pagination.
- Category chips show raw category ids (taxonomy not approved); icons are not integrated.
- A1 P2 items outside the Inspector (A1-02, A1-03, A1-04, A1-07) are not addressed.
- Visual acceptance belongs to the UI Architect. Production readiness is not claimed.
