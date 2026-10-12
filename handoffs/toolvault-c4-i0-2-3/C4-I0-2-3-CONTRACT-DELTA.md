# C4-I0-2-3 — Contract Delta

Implementation: [`f006e636958beb8e72950328ecdc611a2b7d3602`](https://github.com/VladChok/maya-toolkit/commit/f006e636958beb8e72950328ecdc611a2b7d3602). Sole parent: `ba7646bd23c26cb49ee1161d6c2d35de12657f82`. Independent FAIL review: `cbe7f9d6b931727528202ba5a49ab568f7bfdce5`.

Exactly two bounded findings are corrected. Changed files:

- `tools/ci/toolvault_c4_acceptance.py`: strict decoded-string/key surrogate check; independently accumulate present-field, STOP and completeness diagnostics; non-PASS present conditional evidence checks; atomic serialized verdict output and encoding-safe display; distinct output I/O failure.
- `tests/test_toolvault_c4_acceptance_policy.py`: expand two existing CLI methods by importing the new helper (four lines). No method/identity added or renamed.
- `tests/toolvault_c4_output_precedence.py`: deterministic real ZIP/envelope/CLI Unicode and compound controls plus output-I/O/serialization/replacement checks. Filename is not a discovered test module.

| Invariant | Verified result |
|---|---|
| Mandatory slots | 832 unique; 416 Linux + 416 Windows |
| Required Python identities | Exactly 341 unique discovered and required IDs |
| Policy / Chromium identities | 36 / 77 unchanged |
| Windows-only partition | Exact 32 = 19 handle walker + 13 GenerationStore |
| Approved threshold pairs | 15 unchanged |
| Manifest v3 canonical SHA-256 | `ac8091aba30d2594967a33903a2a9b56e742020d4331a57223a0c6cce18ca373` |
| Thresholds v2 canonical SHA-256 | `c9a78e451150d608c3a30cc93566012a1352554cad5aeb41e32a784aa4205362` |
| Required inventory v5 ID SHA-256 | `8c645145a02d1b8fa914b396d87aba384aa1bd486e7a92455be5decdf00af336` |
| Linux skip policy | Only the exact declared 32 Windows-only IDs |
| Runtime trust | No ACCEPT; synthetic CONTROL_PASS / 3, unauthenticated claimed-real NOT_COMPLETE / 1 |

Historical contract Git blobs match the sole parent byte-for-byte:

| Contract path | Unchanged Git blob |
|---|---|
| tools\ci\toolvault_c4_manifest.v1.json | `7c75b6faf21fd3017cf9b8226f7e212bc4d6d967` |
| tools\ci\toolvault_c4_manifest.v2.json | `e2f36273aab3e9f2ea636187c2c60e2173bf100c` |
| tools\ci\toolvault_c4_manifest.v3.json | `ecd2317de70617cddc3d682efaa38d2e5969fc9b` |
| tools\ci\toolvault_c4_thresholds.v1.json | `ef8f59c8492813a9a0c7d4a34b2768feb54c2d9c` |
| tools\ci\toolvault_c4_thresholds.v2.json | `a8042546bd18cf011d02935afa843985582eeccb` |
| tools\ci\toolvault_required_tests.v1.json | `4d237391e297d88475a3e09d021052d1df94a608` |
| tools\ci\toolvault_required_tests.v2.json | `7844e8b78aee43735b24e8cd9692922fce35f0f1` |
| tools\ci\toolvault_required_tests.v3.json | `1733860685e43aafb369c2130ce357e32f2115e0` |
| tools\ci\toolvault_required_tests.v4.json | `d43764b8de4618d8e288c69002329ef42cec12ab` |
| tools\ci\toolvault_required_tests.v5.json | `6b532bf3cc63a1b7afade6c18ae4b40e5c0a3d62` |

No product/UI, Graphite A0, Registry backend/API, B10 tests, CI workflow/thresholds, gate policy, main, PR #2, installation or collector changes. No retries or quarantine. Previous implementation and review branches are preserved. Complete synthetic positive evidence, previous malformed/domain controls and claimed-real trust guard remain covered. The 22 original review-owned controls were also separately replayed at the final SHA on Python 3.12.14; all FAIL / 1 with field diagnostics, fresh JSON and no stderr. STOP numbers and units are unchanged; the correction changes when sufficient present evidence is evaluated, rather than weakening thresholds.

The report branch `codex/toolvault-c4-i0-2-3-review` starts from the implementation commit and adds only the five requested Markdown reports. Raw logs/ZIPs are local-only, outside Git tracking.
