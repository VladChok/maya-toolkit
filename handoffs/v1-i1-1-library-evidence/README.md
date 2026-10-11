# V1-I1.1 Graphite Library — Browser Evidence

**Branch:** `codex/toolvault-v1-i1-1-library` (from M1 `b6487a1`) · report: [`docs/ui/V1-I1-1-LIBRARY-IMPLEMENTATION.md`](../../docs/ui/V1-I1-1-LIBRARY-IMPLEMENTATION.md)
**Captured:** 2026-10-10T20:40:38Z · Chromium 141.0.7390.37 headless, Playwright 1.56.0, device scale 1, dark (Graphite).
**Data:** Synthetic Registry v1 only: long (60), long2 (61, new revision), many (60 + 12 extra categories), empty, huge (31 packages -> 413), perf300/1000/3000, missing file (503).
**Result:** **38 PASS / 6 FAIL / 2 BLOCKED / 3 NOT RUN**.

The 6 FAILs are `D1H-*`: the Inspector heading is not visible beside a deep selected card, because Catalog and Inspector share the document scroll until independent pane scrolling (V1-I1.3) exists. The selected card itself is fully revealed in every `D1-*` check.

D1 and D2 observations record activeElement, selected family id, focus-visible / transfer cue, card and active rectangles, document scroll and viewport (`measured` in `evidence-matrix.json`).

## Reproduce

```
PYTHONDONTWRITEBYTECODE=1 python3 handoffs/v1-i1-1-library-evidence/capture_v1_i1_1.py
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_toolvault_registry_library_v1
```

The capture ran on the working tree that became this commit (`head_at_capture` is the baseline). SHA-256 of the product files tested:

| File | SHA-256 |
| --- | --- |
| `toolvault/ui/registry.html` | `134408e299cf105f644096e7d74b5366ac59c3c27d5f4d074b20bff3ed2e2d2f` |
| `toolvault/ui/registry.css` | `65fb94171c8f6f20e88dce0aa728a2f595cc319f3311bf95e94ad7b9725fa3f9` |
| `toolvault/ui/registry-app.js` | `2254964031334e97894e932e4db9602a6f3553b761210d79dbeb6a9f2f82db0e` |

## Observations

