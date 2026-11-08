# ToolVault P1.2 · owner UI review

Candidate status: **P1.2_READY_FOR_OWNER_UI_REVIEW**, subject to the attached independent review and test report. This is a browser catalog prototype; owner visual acceptance and Maya integration are separate.

The industrial HUD uses eight colored category tiles, illustrated cards, gold hover/selection, search and combined filters, session favorites, grid/compact modes and a large Inspector with provenance, version evidence, historical reports and requirements. Original nine-slice frame artwork, category atlas, procedural texture, design tokens and semantic theme contract are separate reusable files. Desktop keeps the reference composition; narrow screens use one card column and a dedicated Inspector view.

## Review links

- [Launch/use/rollback](../../../toolvault/preview_p12/README.md)
- [Implementation and PySide6 contract](IMPLEMENTATION.md)
- [Reference lock](REFERENCE-LOCK.md)
- [Pinned donor and license audit](P1.2-UI-DONOR-REUSE-MATRIX.md)
- [Browser QA report](BROWSER-QA.md)
- [Independent review](INDEPENDENT-REVIEW.md)
- [Desktop screenshot](screenshots/preview-1500x900.png)
- [Tablet screenshot](screenshots/preview-900x900.png)
- [Narrow screenshot](screenshots/preview-390x844.png)

## Exact inputs and authority

Inventory: PR #28, commit `aeac13c46a00188eb645f8f8ae7ff9aba079fc4c`; 83 counted families, 16 ancillary records, 418 sources. Runtime behavior was not retested or upgraded. Current runtime test `NOT_RUN`, loaded state `NOT_QUERIED`, approval `NOT_GRANTED` and execution `DENY` remain unchanged for every record. Only public sanitized metadata is packaged, never the owner-private path mapping or script bytes.

| Frozen Git snapshot | SHA-256 |
| --- | --- |
| catalog.v1.json | d8d179d58bfb9747ffd6a204333887ebbf50741b531220747f3a820460870ea5 |
| sources.v1.json | 8828f612176bbd0e9647ff6acaa719d8ea28a086594d5813154f36c0eb51e16e |
| top10.v1.json | 53456f3b0667df0d036328b81f15d7ad58053cd3df2511dce52578774c3cf43b |

Issue #29 comments `6722694085` and `6722787904` supply the visual and donor requirements. Exact donor revisions and rights decisions are in the matrix. P1.2 is stacked on PR #28 to keep its diff separate from inventory and from PR #26. No merge, production installation, user-script execution or Maya/profile modification was performed.

## Remaining boundaries

Owner judgement of artwork fidelity is pending; category illustrations are symbolic and are labeled accordingly. The historical full DONOR_CORPUS_V1 was not located in the searched roots; only the audited pinned fallback is claimed. UI-Skin-Generator's blocked exporter and the partial UI Library are not passed off as usable implementations. Future PySide6 rendering, Shelf/Hotkeys/Pie integration, script execution, source scanning and all Maya/G4 validation are **NOT_RUN / OUT_OF_SCOPE** here. This draft grants no runtime permission and does not resolve PR #26 CI/G4.

The preview is dependency-free at runtime except ordinary CPython and a browser. Optional browser QA uses an already installed Playwright/Chromium environment. Tests and screenshots are actual browser evidence, not Maya evidence or tool-generated output. Review the QA report for the subprocess/terminal limitations.
