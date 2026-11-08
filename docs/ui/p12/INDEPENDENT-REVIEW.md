# Independent P1.2 review

**Decision: P1.2_READY_FOR_OWNER_UI_REVIEW. No open blocking findings.**

This is an independent review of the browser preview only. The reviewer did not author the UI or snapshot. This decision does not accept Maya runtime execution, installation, tool compatibility, production deployment, or final owner art direction.

Reviewed commit: `428187a5ad7975cf9796e44b3e76a4adf567e7c1`. The table below identifies exact Windows working-tree bytes separately from canonical Git blob bytes. Every reviewed file matches that commit after CRLF/LF normalization; there are zero other differences. This report is added after the reviewed commit.

## Results

| Independent check | Result |
| --- | --- |
| Browser behavior, truth labels, filters, Inspector, keyboard, focus, favorites, fail-closed snapshot | PASS: 33/33 |
| HTTP allowlist, traversal, Host/Origin rejection, mutation denial and headers | PASS: 9/9 |
| Asset manifest hashes | PASS: 3/3 |
| Actual catalog title/ID bounds: 83 families and 16 ancillary entries, grid/compact, widths 1500/1180/900/393 | PASS: 16 conditions, 792 card instances, zero overlaps |
| Browser page errors and external requests during tested interactions | PASS: zero |
| Maya, user tools, plugin execution and installation | NOT_RUN |
| Shared server shutdown | NOT_RUN by reviewer; shared server left untouched |

Evidence is recorded separately in `outputs/p12/reviewer/browser-review.json`, `http-assets-review.json`, `title-overlap-final.json`, and `review-receipt.json`. Final desktop screenshots at 1500/1180/900 and the 393px phone viewport were inspected. The phone uses one readable card column; the desktop retains three columns and a large right Inspector. Full-page phone captures are long catalog records, not a substitute for the viewport inspection.

## Findings resolved by the author

- **P2, source provenance:** public URLs and commit identities used different snapshot fields. The author fixed `safePublicURLs` and commit lookup in `app.js`; selecting MAYA-024 now exposes its actual public provenance and pinned commit. Missing public links retain neutral wording.
- **P2, wrapped titles:** real Mesh Scout and Maya Asset Library titles collided with absolute identity labels. The author changed final `styles.css` card labels to normal document flow. The complete catalog bounds check above confirms the correction, including compact and phone layouts.
- Last-favorite removal now returns focus to the Favorites filter instead of the document body. Independently verified after the author's fix.

## Truth, privacy, security and licensing

The preview uses the pinned sanitized P1.1 snapshot at `aeac13c46a00188eb645f8f8ae7ff9aba079fc4c`: 83 families, 16 separate ancillary records and 418 sources. Hash validation precedes parsing. Altering the snapshot fails closed with empty cards and disabled controls. Found, installation evidence, historical test reports and execution approval remain distinct; no runtime approval is inferred. Run stays disabled, current tests remain NOT_RUN and loaded state NOT_QUERIED. Favorites are session memory only and grant no execution rights.

Source review found text-only DOM rendering, HTTPS provenance links with opener/referrer isolation, no user-source execution, no filesystem scan/upload, no persistence, and no Maya or HTTP execution bridge. The loopback server exposes an exact static allowlist and rejects tested traversal, foreign Host/Origin and mutation requests. This is a scoped review, not a penetration-test certification.

The donor matrix states reuse boundaries and unavailable historical material honestly. The narrow 98.css adaptation has its MIT notice. Generated frame/category art is documented in the manifest; no vendor logos, bundled fonts or user reference image are distributed. Card artwork is visibly labeled symbolic, not actual tool output. No fabricated versions, speeds or runtime readiness were observed.

## Visual and accessibility limits

The result follows the supplied composition: eight colored category tiles, petrol panels, brass/gold framing, three desktop columns and the right Inspector. Ornament and repeated category symbols are an interpretation for owner review. Final visual approval remains with FRIDAY. Keyboard navigation, focus recovery, Inspector tabs, narrow-screen return, reduced motion and tested overflow passed. A full screen-reader audit and formal WCAG certification were not performed.

## Reviewed file identities

SHA-256 values below cover the files read by the reviewer; they do not claim that the report itself is pre-existing in the reviewed commit.

