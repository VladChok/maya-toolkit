# Independent P1.1 inventory review

Decision: **READ_ONLY_INVENTORY_READY**. Review date: 2026-11-08. This is an inventory/data review, not Maya QA, execution approval or V1 release acceptance.

The reviewer did not author or fix the catalog, source ledger, shortlist, public documentation or repository validator. Author corrections were independently reread. Exact Windows working-tree bytes are pinned in `review.json`; review occurred against the staged candidate based on main `ef08c952affb1ed90a236ccdf4fe995775ed54b1` before commit. These raw working hashes are not mislabeled as Git blob bytes; canonical identity and line-ending normalization were independently checked after commit as described below.

## Verified result

- 99 distinct records, **83 logical candidate families**, 16 excluded components/configuration/infrastructure/unresolved groups; all MAYA-001–028 represented.
- Recomputed family split: OWN27 / THIRD_PARTY27 / STOCK9 / UNKNOWN20. Installation evidence: FILES_PRESENT49 / REPORTED_INSTALLED10 / UNKNOWN24. No Maya files-present family is silently promoted to complete installation or loaded status.
- 418 source records; all checked source/relationship references resolve. All 334 opaque private-evidence references resolve to separate owner-only metadata. Public artifacts passed decoded-string checks for host/guest paths, UNC locators, email addresses and source-like Shelf labels.
- Top10 contains ten first-party-attributed Maya-native source-review candidates. Missing-source MAYA-003 and uncertain MAYA-004 are not in the first wave. All retain rights, entrypoint, dependency and separate runtime/owner-approval blockers.
- Six independent SHA-256 spot checks matched: three current ordinary source files, one canonical recovered Git blob, and MAYA-024/025 primary Git blobs. This is source identity evidence, not a tool test.
- Empty package-init copies are support metadata; three non-empty copy groups are not additional tools. Byte identity, normalized text equivalence and historical variants remain separate. No source was deleted or a universal canonical winner invented.
- Own ID Map Picker is distinct from third-party IDTools. The uncertain hard-edge group is not merged. Phoenix `INST-0291` is STAT_ONLY with no content hash or copied binary. Version conflicts, Mesh/MAL source lanes and historical failure/hold/pause limits remain visible.
- All current tests remain NOT_RUN, all ToolVault execution approvals remain NOT_GRANTED/DENY. The repository semantic/privacy validator independently reran PASS with zero problems. No Maya/plugin/installer execution or profile/source change occurred in this review.

## Findings closed

1. Historical report existence no longer appears as a positive current test status; NOT_RUN and knowledge-only claims stay attributed.
2. Source-like Shelf label fallbacks were neutralized; full command bodies remain private while hashes and import hints remain public metadata.
3. Human integration links now distinguish actual source code, current scoped evidence and opaque private sources, instead of using an old UI report or a license as proof of a newer claim.

No blocking finding remains in the reviewed artifacts. Candidate-family and OWN counts remain classifications with evidence limits, not claims of83 working tools or cleared licenses. Full runtime/dependency/safety testing was not performed. FRIDAY reviews classification and prioritization before any promotion; PR26 CI/G4 and V1 acceptance are unaffected.

## Working bytes and canonical Git identity

The 14 existing `reviewed_file_sha256` pins describe exact raw Windows working-tree artifact bytes, including newline bytes. They were rechecked unchanged after commit `dcdab442178d1acacdd1d613e89cd5224d924337`. Separate `reviewed_git_blob_sha256` values describe SHA-256 of exact bytes returned by `git show` for that commit and relative path; they are not Git SHA-1 object IDs.

Independent comparison: **14/14 normalized matches**, consisting of **13 CRLF-to-LF-only text differences and 1 raw-byte-identical validator file**. There are **zero non-EOL differences**. The only allowed transformation was replacing CRLF with LF; no trailing-line trimming, whitespace, encoding or other normalization was used. Data/source files were not rewritten for this clarification.

Git archives may contain canonical LF bytes while the owner-only review package may retain reviewed Windows bytes. Each receipt carries its hash scope and the per-file comparison; use the corresponding manifest rather than equating the two raw-byte identities.
