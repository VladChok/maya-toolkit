# V1-I1.3 Independent Pane Scroll & Context — Browser Evidence

**Branch:** `codex/toolvault-v1-i1-3-scroll-context` (from V1-I1.1 `dc68319`) · report: [`docs/ui/V1-I1-3-SCROLL-CONTEXT.md`](../../docs/ui/V1-I1-3-SCROLL-CONTEXT.md)
**Captured:** 2026-10-10T21:58:03Z · Chromium 141.0.7390.37 headless, Playwright 1.56.0, device scale 1, dark (Graphite).
**Data:** Synthetic Registry v1 only: long (60 families), long2 (61, new revision), missing file (503); intercepted HTTP 500 for the generic error.
**Result:** **48 PASS / 0 FAIL / 2 BLOCKED / 3 NOT RUN**.

## D1H before / after

Baseline (I1.1 `dc68319`): Inspector heading top [-5364, -4078] px at 1500, [-6825, -5349] px at 1180, [-9764, -8133] px at 901 (comfortable, dense), i.e. far above the viewport.

I1.3, deep selection (card 30 of 30). Boxes are viewport coordinates; the Catalog interval is the pane below its sticky heading.

| Case | Family | Card before select | Card after | Catalog pane interval | Inspector heading top | Catalog / Inspector scrollTop | Document scrollY | activeElement | Result |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1500x900-grid-comfortable | family-029 | {'top': 179, 'bottom': 1000, 'height': 821} | {'top': 528, 'bottom': 880, 'height': 352} | 284–887 | 186 | 5554 / 0 | 0 | family-029 | **PASS** |
| 1500x900-grid-dense | family-029 | {'top': 286, 'bottom': 894, 'height': 608} | {'top': 586, 'bottom': 879, 'height': 292} | 284–887 | 186 | 4269 / 0 | 0 | family-029 | **PASS** |
| 1500x900-compact-comfortable | family-029 | {'top': 633, 'bottom': 799, 'height': 166} | {'top': 713, 'bottom': 879, 'height': 166} | 284–887 | 186 | 6296 / 0 | 0 | family-029 | **PASS** |
| 1500x900-compact-dense | family-029 | {'top': 662, 'bottom': 799, 'height': 137} | {'top': 742, 'bottom': 879, 'height': 137} | 284–887 | 186 | 5133 / 0 | 0 | family-029 | **PASS** |
| 1180x820-grid-comfortable | family-029 | {'top': 368, 'bottom': 785, 'height': 418} | {'top': 471, 'bottom': 798, 'height': 327} | 338–807 | 241 | 7072 / 0 | 0 | family-029 | **PASS** |
| 1180x820-grid-dense | family-029 | {'top': 385, 'bottom': 769, 'height': 383} | {'top': 527, 'bottom': 799, 'height': 272} | 338–807 | 241 | 5595 / 0 | 0 | family-029 | **PASS** |
| 1180x820-compact-comfortable | family-029 | {'top': 552, 'bottom': 719, 'height': 166} | {'top': 612, 'bottom': 799, 'height': 186} | 338–807 | 241 | 8636 / 0 | 0 | family-029 | **PASS** |
| 1180x820-compact-dense | family-029 | {'top': 582, 'bottom': 719, 'height': 137} | {'top': 642, 'bottom': 799, 'height': 157} | 338–807 | 241 | 7186 / 0 | 0 | family-029 | **PASS** |
| 901x900-grid-comfortable | family-029 | {'top': 408, 'bottom': 826, 'height': 418} | {'top': 623, 'bottom': 879, 'height': 256} | 338–887 | 241 | 10010 / 0 | 0 | family-029 | **PASS** |
| 901x900-grid-dense | family-029 | {'top': 425, 'bottom': 808, 'height': 383} | {'top': 657, 'bottom': 878, 'height': 222} | 338–887 | 241 | 8380 / 0 | 0 | family-029 | **PASS** |
| 901x900-compact-comfortable | family-029 | {'top': 612, 'bottom': 798, 'height': 186} | {'top': 623, 'bottom': 879, 'height': 256} | 338–887 | 241 | 9778 / 0 | 0 | family-029 | **PASS** |
| 901x900-compact-dense | family-029 | {'top': 642, 'bottom': 798, 'height': 157} | {'top': 657, 'bottom': 878, 'height': 222} | 338–887 | 241 | 8380 / 0 | 0 | family-029 | **PASS** |

