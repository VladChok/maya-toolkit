# Catalog/status/privacy contract

The catalog is a data-only P1.1 snapshot. One stable family ID has multiple source/variant observations. Components/configuration/unresolved groups carry `count_as_unique_tool=false`. Every count is recomputed from records. `sources.v1.json` resolves IDs to pinned public URLs or opaque private evidence IDs; the owner-only metadata resolves the latter to exact local paths/hashes.

| Axis | Meaning | Does not establish |
| --- | --- | --- |
| FOUND | A registry record, reference or source was found; `discovery.source_available` separately states executable-source presence | Installed, executable or safe. |
| INSTALLED evidence | UNKNOWN, FILES_PRESENT, REPORTED_INSTALLED, or STATIC_INSTALL_CONFIRMED for the separate Coordinator manifest/launcher record | Loaded, complete current package/version or compatibility. FILES_PRESENT never sets the INSTALLED flag true. |
| TESTED | This inventory's `tests.status/current_runtime` are NOT_RUN and flag TESTED is null; historical scoped reports are retained separately | Fresh test execution or a positive test merely because a report exists. NOT_RUN testimony and knowledge review are not PASS. |
| APPROVED | `approval.toolvault_approved=false`, NOT_GRANTED and execution DENY throughout | Revocation of an unrelated existing external adoption or permission to reuse its test scope in Maya. |

`independent_flags` concern current evidence: FOUND=true, INSTALLED=true only for the excluded Coordinator static manifest/launcher record (otherwise null), TESTED=null, APPROVED=false for ToolVault execution. Unknown is not false/not-installed. Historical loaded/test/approval testimony stays in observations with source/date/version/scope; it cannot silently overwrite a current axis.

An `INTEGRATION_COMPONENT` can carry an `integrated_feature` with a stable host ID, its parent family, and release metadata. A host release can report `PRODUCTION_INSTALLED` while the inventory records `REPORTED_INSTALLED` and leaves the independent `INSTALLED` flag unknown.

Version strings retain evidence basis and conflicts. Exact SHA-256 may describe a single Git blob, local source file, report or archive; `hash_scope`/source kind must be kept. Git SHA-1 blob IDs, source commits and SHA-256 are different identifiers. No whole package digest is invented from one file.

Public artifacts exclude absolute host paths, user/guest private locations, email addresses, raw Shelf command bodies, raw third-party sources, binaries and license credentials. Public hashes/relative logical filenames/source IDs are metadata. Owner-only metadata is delivered separately and must not be staged in GitHub. The unverified Phoenix fix is STAT_ONLY/sha256=null and no content is copied.

The static validator checks IDs/source crossrefs, family/parent counts, MAYA001–028 coverage, top10 source/ownership/scope, DENY/no-approval/current-NOT_RUN, private-path leakage, Shelf counts and Phoenix/empty-support exclusions. It is a semantic checker, not a general JSON Schema engine and not a Maya/plugin test. Run with ordinary CPython from the repository root:

```powershell
python -B tools/inventory/validate_toolvault_p11.py --out docs/inventory/p11/VALIDATION.json
```

No inventoried package is imported by the validator. Changes outside new catalog/docs/validator paths are not part of this PR; source/profile modifications, installs, tool execution, PR #26 CI/G4 work and main merge are excluded.
