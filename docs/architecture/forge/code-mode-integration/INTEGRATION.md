# FORGE Code Mode P02 integration record

2026-11-13 · INTEGRATION APPROVED / PRODUCTION HOLD. This is a reviewable integration PR, not deployment or production acceptance.

## Source and base

Approved source candidate: `e444771d8fd52b9fd466a0de4765c69954f957a9`.
P02 ZIP SHA-256: `87813b05620275b8924d03b67c4b1dace7cb89859ec3921daacb5eec0addd6eb`.
Integration base: `ef08c952affb1ed90a236ccdf4fe995775ed54b1`, GitHub `main` at preparation time.

The local source commit and ZIP comment match. Re-exporting that commit reproduced every ZIP member's content. At preflight the source commit and `experiment/forge-code-mode-p02` branch were absent from GitHub, and no existing Code Mode PR was found. The frozen local source branch was preserved; the integration is prepared independently on current main.

Main is an ancestor of the supplied candidate. It has the recovery catalog and newer catalog documentation, but no FORGE/P01 runtime. Merging the entire source history would introduce203 files/+20606 lines from other unmerged work. This PR therefore imports only the reviewed P02 delta and the Code Mode P01 support closure from that same approved ZIP. It does not merge those older FORGE branches.

## Imported scope

44 files match the approved ZIP, allowing declared Git text line-ending normalization. These comprise21 non-registry P02 files plus23 support files: P01 Code Mode package, its two tests and five explanatory documents, shared `asset_paths`, the package initializer, existing P01 QA launcher/P04 containment helper, and source `.gitignore`. The P04 containment file retains its exact original bytes.

The registry is merged semantically: all original entries and metadata from main are preserved, then only MAYA-029 is appended. Its skill link is adapted to a new scoped Code Mode skill because main lacks the full MAYA-026 repair/inspection runtime. README receives an additive entry point. The scoped skill, integrity verifier, Windows CI, evidence records, this record and the separate P03 plan are integration additions; they do not change P02 runtime behavior.

No original recovery source, existing FORGE implementation, installed Bridge, Maya startup setting, pairing token or scene was changed. There are no Git merge conflicts; semantic registry routing was handled explicitly rather than replacing the candidate's full registry. The complete file/category/hash list is in [IMPORT.json](evidence/IMPORT.json).

## Validation

* Supplied source baseline:214/214 regression tests pass again on2026-11-13. This includes170 tests of other FORGE modules intentionally excluded from this PR.
* Current integration checkout:44/44 tests pass:18 P01 Code Mode tests and26 P02 tests. This is the complete test suite imported into main; main had no test suite before this integration.
* `python -B tools/qa/verify_code_mode_import.py` checks the approved payload, preserved base files, unchanged original registry entries/metadata and valid routing paths.
* New-code syntax checks and `git diff --check` are required. Historical recovered Python sources are preserved even where the existing catalog records syntax defects; they are not executed as new tests.
* Windows CI repeats integrity and the full integration regression without installing Maya or any Python dependencies. Its raw log is retained as an Actions artifact. CI status is reported separately at the final PR SHA.

Local raw logs and [VALIDATION.json](evidence/VALIDATION.json) distinguish historical source tests, current integration tests and old native evidence. The P02 native/benchmark evidence remains tied to its original candidate; it is not relabeled as fresh Maya execution of this PR. No native Maya/Bridge tests are launched for this source-only integration.

## Remaining limits

P02 is finite read/filter/select/aggregate/compare, not arbitrary Python/JavaScript. Installed P04 lacks the granular geometry read RPC required for benchmark A. Actual Codex hidden context/API framing remains NOT_MEASURED; the recorded result is exact o200k_base text-token/replay measurement. The strong one-read baseline was faster than P02 while returning more text. These limits are preserved from the approved report.

## Rollback

Before merge, close the PR or discard the integration branch; main and installed Maya remain untouched. If a later owner-authorized merge is reverted, revert the integration commit as a unit, including its appended registry entry, scoped skill and CI. Preserve the frozen P02 source ZIP, source commit/bundle, import manifest, test logs and PR diff. Do not remove asset originals or mutate pinned releases as cleanup.

P03 is [a separate plan](../code-mode-p03/PLAN.md), not implementation or authorization to deploy.