| ID | Check | Viewport | Input | Result | Evidence |
| --- | --- | --- | --- | --- | --- |
| S-1500x900 | Home, Categories, category catalog, Grid/Compact × Comfortable/Dense, Inspector | 1500x900 | mouse | **PASS** | [V-1500x900-01-home.png](screenshots/V-1500x900-01-home.png), [V-1500x900-02-categories.png](screenshots/V-1500x900-02-categories.png) |
| S-1180x820 | Home, Categories, category catalog, Grid/Compact × Comfortable/Dense, Inspector | 1180x820 | mouse | **PASS** | [V-1180x820-01-home.png](screenshots/V-1180x820-01-home.png), [V-1180x820-02-categories.png](screenshots/V-1180x820-02-categories.png) |
| S-901x900 | Home, Categories, category catalog, Grid/Compact × Comfortable/Dense, Inspector | 901x900 | mouse | **PASS** | [V-901x900-01-home.png](screenshots/V-901x900-01-home.png), [V-901x900-02-categories.png](screenshots/V-901x900-02-categories.png) |
| S-900x900 | Home, Categories, category catalog, Grid/Compact × Comfortable/Dense, Inspector | 900x900 | mouse | **PASS** | [V-900x900-01-home.png](screenshots/V-900x900-01-home.png), [V-900x900-02-categories.png](screenshots/V-900x900-02-categories.png) |
| S-899x900 | Home, Categories, category catalog, Grid/Compact × Comfortable/Dense, Inspector | 899x900 | mouse | **PASS** | [V-899x900-01-home.png](screenshots/V-899x900-01-home.png), [V-899x900-02-categories.png](screenshots/V-899x900-02-categories.png) |
| S-390x844 | Home, Categories, category catalog, Grid/Compact × Comfortable/Dense, Inspector | 390x844 | touch | **PASS** | [V-390x844-01-home.png](screenshots/V-390x844-01-home.png), [V-390x844-02-categories.png](screenshots/V-390x844-02-categories.png) |
| D1-1500x900-comfortable | Selected card fully visible after the Inspector opens and the grid reflows | 1500x900 | mouse | **PASS** | [D1-1500x900-comfortable-1-before.png](screenshots/D1-1500x900-comfortable-1-before.png), [D1-1500x900-comfortable-2-after-inspector-opens.png](screenshots/D1-1500x900-comfortable-2-after-inspector-opens.png) |
| D1H-1500x900-comfortable | Inspector heading visible together with the revealed card (E2 D1.1) | 1500x900 | mouse | **FAIL** | [D1-1500x900-comfortable-2-after-inspector-opens.png](screenshots/D1-1500x900-comfortable-2-after-inspector-opens.png) |
| D1-1500x900-dense | Selected card fully visible after the Inspector opens and the grid reflows | 1500x900 | mouse | **PASS** | [D1-1500x900-dense-1-before.png](screenshots/D1-1500x900-dense-1-before.png), [D1-1500x900-dense-2-after-inspector-opens.png](screenshots/D1-1500x900-dense-2-after-inspector-opens.png) |
| D1H-1500x900-dense | Inspector heading visible together with the revealed card (E2 D1.1) | 1500x900 | mouse | **FAIL** | [D1-1500x900-dense-2-after-inspector-opens.png](screenshots/D1-1500x900-dense-2-after-inspector-opens.png) |
| D1-1180x820-comfortable | Selected card fully visible after the Inspector opens and the grid reflows | 1180x820 | mouse | **PASS** | [D1-1180x820-comfortable-1-before.png](screenshots/D1-1180x820-comfortable-1-before.png), [D1-1180x820-comfortable-2-after-inspector-opens.png](screenshots/D1-1180x820-comfortable-2-after-inspector-opens.png) |
| D1H-1180x820-comfortable | Inspector heading visible together with the revealed card (E2 D1.1) | 1180x820 | mouse | **FAIL** | [D1-1180x820-comfortable-2-after-inspector-opens.png](screenshots/D1-1180x820-comfortable-2-after-inspector-opens.png), [D1-1180x820-comfortable.webm](recordings/D1-1180x820-comfortable.webm) |
| D1-1180x820-dense | Selected card fully visible after the Inspector opens and the grid reflows | 1180x820 | mouse | **PASS** | [D1-1180x820-dense-1-before.png](screenshots/D1-1180x820-dense-1-before.png), [D1-1180x820-dense-2-after-inspector-opens.png](screenshots/D1-1180x820-dense-2-after-inspector-opens.png) |
| D1H-1180x820-dense | Inspector heading visible together with the revealed card (E2 D1.1) | 1180x820 | mouse | **FAIL** | [D1-1180x820-dense-2-after-inspector-opens.png](screenshots/D1-1180x820-dense-2-after-inspector-opens.png) |
| D1-901x900-comfortable | Selected card fully visible after the Inspector opens and the grid reflows | 901x900 | mouse | **PASS** | [D1-901x900-comfortable-1-before.png](screenshots/D1-901x900-comfortable-1-before.png), [D1-901x900-comfortable-2-after-inspector-opens.png](screenshots/D1-901x900-comfortable-2-after-inspector-opens.png) |
| D1H-901x900-comfortable | Inspector heading visible together with the revealed card (E2 D1.1) | 901x900 | mouse | **FAIL** | [D1-901x900-comfortable-2-after-inspector-opens.png](screenshots/D1-901x900-comfortable-2-after-inspector-opens.png) |
| D1-901x900-dense | Selected card fully visible after the Inspector opens and the grid reflows | 901x900 | mouse | **PASS** | [D1-901x900-dense-1-before.png](screenshots/D1-901x900-dense-1-before.png), [D1-901x900-dense-2-after-inspector-opens.png](screenshots/D1-901x900-dense-2-after-inspector-opens.png) |
| D1H-901x900-dense | Inspector heading visible together with the revealed card (E2 D1.1) | 901x900 | mouse | **FAIL** | [D1-901x900-dense-2-after-inspector-opens.png](screenshots/D1-901x900-dense-2-after-inspector-opens.png) |
| D2-1500x900-pointer | Load next: focus on the first appended card, not selected, visible cue | 1500x900 | pointer | **PASS** | [D2-1500x900-pointer-after-load-next.png](screenshots/D2-1500x900-pointer-after-load-next.png) |
| D2-1500x900-enter | Load next: focus on the first appended card, not selected, visible cue | 1500x900 | enter | **PASS** | [D2-1500x900-enter-after-load-next.png](screenshots/D2-1500x900-enter-after-load-next.png) |
| D2-1500x900-space | Load next: focus on the first appended card, not selected, visible cue | 1500x900 | space | **PASS** | [D2-1500x900-space-after-load-next.png](screenshots/D2-1500x900-space-after-load-next.png) |
| D2-1180x820-pointer | Load next: focus on the first appended card, not selected, visible cue | 1180x820 | pointer | **PASS** | [D2-1180x820-pointer-after-load-next.png](screenshots/D2-1180x820-pointer-after-load-next.png), [D2-1180x820-pointer.webm](recordings/D2-1180x820-pointer.webm) |
| D2-1180x820-enter | Load next: focus on the first appended card, not selected, visible cue | 1180x820 | enter | **PASS** | [D2-1180x820-enter-after-load-next.png](screenshots/D2-1180x820-enter-after-load-next.png) |
| D2-1180x820-space | Load next: focus on the first appended card, not selected, visible cue | 1180x820 | space | **PASS** | [D2-1180x820-space-after-load-next.png](screenshots/D2-1180x820-space-after-load-next.png) |
| D2-901x900-pointer | Load next: focus on the first appended card, not selected, visible cue | 901x900 | pointer | **PASS** | [D2-901x900-pointer-after-load-next.png](screenshots/D2-901x900-pointer-after-load-next.png) |
| D2-901x900-enter | Load next: focus on the first appended card, not selected, visible cue | 901x900 | enter | **PASS** | [D2-901x900-enter-after-load-next.png](screenshots/D2-901x900-enter-after-load-next.png) |
| D2-901x900-space | Load next: focus on the first appended card, not selected, visible cue | 901x900 | space | **PASS** | [D2-901x900-space-after-load-next.png](screenshots/D2-901x900-space-after-load-next.png) |
| D2-900x900-pointer | Load next: focus on the first appended card, not selected, visible cue | 900x900 | pointer | **PASS** | [D2-900x900-pointer-after-load-next.png](screenshots/D2-900x900-pointer-after-load-next.png) |
| D2-900x900-enter | Load next: focus on the first appended card, not selected, visible cue | 900x900 | enter | **PASS** | [D2-900x900-enter-after-load-next.png](screenshots/D2-900x900-enter-after-load-next.png) |
| D2-900x900-space | Load next: focus on the first appended card, not selected, visible cue | 900x900 | space | **PASS** | [D2-900x900-space-after-load-next.png](screenshots/D2-900x900-space-after-load-next.png) |
| D2-899x900-pointer | Load next: focus on the first appended card, not selected, visible cue | 899x900 | pointer | **PASS** | [D2-899x900-pointer-after-load-next.png](screenshots/D2-899x900-pointer-after-load-next.png) |
| D2-899x900-enter | Load next: focus on the first appended card, not selected, visible cue | 899x900 | enter | **PASS** | [D2-899x900-enter-after-load-next.png](screenshots/D2-899x900-enter-after-load-next.png) |
| D2-899x900-space | Load next: focus on the first appended card, not selected, visible cue | 899x900 | space | **PASS** | [D2-899x900-space-after-load-next.png](screenshots/D2-899x900-space-after-load-next.png) |
| D2-390x844-pointer | Load next: focus on the first appended card, not selected, visible cue | 390x844 | pointer | **PASS** | [D2-390x844-pointer-after-load-next.png](screenshots/D2-390x844-pointer-after-load-next.png), [D2-390x844-pointer.webm](recordings/D2-390x844-pointer.webm) |
| D2-390x844-enter | Load next: focus on the first appended card, not selected, visible cue | 390x844 | enter | **PASS** | [D2-390x844-enter-after-load-next.png](screenshots/D2-390x844-enter-after-load-next.png) |
| D2-390x844-space | Load next: focus on the first appended card, not selected, visible cue | 390x844 | space | **PASS** | [D2-390x844-space-after-load-next.png](screenshots/D2-390x844-space-after-load-next.png) |
| ST-503-empty | Shared 503 on Home, then empty Registry | 1180x820 | mouse | **PASS** | [ST-1180-503-home.png](screenshots/ST-1180-503-home.png), [ST-1180-empty-home.png](screenshots/ST-1180-empty-home.png) |
| ST-409 | 409 during Load next: discarded, recovery focus, Reload | 1180x820 | mouse | **PASS** | [ST-1180-no-match.png](screenshots/ST-1180-no-match.png), [ST-1180-409-stale.png](screenshots/ST-1180-409-stale.png) |
| ST-413 | 413 detail bound in the Inspector | 1180x820 | mouse | **PASS** | [ST-1180-413.png](screenshots/ST-1180-413.png) |
| ST-UNKNOWN | UNKNOWN shown as UNKNOWN; versions not installation | 1180x820 | - | **PASS** | [ST-1180-unknown-statuses.png](screenshots/ST-1180-unknown-statuses.png) |
| J-390 | Home → Category → Tool → Inspector → Back (touch) | 390x844 | touch tap | **PASS** | [J-390-1-category-before-select.png](screenshots/J-390-1-category-before-select.png), [J-390-2-inspector.png](screenshots/J-390-2-inspector.png) |
| P-300 | Bounded performance check, 300 families | 1500x900 | mouse | **PASS** | — |
| P-1000 | Bounded performance check, 1000 families | 1500x900 | mouse | **PASS** | — |
| P-3000 | Bounded performance check, 3000 families | 1500x900 | mouse | **PASS** | — |
| X-swipe | Real touch swipe / momentum | - | - | **BLOCKED** | — |
| X-screen-reader | Screen-reader speech | - | - | **BLOCKED** | — |
| X-browsers | Firefox, Safari, Edge | - | - | **NOT RUN** | — |
| X-light | Light colour scheme | - | - | **NOT RUN** | — |
| X-live | Live Registry / real collection | - | - | **NOT RUN** | — |