Each observation in `scroll-matrix.json` also records activeElement, selected family id, focus-visible / transfer cue, card and active rectangles, both pane scroll offsets, the document scroll and the viewport, before and after the action.

## Reproduce

```
PYTHONDONTWRITEBYTECODE=1 python3 handoffs/v1-i1-3-scroll-evidence/capture_v1_i1_3.py
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_toolvault_registry_scroll_v13
```

The capture ran on the working tree that became this commit. SHA-256 of the product files tested:

| File | SHA-256 |
| --- | --- |
| `toolvault/ui/registry.html` | `95e7490e2f78c4c533f1130b4b4b69533654bece33d308e83a207c113bb06a3a` |
| `toolvault/ui/registry.css` | `7f364d57fa4ffedfe8c32f93c4605a1fb36bf032aca47bd9baab0027e90df850` |
| `toolvault/ui/registry-app.js` | `5a5ad4d5e8f8616ae9e5d17849f596a3272881b29a5fd0af2c992fb686a7e3bf` |

## Observations

| ID | Check | Viewport | Input | Result | Evidence |
| --- | --- | --- | --- | --- | --- |
| A-1500x900-grid-comfortable | Deep selection: card fully in the Catalog pane AND Inspector heading + identity visible | 1500x900 | mouse | **PASS** | [A-1500x900-grid-comfortable-1-before-select.png](screenshots/A-1500x900-grid-comfortable-1-before-select.png), [A-1500x900-grid-comfortable-2-after-select.png](screenshots/A-1500x900-grid-comfortable-2-after-select.png) |
| A-1500x900-grid-dense | Deep selection: card fully in the Catalog pane AND Inspector heading + identity visible | 1500x900 | mouse | **PASS** | [A-1500x900-grid-dense-1-before-select.png](screenshots/A-1500x900-grid-dense-1-before-select.png), [A-1500x900-grid-dense-2-after-select.png](screenshots/A-1500x900-grid-dense-2-after-select.png) |
| A-1500x900-compact-comfortable | Deep selection: card fully in the Catalog pane AND Inspector heading + identity visible | 1500x900 | mouse | **PASS** | [A-1500x900-compact-comfortable-1-before-select.png](screenshots/A-1500x900-compact-comfortable-1-before-select.png), [A-1500x900-compact-comfortable-2-after-select.png](screenshots/A-1500x900-compact-comfortable-2-after-select.png) |
| A-1500x900-compact-dense | Deep selection: card fully in the Catalog pane AND Inspector heading + identity visible | 1500x900 | mouse | **PASS** | [A-1500x900-compact-dense-1-before-select.png](screenshots/A-1500x900-compact-dense-1-before-select.png), [A-1500x900-compact-dense-2-after-select.png](screenshots/A-1500x900-compact-dense-2-after-select.png) |
| A-1180x820-grid-comfortable | Deep selection: card fully in the Catalog pane AND Inspector heading + identity visible | 1180x820 | mouse | **PASS** | [A-1180x820-grid-comfortable-1-before-select.png](screenshots/A-1180x820-grid-comfortable-1-before-select.png), [A-1180x820-grid-comfortable-2-after-select.png](screenshots/A-1180x820-grid-comfortable-2-after-select.png) |
| A-1180x820-grid-dense | Deep selection: card fully in the Catalog pane AND Inspector heading + identity visible | 1180x820 | mouse | **PASS** | [A-1180x820-grid-dense-1-before-select.png](screenshots/A-1180x820-grid-dense-1-before-select.png), [A-1180x820-grid-dense-2-after-select.png](screenshots/A-1180x820-grid-dense-2-after-select.png) |
| A-1180x820-compact-comfortable | Deep selection: card fully in the Catalog pane AND Inspector heading + identity visible | 1180x820 | mouse | **PASS** | [A-1180x820-compact-comfortable-1-before-select.png](screenshots/A-1180x820-compact-comfortable-1-before-select.png), [A-1180x820-compact-comfortable-2-after-select.png](screenshots/A-1180x820-compact-comfortable-2-after-select.png) |
| A-1180x820-compact-dense | Deep selection: card fully in the Catalog pane AND Inspector heading + identity visible | 1180x820 | mouse | **PASS** | [A-1180x820-compact-dense-1-before-select.png](screenshots/A-1180x820-compact-dense-1-before-select.png), [A-1180x820-compact-dense-2-after-select.png](screenshots/A-1180x820-compact-dense-2-after-select.png) |
| A-901x900-grid-comfortable | Deep selection: card fully in the Catalog pane AND Inspector heading + identity visible | 901x900 | mouse | **PASS** | [A-901x900-grid-comfortable-1-before-select.png](screenshots/A-901x900-grid-comfortable-1-before-select.png), [A-901x900-grid-comfortable-2-after-select.png](screenshots/A-901x900-grid-comfortable-2-after-select.png) |
| A-901x900-grid-dense | Deep selection: card fully in the Catalog pane AND Inspector heading + identity visible | 901x900 | mouse | **PASS** | [A-901x900-grid-dense-1-before-select.png](screenshots/A-901x900-grid-dense-1-before-select.png), [A-901x900-grid-dense-2-after-select.png](screenshots/A-901x900-grid-dense-2-after-select.png) |
| A-901x900-compact-comfortable | Deep selection: card fully in the Catalog pane AND Inspector heading + identity visible | 901x900 | mouse | **PASS** | [A-901x900-compact-comfortable-1-before-select.png](screenshots/A-901x900-compact-comfortable-1-before-select.png), [A-901x900-compact-comfortable-2-after-select.png](screenshots/A-901x900-compact-comfortable-2-after-select.png) |
| A-901x900-compact-dense | Deep selection: card fully in the Catalog pane AND Inspector heading + identity visible | 901x900 | mouse | **PASS** | [A-901x900-compact-dense-1-before-select.png](screenshots/A-901x900-compact-dense-1-before-select.png), [A-901x900-compact-dense-2-after-select.png](screenshots/A-901x900-compact-dense-2-after-select.png) |
| B-1500x900 | Catalog and Inspector scroll independently; no scroll chaining | 1500x900 | mouse wheel | **PASS** | [B-1500x900-both-panes-scrolled.png](screenshots/B-1500x900-both-panes-scrolled.png) |
| B-1180x820 | Catalog and Inspector scroll independently; no scroll chaining | 1180x820 | mouse wheel | **PASS** | [B-1180x820-both-panes-scrolled.png](screenshots/B-1180x820-both-panes-scrolled.png), [B-independent-1180x820.webm](recordings/B-independent-1180x820.webm) |
| B-901x900 | Catalog and Inspector scroll independently; no scroll chaining | 901x900 | mouse wheel | **PASS** | [B-901x900-both-panes-scrolled.png](screenshots/B-901x900-both-panes-scrolled.png) |
| C-1500x900-pointer-grid-comfortable | Load next focuses the first new card in the Catalog pane, without selecting it | 1500x900 | pointer | **PASS** | [C-1500x900-pointer-grid-comfortable-after-load-next.png](screenshots/C-1500x900-pointer-grid-comfortable-after-load-next.png) |
| C-1500x900-enter-grid-comfortable | Load next focuses the first new card in the Catalog pane, without selecting it | 1500x900 | enter | **PASS** | [C-1500x900-enter-grid-comfortable-after-load-next.png](screenshots/C-1500x900-enter-grid-comfortable-after-load-next.png) |
| C-1500x900-space-grid-comfortable | Load next focuses the first new card in the Catalog pane, without selecting it | 1500x900 | space | **PASS** | [C-1500x900-space-grid-comfortable-after-load-next.png](screenshots/C-1500x900-space-grid-comfortable-after-load-next.png) |
| C-1500x900-pointer-compact-dense | Load next focuses the first new card in the Catalog pane, without selecting it | 1500x900 | pointer | **PASS** | [C-1500x900-pointer-compact-dense-after-load-next.png](screenshots/C-1500x900-pointer-compact-dense-after-load-next.png) |
| C-1180x820-pointer-grid-comfortable | Load next focuses the first new card in the Catalog pane, without selecting it | 1180x820 | pointer | **PASS** | [C-1180x820-pointer-grid-comfortable-after-load-next.png](screenshots/C-1180x820-pointer-grid-comfortable-after-load-next.png), [C-D2-1180x820-pointer-grid-comfortable.webm](recordings/C-D2-1180x820-pointer-grid-comfortable.webm) |
| C-1180x820-enter-grid-comfortable | Load next focuses the first new card in the Catalog pane, without selecting it | 1180x820 | enter | **PASS** | [C-1180x820-enter-grid-comfortable-after-load-next.png](screenshots/C-1180x820-enter-grid-comfortable-after-load-next.png) |
| C-1180x820-space-grid-comfortable | Load next focuses the first new card in the Catalog pane, without selecting it | 1180x820 | space | **PASS** | [C-1180x820-space-grid-comfortable-after-load-next.png](screenshots/C-1180x820-space-grid-comfortable-after-load-next.png) |
| C-1180x820-pointer-compact-dense | Load next focuses the first new card in the Catalog pane, without selecting it | 1180x820 | pointer | **PASS** | [C-1180x820-pointer-compact-dense-after-load-next.png](screenshots/C-1180x820-pointer-compact-dense-after-load-next.png) |
| C-901x900-pointer-grid-comfortable | Load next focuses the first new card in the Catalog pane, without selecting it | 901x900 | pointer | **PASS** | [C-901x900-pointer-grid-comfortable-after-load-next.png](screenshots/C-901x900-pointer-grid-comfortable-after-load-next.png) |
| C-901x900-enter-grid-comfortable | Load next focuses the first new card in the Catalog pane, without selecting it | 901x900 | enter | **PASS** | [C-901x900-enter-grid-comfortable-after-load-next.png](screenshots/C-901x900-enter-grid-comfortable-after-load-next.png) |
| C-901x900-space-grid-comfortable | Load next focuses the first new card in the Catalog pane, without selecting it | 901x900 | space | **PASS** | [C-901x900-space-grid-comfortable-after-load-next.png](screenshots/C-901x900-space-grid-comfortable-after-load-next.png) |
| C-901x900-pointer-compact-dense | Load next focuses the first new card in the Catalog pane, without selecting it | 901x900 | pointer | **PASS** | [C-901x900-pointer-compact-dense-after-load-next.png](screenshots/C-901x900-pointer-compact-dense-after-load-next.png) |
| D-evidence-pointer | Load more evidence: New evidence record focused inside the Inspector pane | 1500x900 | pointer | **PASS** | [D-1500x900-evidence-pointer.png](screenshots/D-1500x900-evidence-pointer.png) |
| D-evidence-enter | Load more evidence: New evidence record focused inside the Inspector pane | 1500x900 | enter | **PASS** | [D-1500x900-evidence-enter.png](screenshots/D-1500x900-evidence-enter.png) |
| E-back-ordinary-390x844 | M1 Back rule (ordinary) | 390x844 | pointer/tap | **PASS** | [E-back-ordinary-390x844.png](screenshots/E-back-ordinary-390x844.png) |
| E-back-ordinary-900x900 | M1 Back rule (ordinary) | 900x900 | pointer/tap | **PASS** | [E-back-ordinary-900x900.png](screenshots/E-back-ordinary-900x900.png) |
| E-back-partial-390x844 | M1 Back rule (partial) | 390x844 | pointer/tap | **PASS** | [E-back-partial-390x844.png](screenshots/E-back-partial-390x844.png) |
| E-back-tall-390x240 | M1 Back rule (tall) | 390x240 | pointer/tap | **PASS** | [E-back-tall-390x240.png](screenshots/E-back-tall-390x240.png) |
| F-transitions | 901→900→899→901→1180→1500→1180×600→1180×820 with a selection | variable | resize | **PASS** | [F-transition-900x900.png](screenshots/F-transition-900x900.png), [F-transition-899x900.png](screenshots/F-transition-899x900.png) |
| G-low-1180x600 | Low window: document scrolling (I1.1 behaviour) | 1180x600 | mouse | **PASS** | [G-low-1180x600.png](screenshots/G-low-1180x600.png) |
| G-low-1500x640 | Low window: document scrolling (I1.1 behaviour) | 1500x640 | mouse | **PASS** | [G-low-1500x640.png](screenshots/G-low-1500x640.png) |
| H-1500x900-loading-error | Loading state and a generic (HTTP 500) continuation error | 1500x900 | mouse | **PASS** | [H-1500x900-1-loading.png](screenshots/H-1500x900-1-loading.png), [H-1500x900-2-generic-error.png](screenshots/H-1500x900-2-generic-error.png) |
| H-1180x820-loading-error | Loading state and a generic (HTTP 500) continuation error | 1180x820 | mouse | **PASS** | [H-1180x820-1-loading.png](screenshots/H-1180x820-1-loading.png), [H-1180x820-2-generic-error.png](screenshots/H-1180x820-2-generic-error.png) |
| H-901x900-loading-error | Loading state and a generic (HTTP 500) continuation error | 901x900 | mouse | **PASS** | [H-901x900-1-loading.png](screenshots/H-901x900-1-loading.png), [H-901x900-2-generic-error.png](screenshots/H-901x900-2-generic-error.png) |
| H-900x900-loading-error | Loading state and a generic (HTTP 500) continuation error | 900x900 | mouse | **PASS** | [H-900x900-1-loading.png](screenshots/H-900x900-1-loading.png), [H-900x900-2-generic-error.png](screenshots/H-900x900-2-generic-error.png) |
| H-899x900-loading-error | Loading state and a generic (HTTP 500) continuation error | 899x900 | mouse | **PASS** | [H-899x900-1-loading.png](screenshots/H-899x900-1-loading.png), [H-899x900-2-generic-error.png](screenshots/H-899x900-2-generic-error.png) |
| H-390x844-loading-error | Loading state and a generic (HTTP 500) continuation error | 390x844 | touch | **PASS** | [H-390x844-1-loading.png](screenshots/H-390x844-1-loading.png), [H-390x844-2-generic-error.png](screenshots/H-390x844-2-generic-error.png) |
| H-409-split | 409 in split mode: recovery focus, then the selected card focused inside the Catalog pane | 1500x900 | mouse | **PASS** | [H-1500-409-stale.png](screenshots/H-1500-409-stale.png), [H-1500-409-after-reload.png](screenshots/H-1500-409-after-reload.png) |
| H-503-split | Shared 503 in the catalog view | 1500x900 | - | **PASS** | [H-1500-503.png](screenshots/H-1500-503.png) |
| I-keyboard | Arrow and Tab focus stay visible below the sticky heading; Tab leaves the Catalog pane (no trap) | 1180x820 | keyboard | **PASS** | [I-1180-keyboard.png](screenshots/I-1180-keyboard.png) |
| J-1500x900 | No horizontal clipping; Inspector end reachable inside its pane | 1500x900 | - | **PASS** | [J-1500x900-inspector-end.png](screenshots/J-1500x900-inspector-end.png) |
| J-1180x820 | No horizontal clipping; Inspector end reachable inside its pane | 1180x820 | - | **PASS** | [J-1180x820-inspector-end.png](screenshots/J-1180x820-inspector-end.png) |
| J-901x900 | No horizontal clipping; Inspector end reachable inside its pane | 901x900 | - | **PASS** | [J-901x900-inspector-end.png](screenshots/J-901x900-inspector-end.png) |
| X-swipe | Real touch swipe / momentum in panes | - | - | **BLOCKED** | — |
| X-screen-reader | Screen-reader speech | - | - | **BLOCKED** | — |
| X-real-zoom | Browser zoom 200 % | - | - | **NOT RUN** | — |
| X-browsers | Firefox, Safari, Edge | - | - | **NOT RUN** | — |
| X-live | Live Registry / real collection | - | - | **NOT RUN** | — |