| File | Exact working bytes SHA-256 | Git canonical bytes SHA-256 |
| --- | --- | --- |
| `toolvault/preview_p12/.gitattributes` | `07c849adb57835175e6d8766f5e03d895de25e763a2120260cbfa9b46f0cb473` | `07c849adb57835175e6d8766f5e03d895de25e763a2120260cbfa9b46f0cb473` |
| `toolvault/preview_p12/app.js` | `c98bcaa2a316530628db3072a06b902550fc6ff12834d25870f9c4b10691146b` | `c98bcaa2a316530628db3072a06b902550fc6ff12834d25870f9c4b10691146b` |
| `toolvault/preview_p12/assets/category-illustrations.png` | `3b0f8803ecb3503a42864d22c0d76c0dfaae9395bef6d48bd7048d3209076af4` | `3b0f8803ecb3503a42864d22c0d76c0dfaae9395bef6d48bd7048d3209076af4` |
| `toolvault/preview_p12/assets/engraved-frame.png` | `1d94217feef7c4a286d170bfff2b619a8c6f09823bc5ed676c47f2a452e6842c` | `1d94217feef7c4a286d170bfff2b619a8c6f09823bc5ed676c47f2a452e6842c` |
| `toolvault/preview_p12/assets/manifest.json` | `aca581d83edbcb2913773899c9d0702f97fec0d4ca7f2f7ba5b78dc87bdc77e9` | `7bd8385943a54e4d2a01043ad926ba2e89c173ffc1941057d4bd4ef85ae0a354` |
| `toolvault/preview_p12/assets/painted-metal.svg` | `8722d820a504b326de2605a8d1055e36b48e94087c38927255142041e7c329a8` | `8722d820a504b326de2605a8d1055e36b48e94087c38927255142041e7c329a8` |
| `toolvault/preview_p12/data/catalog.v1.json` | `d8d179d58bfb9747ffd6a204333887ebbf50741b531220747f3a820460870ea5` | `d8d179d58bfb9747ffd6a204333887ebbf50741b531220747f3a820460870ea5` |
| `toolvault/preview_p12/data/sources.v1.json` | `8828f612176bbd0e9647ff6acaa719d8ea28a086594d5813154f36c0eb51e16e` | `8828f612176bbd0e9647ff6acaa719d8ea28a086594d5813154f36c0eb51e16e` |
| `toolvault/preview_p12/data/top10.v1.json` | `53456f3b0667df0d036328b81f15d7ad58053cd3df2511dce52578774c3cf43b` | `53456f3b0667df0d036328b81f15d7ad58053cd3df2511dce52578774c3cf43b` |
| `toolvault/preview_p12/index.html` | `4aa54326cf578675f32fe98b7555b908f994e9d4b8c8b6606ebca88c5237e0b5` | `4aa54326cf578675f32fe98b7555b908f994e9d4b8c8b6606ebca88c5237e0b5` |
| `toolvault/preview_p12/model.js` | `91396c53ab31fd6fe5b0d0ca2caa423fcf15da2143fbf5141368d26e34765e16` | `91396c53ab31fd6fe5b0d0ca2caa423fcf15da2143fbf5141368d26e34765e16` |
| `toolvault/preview_p12/README.md` | `738c8ff4118d818104f70d20dabc7bd5de319662f8d7addfc66c765818f50246` | `738c8ff4118d818104f70d20dabc7bd5de319662f8d7addfc66c765818f50246` |
| `toolvault/preview_p12/RUN_PREVIEW.ps1` | `055bebc17785981f56316902be5faf8b0aa93e4b7bacb847981eddb55968f1c9` | `055bebc17785981f56316902be5faf8b0aa93e4b7bacb847981eddb55968f1c9` |
| `toolvault/preview_p12/serve.py` | `a01624edd714f9e07378b009763ab3fd438e8f3a577d1590ab67a53122833a0b` | `a01624edd714f9e07378b009763ab3fd438e8f3a577d1590ab67a53122833a0b` |
| `toolvault/preview_p12/styles.css` | `81fe780202f05f012f0022fee4239ce55dfa90e88aa6221cfeedc7828e5ed586` | `81fe780202f05f012f0022fee4239ce55dfa90e88aa6221cfeedc7828e5ed586` |
| `toolvault/preview_p12/theme-contract.json` | `ac2a10c271ac74ecea223d389c7b9669b2a2197514c2332a0365e99d112ccc71` | `30f2f0a85749807843a04676bba55aac1530b362f780d174d7a9a7d5b37e69c5` |
| `toolvault/preview_p12/THIRD_PARTY_NOTICES.md` | `1c84ef9e608d11df092456cd1fc7f58742fa531a16821b22fba0ca68ab63dd6e` | `584162e6d21f3d09f49cee656129e116b2809da47cc7493196690cdc72860fd7` |
| `toolvault/preview_p12/tokens.css` | `501159b87acbc497c57a1c37bf9857fde4bcfbade4d541f6194f386cab22ea53` | `501159b87acbc497c57a1c37bf9857fde4bcfbade4d541f6194f386cab22ea53` |
| `docs/ui/p12/BROWSER-QA.md` | `266af23d90f2e542d59758e628677ed97ad3ee0fd659149b2a06fe7792140d8f` | `266af23d90f2e542d59758e628677ed97ad3ee0fd659149b2a06fe7792140d8f` |
| `docs/ui/p12/IMPLEMENTATION.md` | `f246af4f36d53cd9812f03ed221dbbbe149d371574ca7bf07f9f19630697742e` | `f246af4f36d53cd9812f03ed221dbbbe149d371574ca7bf07f9f19630697742e` |
| `docs/ui/p12/P1.2-UI-DONOR-REUSE-MATRIX.md` | `cc497cc56cb62bccf6676f354cd2f2a4df3e9efc4a1e53722da4288c0f737092` | `744957f750bd35a6b8e02a57f0eab1c1e023b2d6b941887b147c283387141372` |
| `docs/ui/p12/README.md` | `f69ef7a7f283f26affe73cd04ed90b447c64d04d17a5423a95bb3735ccb4b037` | `f69ef7a7f283f26affe73cd04ed90b447c64d04d17a5423a95bb3735ccb4b037` |
| `docs/ui/p12/REFERENCE-LOCK.md` | `7a991a34767b877a5f8c5964845cbd09f5eb0f6c71a33f90228b769da1a1d99c` | `7a991a34767b877a5f8c5964845cbd09f5eb0f6c71a33f90228b769da1a1d99c` |