## Screenshots (SHA-256)

| File | SHA-256 |
| --- | --- |
| `screenshots/D1-1180x820-comfortable-1-before.png` | `0fc10c1f6b6cd9f0807c28a735207f5540611234d287cdc301653b9112b7aaaa` |
| `screenshots/D1-1180x820-comfortable-2-after-inspector-opens.png` | `4751cfceff0c5f7e30520e0e25103eb815b237d08f19adcf45bcd31073613129` |
| `screenshots/D1-1180x820-comfortable-3-after-compact.png` | `78d687ebe91728b343b1b73dace1cb116d9c5e74bfefd73001fb8e56a2445ebb` |
| `screenshots/D1-1180x820-dense-1-before.png` | `24b7c52c7f3483597716d9cb85ec770d5e4a742def8971be311bec3576eae6d2` |
| `screenshots/D1-1180x820-dense-2-after-inspector-opens.png` | `28e3d707dff62833f69dfc6e3d072cf4ab4849fbefec64806100ed9c56001676` |
| `screenshots/D1-1500x900-comfortable-1-before.png` | `2dae317992b8399301908f5c06c519f08b67c88e1b0887abb602b7f169f4d2e4` |
| `screenshots/D1-1500x900-comfortable-2-after-inspector-opens.png` | `8dbaa0afa22763bc1b39ede70ac1d9bf329a4ca4a4c955f1bf0c5b48582e40f4` |
| `screenshots/D1-1500x900-dense-1-before.png` | `98a8ca4726f7da777a931f5bd99aadf9baae6eabcd13222f3cb7e062c51f4f4c` |
| `screenshots/D1-1500x900-dense-2-after-inspector-opens.png` | `ae4626fb3984d3cb80d6d455945898878df726a82a1ecba68cddc3d76f76fd74` |
| `screenshots/D1-901x900-comfortable-1-before.png` | `8437094805c87340103c11c5b3ac86cb0473d4fa1fe00d17a60293c4cd923788` |
| `screenshots/D1-901x900-comfortable-2-after-inspector-opens.png` | `4a17a2f34e8a3ed9dba60472dbedc1e2fb92f5dff8c5b5721ecbeb0cee723a0c` |
| `screenshots/D1-901x900-dense-1-before.png` | `f130c53cb0b71fe92e590c4455d17a3508b235ba9d029455f75049f84af84e29` |
| `screenshots/D1-901x900-dense-2-after-inspector-opens.png` | `e9bce6eaebeaf2851f50f1a65d716b48695079b6aba7d5f233d6b7ba44193cc8` |
| `screenshots/D2-1180x820-enter-after-load-next.png` | `9cb29cf8d9b70624ac177812c9cddc4fb02d16dc133b31a19ec6df640a1b9df6` |
| `screenshots/D2-1180x820-pointer-after-load-next.png` | `c68fdb48eb2282b0e32d4616be3fea2516ecc672271b4e4799c0ee1085c4fa45` |
| `screenshots/D2-1180x820-space-after-load-next.png` | `9cb29cf8d9b70624ac177812c9cddc4fb02d16dc133b31a19ec6df640a1b9df6` |
| `screenshots/D2-1500x900-enter-after-load-next.png` | `32063919e597a2e539f98b77df68c65945751141c0f7cec781ee23549d6710c1` |
| `screenshots/D2-1500x900-pointer-after-load-next.png` | `e92ceae62d141db56579b22d0ef0f94f44a99cde422130bafe16f491dfacdb68` |
| `screenshots/D2-1500x900-space-after-load-next.png` | `32063919e597a2e539f98b77df68c65945751141c0f7cec781ee23549d6710c1` |
| `screenshots/D2-390x844-enter-after-load-next.png` | `b0f00bb7c1ac72cadfb27f3656bb09335c04c6686240cdd49fb9ec94ee0d2a9e` |
| `screenshots/D2-390x844-pointer-after-load-next.png` | `670a1ee6a5d436090830fa5ec18eac2d1fe0e330b7433ef597ad6e82d00dfba2` |
| `screenshots/D2-390x844-space-after-load-next.png` | `b0f00bb7c1ac72cadfb27f3656bb09335c04c6686240cdd49fb9ec94ee0d2a9e` |
| `screenshots/D2-899x900-enter-after-load-next.png` | `ad1e1487d3652584eed098abf88bd6678c7c8d6b10c44f1542ca4f8c66f48c2a` |
| `screenshots/D2-899x900-pointer-after-load-next.png` | `90b7ed9e3c6a5ec6930ffd313d5e048d0fb1481d7ec8e92e9120691a5894feec` |
| `screenshots/D2-899x900-space-after-load-next.png` | `ad1e1487d3652584eed098abf88bd6678c7c8d6b10c44f1542ca4f8c66f48c2a` |
| `screenshots/D2-900x900-enter-after-load-next.png` | `d54025a75f8216797598cbacc708976618999afa006b60faa091bcdd7c010c2f` |
| `screenshots/D2-900x900-pointer-after-load-next.png` | `c44d600bbe8139526c44013e2a54b4fc1f8efd34780c33ea508e2cd35c545756` |
| `screenshots/D2-900x900-space-after-load-next.png` | `d54025a75f8216797598cbacc708976618999afa006b60faa091bcdd7c010c2f` |
| `screenshots/D2-901x900-enter-after-load-next.png` | `58dbf6f49aeee0e32888f2a76595fa75a44e939f63219e1ad705ef72f852f7a6` |
| `screenshots/D2-901x900-pointer-after-load-next.png` | `869b549483eed5305ea45d7f43e8899b50db8c6b84e7fb9f2b21ddf7353b8a56` |
| `screenshots/D2-901x900-space-after-load-next.png` | `58dbf6f49aeee0e32888f2a76595fa75a44e939f63219e1ad705ef72f852f7a6` |
| `screenshots/J-390-1-category-before-select.png` | `2b862e42003b81773f4075f24a7e17ce8fc554df986a9aff96d84f1bc38c9e7e` |
| `screenshots/J-390-2-inspector.png` | `25b1a67cb635cb7ddb8d1f7d29fbbff17f2345588e2de637142df333edf36ade` |
| `screenshots/J-390-3-after-back.png` | `8e6b7d36cccffef7d29891ec3c8634184b05f7a0d807c4208d333881c2d7954a` |
| `screenshots/ST-1180-409-after-reload.png` | `1db93d3cdb29b569f958eee62c292126629f9e9e885c644ed01caf95b9966569` |
| `screenshots/ST-1180-409-stale.png` | `e846aece1266819e37fb63733a3c97eb21300a71ebb1ae627e74ff6cab48eff5` |
| `screenshots/ST-1180-413.png` | `fb11b605dbfcb7ad6157bb19c04723f9a42420a11a5146f76099b13836d2dd0c` |
| `screenshots/ST-1180-503-home.png` | `0f88f8974410a0e81694d697423d49355edd21f09ffb8c4abb25097235e36c15` |
| `screenshots/ST-1180-empty-catalog.png` | `1906736563416d9a89ec64fae00a0819b795a48e89c685ccc44fa0105aa685ef` |
| `screenshots/ST-1180-empty-home.png` | `40fbde0b16c74a02ca615171ea9c9f2f039193a0c948fde3b10e3ca36c8512cc` |
| `screenshots/ST-1180-no-match.png` | `5200afee733efa94f05c56aca6caeb86dd1c932ea2c31a0c93e5363a5c84a488` |
| `screenshots/ST-1180-unknown-statuses.png` | `84cdae6cbc09e1992ac08f40f3439c5d4ea480a810ccd011f9418b7aee5305e5` |
| `screenshots/V-1180x820-01-home.png` | `145a2f66af649ba3526a2f6dcf87a22b6415a190ab87593196ef1e07eae69afa` |
| `screenshots/V-1180x820-02-categories.png` | `903e52505aafc9caf4a35b7e5d2909ad30e09adb4e1e3dfd4bc0dd2546009b04` |
| `screenshots/V-1180x820-03-category-first.png` | `390a8d2e055454223ed4f2b9a9801d4cd0310779d814f9529bcaf34bf6ecc09c` |
| `screenshots/V-1180x820-04-grid-comfortable.png` | `b5fff57af2999ca68b5af83b0e9aa8f377bfb8a487e1ea724e9c2a5bf9eb50e2` |
| `screenshots/V-1180x820-05-grid-dense.png` | `622fbd4bb0d962a6ea8cb15870af9b354ac11b84f13aac63b5538636082bf4bd` |
| `screenshots/V-1180x820-06-compact-dense.png` | `1c83b72d8b59565954c27703b3968e1d5ccbd061ce821e07232eba8c498e43bc` |
| `screenshots/V-1180x820-07-compact-comfortable.png` | `5e377c925c2a705f009aed4f9b059692a42b305a25138fd412e7fc15e554f591` |
| `screenshots/V-1180x820-08-catalog-with-inspector.png` | `c741cc5b775dd3ee9449c8c7783603421918043cc4ac6a1c1b6213b9b22a978e` |
| `screenshots/V-1500x900-01-home.png` | `69099916d928eef0b96bc8a308d1490888bf336057fa1adb9d687a2b66f33dfa` |
| `screenshots/V-1500x900-02-categories.png` | `05c8b8f606074fb192f5be61bcc332995b60cf7116e3b3cf031979ba88206585` |
| `screenshots/V-1500x900-03-category-first.png` | `02e9eb3a3177d67ee9ebcd41742a1e65d03a99381e2a8cf5883f78260fb5f218` |
| `screenshots/V-1500x900-04-grid-comfortable.png` | `a4eb8bc473299aece995c5789f7c7aed5d8bf5f3aa118d326206cd6a6e274bc0` |
| `screenshots/V-1500x900-05-grid-dense.png` | `5b7cdb0009cadaf59520dc848456ff1ab95f4fd2f752a727c95708fadb0dec16` |
| `screenshots/V-1500x900-06-compact-dense.png` | `fdd84d451ab38e26aaf4e772e257e5687a172d5fd124577025957d742ef4e5aa` |
| `screenshots/V-1500x900-07-compact-comfortable.png` | `da278b1d1faae54ad0d19aec4f041d25a64055d05627aa38d7b291652052a9ab` |
| `screenshots/V-1500x900-08-catalog-with-inspector.png` | `79af5a123d30106666fa7fdd7def333577cb2bf1214465ef2b36e17be2f9c022` |
| `screenshots/V-390x844-01-home.png` | `22fa965049aff87f142fe5b4cf2d301188841c315a10cc296c80fa03735f39a6` |
| `screenshots/V-390x844-02-categories.png` | `748cf8dd85c426a99cf9bbbc9cb382990b4fa6c234c23ec3d20ec196de275f96` |
| `screenshots/V-390x844-03-category-first.png` | `db2630ee6f55cec5162d1f2b51d402e03da9bdb41f7e2677ce60528630fb5bbd` |
| `screenshots/V-390x844-04-grid-comfortable.png` | `3cd82758735f88bb510ef4112ea8df2fe687c4c491e2a8033769cec0db44bb99` |
| `screenshots/V-390x844-05-grid-dense.png` | `c73b4716a4ca7e1ec8cf6c43fda8f4aca3e93096f5ad90095494dbffad1194ff` |
| `screenshots/V-390x844-06-compact-dense.png` | `38b97706f06036487fd511b44bc14ef8f21fb4005baf5c03e5d688c6d4a1e4e6` |
| `screenshots/V-390x844-07-compact-comfortable.png` | `c78e82bc1b86914513f56376de545fd240c7341e0aeaff0cc9ef9e3c34933d13` |
| `screenshots/V-390x844-08-catalog-with-inspector.png` | `1341e1f1b34da7f407e3a581225ef0e1be863ade378fd90df9f93af70b55f3a7` |
| `screenshots/V-899x900-01-home.png` | `2e08d5fb259cd86edb92cd98e82b3b01e5ad161f3c41db0e5dc01b6e3d6f3925` |
| `screenshots/V-899x900-02-categories.png` | `94e1660169adf0c1120228c8960d17737eaf401327bd439236352c737620c584` |
| `screenshots/V-899x900-03-category-first.png` | `4be10505f5c529b7d08bd1306c7f2827cb525a037bc1712ef3fb042deb1e3f15` |
| `screenshots/V-899x900-04-grid-comfortable.png` | `2c8c1afa2cdcd3109b4ab7f0151b55913b77c1b228c925f65fc83a956f3b1139` |
| `screenshots/V-899x900-05-grid-dense.png` | `ce8236b0a058d184b9a9f78720f33782b22cdf2e77dfaab6f8ce9f9a7556a558` |
| `screenshots/V-899x900-06-compact-dense.png` | `d831977ca3a26bc70152496809d3e17e4152a519874a90ad40c591858bc755f6` |
| `screenshots/V-899x900-07-compact-comfortable.png` | `27705c1a3f6472e271195aea5fa9ec1d0b49148a291c360aa6da2c80d189b54d` |
| `screenshots/V-899x900-08-catalog-with-inspector.png` | `19c49b283d8e9a2659449a015b8029145be68ab75dc64c02ea569b38a1739d68` |
| `screenshots/V-900x900-01-home.png` | `a86ae61355cad0859502ca1b66e156d37f6f4e786a9060bd048f2f918936ad65` |
| `screenshots/V-900x900-02-categories.png` | `88f7c0a222b6fbe8a63bd18d2211dd4cdea6565a6177ec965051d7086ed497b8` |
| `screenshots/V-900x900-03-category-first.png` | `9c2b557e0c73afbb08e68eff95434dabdfc5e119dd940cbb37aeaa66161239d6` |
| `screenshots/V-900x900-04-grid-comfortable.png` | `fabecb4f635e9ffd4fa8f0417bfa61345ac0c86b46f3bbb02eed3e2a66d8de13` |
| `screenshots/V-900x900-05-grid-dense.png` | `f50b80b88fd6179592f4046f7377d2e1fb113a19da9430dfa1b7d03366d09154` |
| `screenshots/V-900x900-06-compact-dense.png` | `044861389cd7f331a49a3f405b43608ca1f328ecf12cd7db2278542690ec9063` |
| `screenshots/V-900x900-07-compact-comfortable.png` | `a10830734eb94e184fc659dcd7150d0e3b2e2ae76f2844bcb8e2b61eae9b2715` |
| `screenshots/V-900x900-08-catalog-with-inspector.png` | `074ea766ccad7d263778080a96ce5c77724174645b4b4ce28ae7c3c5d111b611` |
| `screenshots/V-901x900-01-home.png` | `b73d005733dd1a9241061a4384edbb102388c01e4f8826a8a1577c3dc9eb65a1` |
| `screenshots/V-901x900-02-categories.png` | `ca21af5c82dd5c8dafd8463e0d3309039e9ee758d1fcecdda7cd56a989c63770` |
| `screenshots/V-901x900-03-category-first.png` | `0f7e33a58a3a7e4a2abcd41506f616ef089d81eb9d1d9c7c533fdf1c193573c9` |
| `screenshots/V-901x900-04-grid-comfortable.png` | `75e23fa261b24f9bf6fdce3dfc200d863254fc95b9057c1f9f83ac382eecdd17` |
| `screenshots/V-901x900-05-grid-dense.png` | `338cd1d685d7b118afdfbad280e1e61f64dda60c73764e05b6694da535aa4a86` |
| `screenshots/V-901x900-06-compact-dense.png` | `747c4cd487835d71d87659bf866169b60ac030d6a06cdc5caa32e1142b3425ce` |
| `screenshots/V-901x900-07-compact-comfortable.png` | `d5f4ddbbb16403480fda47b5b9d7fd1c73b95176de4ab287eb0064c9ce612506` |
| `screenshots/V-901x900-08-catalog-with-inspector.png` | `3f3f19087dfd43c473054063d9e228896ae65e77be80b76daed1d5dd27d19cb6` |

## Recordings

| File | Bytes | SHA-256 |
| --- | --- | --- |
| `recordings/D1-1180x820-comfortable.webm` | 198682 | `aae6f0a4da4675c524e1acacb4c4ce693bf222778c39e4e2af9eb958263b5834` |
| `recordings/D2-1180x820-pointer.webm` | 201243 | `c11051c76841ceedd061a4f092be0b514ac16ba0ca7247c5fe9a9dbfdc883afa` |
| `recordings/D2-390x844-pointer.webm` | 129196 | `d4c5b9eeea252745710f73db86ecf2da73717780077192c704dae0f2ce87046a` |
| `recordings/J-390-home-category-tool-back.webm` | 186496 | `191a1b03981dce8510e6776b6f7fa4913bdd7b8ca4be3dd72f4e6bb24c96a604` |