## Screenshots (SHA-256)

| File | SHA-256 |
| --- | --- |
| `screenshots/A-1180x820-compact-comfortable-1-before-select.png` | `e90843381d9f334a07ab60feeb8b424557ec2d14f93e3e63576eb5a5d9321ec8` |
| `screenshots/A-1180x820-compact-comfortable-2-after-select.png` | `be628d761ed109cf147d81496b66576338d2488fd0524a53bc1217a090976fe7` |
| `screenshots/A-1180x820-compact-dense-1-before-select.png` | `2263eb320529bfca911a8788e3f65aba32110dc92545b30e9ac92c7ef3fc8b2a` |
| `screenshots/A-1180x820-compact-dense-2-after-select.png` | `85ac197f1df5b0d5583b61f184620e918483ba65235544526bce64decc41c155` |
| `screenshots/A-1180x820-grid-comfortable-1-before-select.png` | `4cb88f7026c23961955dab718182288f0e1107e41d8ddbc268afea933832920b` |
| `screenshots/A-1180x820-grid-comfortable-2-after-select.png` | `57b7a6511f1d5d3bb1399459ab96a26d8095c8119e1b53c25f8f566321db3463` |
| `screenshots/A-1180x820-grid-dense-1-before-select.png` | `f3b9c3925ea82c46860754b315bdabdc72bdc58577d6e2ad7fe993477fa1eff9` |
| `screenshots/A-1180x820-grid-dense-2-after-select.png` | `9571abaab3dfb8a9d08364beb559a519d768a2ee926190548446f61c6a0f0880` |
| `screenshots/A-1500x900-compact-comfortable-1-before-select.png` | `da042da5efae02038dab5c844532ea20ca3ee6675533e1b1ead16cc90625c4ba` |
| `screenshots/A-1500x900-compact-comfortable-2-after-select.png` | `9ba75195de19357885328a73ab7614740f78889546bb23243ab4c59633456fb2` |
| `screenshots/A-1500x900-compact-dense-1-before-select.png` | `7de6e8707879f77c8e510b9859bcd0dd9e48233627764e33335afb8f781e03ab` |
| `screenshots/A-1500x900-compact-dense-2-after-select.png` | `5167eb0dd98f3d350aafccb2bc5ae2ca502d6726fccb6156f0b8cda286bd3c2f` |
| `screenshots/A-1500x900-grid-comfortable-1-before-select.png` | `55d748a350aa7c907315f0e47ffdbf2fc9f99567373fab094dc500cf516cc15a` |
| `screenshots/A-1500x900-grid-comfortable-2-after-select.png` | `14bbc63a28073683872b630177a82bb451195045630835163ddfea9ccd7d12ac` |
| `screenshots/A-1500x900-grid-dense-1-before-select.png` | `de7dd41a3cd4fe0c04332d18c082fbd9bd30d0dddce3c3422bc00a2bbfb8c4fe` |
| `screenshots/A-1500x900-grid-dense-2-after-select.png` | `484f0319a2ed3758f9f77131362812af23dbf3fbf068d5e64d0dbc403cd044b6` |
| `screenshots/A-901x900-compact-comfortable-1-before-select.png` | `de0cc1bf6c6af10cbacd9f1670ab92a81525dc052b652198c40c2719eacc622a` |
| `screenshots/A-901x900-compact-comfortable-2-after-select.png` | `689a5b55a3bbe3e719ee9deec743822d188655f1b8e576ba3b68dceb4b2de667` |
| `screenshots/A-901x900-compact-dense-1-before-select.png` | `1e72ab282a77acd5248241e5802fc9bcd9e53d34f0f16845e5dc4b97396e1814` |
| `screenshots/A-901x900-compact-dense-2-after-select.png` | `7cb201c26083b6c2ef504f96c20ebc89988c7387a3970bce632a2570c282c36f` |
| `screenshots/A-901x900-grid-comfortable-1-before-select.png` | `c59317704c986c28d1a99e0772fb6bb7174863fe3eef79a7f0538ad1c9d8c176` |
| `screenshots/A-901x900-grid-comfortable-2-after-select.png` | `cfc4f1f8829f016ae6ea266c7800aea6e13118037ae41dda3dbc2a175f942abd` |
| `screenshots/A-901x900-grid-dense-1-before-select.png` | `6552152ddafe5eddf456841fd45a85f4f5a36d29680d620f38130ff248a5c654` |
| `screenshots/A-901x900-grid-dense-2-after-select.png` | `3e08ed6f0c2b99ed2f763e03a4119f7f44171d261a6c9d161db42e9b6785c8ff` |
| `screenshots/B-1180x820-both-panes-scrolled.png` | `e79660dcbdf458b91e5c35186af3c8b2327751f29035c67479a80a7ea859ad22` |
| `screenshots/B-1500x900-both-panes-scrolled.png` | `45fb5dc9e8f94c4cfd9aa4c75784ec832d5239771976fcd9a04a620c5b828d5a` |
| `screenshots/B-901x900-both-panes-scrolled.png` | `1bbd528ce5fa35b61f7d5cdc457e148e97ce3d066fc0fcf94274be550f88e67a` |
| `screenshots/C-1180x820-enter-grid-comfortable-after-load-next.png` | `c43bc6f1928dd3374b53f620bf9986bc646f54db7865b76f8536ca7aae325f98` |
| `screenshots/C-1180x820-pointer-compact-dense-after-load-next.png` | `90367eef35b86e11350a82a41f537e805e1c5b35f9e6cc9b62617a587f0a9360` |
| `screenshots/C-1180x820-pointer-grid-comfortable-after-load-next.png` | `6d1ef618c126619594217eae76dfd292d727e12536335680cee1b3370cac5d06` |
| `screenshots/C-1180x820-space-grid-comfortable-after-load-next.png` | `c43bc6f1928dd3374b53f620bf9986bc646f54db7865b76f8536ca7aae325f98` |
| `screenshots/C-1500x900-enter-grid-comfortable-after-load-next.png` | `561f8b47ee8a06aa7cd30b63034caa5d0f756f763a233668bb826727254ca477` |
| `screenshots/C-1500x900-pointer-compact-dense-after-load-next.png` | `75809dc3397102dfe3a28ce380fd19a5aa241816f3afbc5e4bba3933098c812d` |
| `screenshots/C-1500x900-pointer-grid-comfortable-after-load-next.png` | `b5005cf84c1a07086399340c91b9971117400c2c70897ed1735473fa53726519` |
| `screenshots/C-1500x900-space-grid-comfortable-after-load-next.png` | `561f8b47ee8a06aa7cd30b63034caa5d0f756f763a233668bb826727254ca477` |
| `screenshots/C-901x900-enter-grid-comfortable-after-load-next.png` | `92cc401c5d8b172574bf538b9bfb823029481f38e7066df19baf5f64c0b4bd41` |
| `screenshots/C-901x900-pointer-compact-dense-after-load-next.png` | `f7aacec5d72c3f284b3316de574f681ab24aa64a06b403393d5eb5fae15d6fb0` |
| `screenshots/C-901x900-pointer-grid-comfortable-after-load-next.png` | `2c8a4ba87c057755ae1d994114a143f277b0a96276efb44195001955b71a0253` |
| `screenshots/C-901x900-space-grid-comfortable-after-load-next.png` | `92cc401c5d8b172574bf538b9bfb823029481f38e7066df19baf5f64c0b4bd41` |
| `screenshots/D-1500x900-evidence-enter.png` | `96e906bf8fd98dd9dc1c358e46cdc81970d23d66b56df045af89db26f2f7b0aa` |
| `screenshots/D-1500x900-evidence-pointer.png` | `37999345e86c45213470c850d0559ad32135c6ce24dec08e91aed7770510f12a` |
| `screenshots/E-back-ordinary-390x844.png` | `0c1118754c0bb33fa17da664a984791e12d15ca5e061fe4c7dd5273768cbef85` |
| `screenshots/E-back-ordinary-900x900.png` | `fee93c77f443fddc14e97cd2f7bbdefa091365517b0939edd3be077846a3ffdc` |
| `screenshots/E-back-partial-390x844.png` | `fe08d3cda6cb82491eb0905c27751237935a28bf46687fb1dba9efba393b6504` |
| `screenshots/E-back-tall-390x240.png` | `d52703004036df30179055cb4cc81a4a5cbf7117230c28c187c81fa13484aa72` |
| `screenshots/F-transition-1180x600.png` | `e0072d4c3428420523d0f83ab9b63abd072b50ea0c190e2955296859151aa361` |
| `screenshots/F-transition-1180x820.png` | `98a7209f6787de328497cf133b61a69eeab358e57b27427ebab0d1e98d95a4e2` |
| `screenshots/F-transition-1500x900.png` | `62a95c64a3b9f19a26354724c8c5b29c72b6f9e0bea71906d30c4f8f5a9565fd` |
| `screenshots/F-transition-899x900.png` | `ceab3729d455872f68ec0c4afbf38c3f12149c11c6b3cc363f241d772bc9d881` |
| `screenshots/F-transition-900x900.png` | `c8f84c65a505eeaff56fc8bf0dc3998d176531946e07812e9750675f13751346` |
| `screenshots/F-transition-901x900.png` | `dd75eda12525ebd2b811ecedc57e4e5a162bb1b192a2871919afd82d7e04b09d` |
| `screenshots/G-low-1180x600.png` | `6068d0bc36ed1f2982435b4f49c75ce2b49ea1866d4adbd8fe6483b161be102c` |
| `screenshots/G-low-1500x640.png` | `058a0ea13b2fe06513bfa661e5f1a8299edb5a7f81b03243d65a78f568033862` |
| `screenshots/H-1180x820-1-loading.png` | `9e37b5dcd36393458cc52b5c62d844c08ea69ef24c3253793ef4bcc022799409` |
| `screenshots/H-1180x820-2-generic-error.png` | `d683009947899e4d7c2eef8ef6485087056905a344d8b82b75cc731fad4489c1` |
| `screenshots/H-1500-409-after-reload.png` | `e76cc513dfab1fdcdba9b994812c898ff11bf6868653abd706325eec20d0a074` |
| `screenshots/H-1500-409-stale.png` | `612780c47a0cee5c588a88a0b87ddaa4f46c3f614a58ebb085d27ae6572cc466` |
| `screenshots/H-1500-503.png` | `19d79ab01253a6898c368aa21d41eacfbd04a7125c307307da0e40e7e2619b3e` |
| `screenshots/H-1500x900-1-loading.png` | `572699cf3c424360679503e1bcf03217c22d1ca4153619902f795f8032f8f484` |
| `screenshots/H-1500x900-2-generic-error.png` | `83ebebbe530ad63a6639ee3eee2f88bb428352fd516ea5416766cf4c2e2fa76f` |
| `screenshots/H-390x844-1-loading.png` | `fb7bb57488a118460ba2d046b8dae1115c9b6014b3f3046f10f26d3329d9fad1` |
| `screenshots/H-390x844-2-generic-error.png` | `7ae8c492c7e2efb438f41dc8b9157839fad2e759429fafd4b35bd48dab5d53a9` |
| `screenshots/H-899x900-1-loading.png` | `57cab4ed5a979a6cfa6644124bb94ba30e57a19e656d8add9af40865bf267d56` |
| `screenshots/H-899x900-2-generic-error.png` | `f88214bd70ffdfff5c5e3e2b0b71e129f5900fd7a71388a9f4aa464b9096ed3a` |
| `screenshots/H-900x900-1-loading.png` | `a1099a6a818aaf4c9dfcbb341c58ec822f595ce45726824406d52b83c490fe98` |
| `screenshots/H-900x900-2-generic-error.png` | `3a3b1279a96a2ca62133eb0f049cb6bfcd1dc033e633dfdcadfdd01eeea26d2c` |
| `screenshots/H-901x900-1-loading.png` | `a5c6669890473e0baeb991d9d9b6d2496a0ce041089db6702f20129d27868d2e` |
| `screenshots/H-901x900-2-generic-error.png` | `daae6483ea76e6b93c28cce8527ca711a5ba32bd5a63641b8895998f40ae0c88` |
| `screenshots/I-1180-keyboard.png` | `31e5c678a8a7707560344b53834ace9ef3b58ea1afeef759732a338a17c84290` |
| `screenshots/J-1180x820-inspector-end.png` | `c7d3140bc097c3263d2da430d3788415a098fe9e59716b452ff9e1f6ed3eb8c4` |
| `screenshots/J-1500x900-inspector-end.png` | `ea8d7e2178975e8ed34f0423341ac0169480c780bcf99bf4e1f9379904eb838b` |
| `screenshots/J-901x900-inspector-end.png` | `8a69777d372e78befaa4761ce7a85b81851f8b0e7383a2aaa0958e6d2660aecf` |

## Recordings

| File | Bytes | SHA-256 |
| --- | --- | --- |
| `recordings/A-D1H-1180x820-grid-comfortable.webm` | 118823 | `ac4d2edef6036c232f88c506b574fe66bf2cd635e65a59821ee364de8cea3c12` |
| `recordings/B-independent-1180x820.webm` | 248826 | `92c736c6a5925a895fdd4c3520351029a1a71b27576825380fce2f72191610d8` |
| `recordings/C-D2-1180x820-pointer-grid-comfortable.webm` | 172917 | `c8ed7d81725faf9a5558c27ab3c20b27125ff52c97c57f5d29d9cfb0df6f021c` |
| `recordings/F-transitions.webm` | 575261 | `f5bc4ddee43735d28493439621d90328d11a6bd7367e8db2d8aaaa9fd2ff30e5` |
