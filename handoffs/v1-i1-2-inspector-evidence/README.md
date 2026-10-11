# V1-I1.2 — Graphite Inspector Evidence

Synthetic Registry v1 only. Chromium headless, device scale factor 1, Graphite dark theme. Generated from `inspector-matrix.json`.

- Baseline: `d6ed192dc3a66b9cef134716edee2fa7a1b79afb` (V1-I1.3.1)
- Captured (UTC): 2026-10-11T00:10:26Z
- Environment: Playwright 1.56.0, Chromium 141.0.7390.37, Python 3.13.16
- Data: Synthetic Registry v1 only: full (40 families; family-001 with 30 versions, 30 claims, 24 family evidence records), full2 (41, new revision), long / long2 (I1.3.1 regression), huge (31 versions -> 413), missing file (503)
- Result: **70 PASS / 0 FAIL / 2 BLOCKED / 3 NOT RUN**

`I-*` = Inspector scenarios (new). The other ids are the I1.3.1 regression scenarios, re-run unchanged on the I1.2 code.

Product files at capture (they match the committed files):

| File | SHA-256 |
| --- | --- |
| `toolvault/ui/registry.html` | `95e7490e2f78c4c533f1130b4b4b69533654bece33d308e83a207c113bb06a3a` |
| `toolvault/ui/registry.css` | `98f2555233cb032a59834f9617f49cb814f1b3558086764c20e43942be917e67` |
| `toolvault/ui/registry-app.js` | `64b810b08f62e2c9c500d50d73eaafaec411644184ba87f54cbd047af02f3714` |

## Observations

| Id | Area | Viewport | Input | Result | Evidence |
| --- | --- | --- | --- | --- | --- |
| I-A-1500x900-grid-comfortable | structure | 1500x900 | mouse | PASS | `I-1500x900-grid-comfortable-1-top.png` |
| I-A-1500x900-compact-dense | structure | 1500x900 | mouse | PASS | `I-1500x900-compact-dense-1-top.png` |
| I-A-1180x820-grid-comfortable | structure | 1180x820 | mouse | PASS | `I-1180x820-grid-comfortable-1-top.png` |
| I-A-1180x820-compact-dense | structure | 1180x820 | mouse | PASS | `I-1180x820-compact-dense-1-top.png` |
| I-A-901x900-grid-comfortable | structure | 901x900 | mouse | PASS | `I-901x900-grid-comfortable-1-top.png` |
| I-A-901x900-compact-dense | structure | 901x900 | mouse | PASS | `I-901x900-compact-dense-1-top.png` |
| I-A-900x900-grid-comfortable | structure | 900x900 | mouse | PASS | `I-900x900-grid-comfortable-1-top.png` |
| I-A-900x900-compact-dense | structure | 900x900 | mouse | PASS | `I-900x900-compact-dense-1-top.png` |
| I-A-899x900-grid-comfortable | structure | 899x900 | mouse | PASS | `I-899x900-grid-comfortable-1-top.png` |
| I-A-899x900-compact-dense | structure | 899x900 | mouse | PASS | `I-899x900-compact-dense-1-top.png` |
| I-A-390x844-grid-comfortable | structure | 390x844 | mouse | PASS | `I-390x844-grid-comfortable-1-top.png` |
| I-A-390x844-compact-dense | structure | 390x844 | mouse | PASS | `I-390x844-compact-dense-1-top.png` |
| I-B-1500x900 | bounded-lists | 1500x900 | mouse + keyboard | PASS | `I-1500x900-versions-toggle-opened.png`, `I-1500x900-claims-toggle-opened.png` |
| I-B-1180x820 | bounded-lists | 1180x820 | mouse + keyboard | PASS | `I-1180x820-versions-toggle-opened.png`, `I-1180x820-claims-toggle-opened.png`, `I-show-all-1180x820.webm` |
| I-B-901x900 | bounded-lists | 901x900 | mouse + keyboard | PASS | `I-901x900-versions-toggle-opened.png`, `I-901x900-claims-toggle-opened.png` |
| I-B-900x900 | bounded-lists | 900x900 | mouse + keyboard | PASS | `I-900x900-versions-toggle-opened.png`, `I-900x900-claims-toggle-opened.png` |
| I-B-899x900 | bounded-lists | 899x900 | mouse + keyboard | PASS | `I-899x900-versions-toggle-opened.png`, `I-899x900-claims-toggle-opened.png` |
| I-B-390x844 | bounded-lists | 390x844 | mouse + keyboard | PASS | `I-390x844-versions-toggle-opened.png`, `I-390x844-claims-toggle-opened.png`, `I-show-all-390x844.webm` |
| I-C-1500x900 | evidence | 1500x900 | keyboard | PASS | `I-1500x900-evidence-boundary.png`, `I-1500x900-inspector-end.png` |
| I-D-1500x900 | semantics | 1500x900 | mouse | PASS | `I-1500x900-verified-record.png`, `I-1500x900-unknown-empty.png` |
| I-E-1500x900 | states | 1500x900 | mouse | PASS | `I-1500x900-413.png`, `I-1500x900-409-stale.png`, `I-1500x900-409-after-reload.png`, `I-1500x900-503.png`, `I-1500x900-503-after-retry.png` |
| I-C-390x844 | evidence | 390x844 | keyboard | PASS | `I-390x844-evidence-boundary.png`, `I-390x844-inspector-end.png` |
| I-D-390x844 | semantics | 390x844 | mouse | PASS | `I-390x844-verified-record.png`, `I-390x844-unknown-empty.png` |
| I-E-390x844 | states | 390x844 | mouse | PASS | `I-390x844-413.png`, `I-390x844-409-stale.png`, `I-390x844-409-after-reload.png`, `I-390x844-503.png`, `I-390x844-503-after-retry.png` |
| I-F-resize-reading | resize | variable | resize | PASS | `I-resize-1500x900-before.png`, `I-resize-901x900-after.png`, `I-resize-900x900-after.png`, `I-resize-899x900-after.png`, `I-resize-390x844-after.png`, `I-resize-1180x820-after.png`, `I-resize-reading.webm` |
| I-G-1500x900 | keyboard | 1500x900 | keyboard | PASS | `I-1500x900-tab-end.png` |
| I-G-900x900 | keyboard | 900x900 | keyboard | PASS | `I-900x900-tab-end.png` |
| I-H-390x844 | back | 390x844 | mouse | PASS | `I-390x844-back-after-expand.png` |
| I-H-900x900 | back | 900x900 | mouse | PASS | `I-900x900-back-after-expand.png` |
| A-1500x900-grid-comfortable | D1H | 1500x900 | mouse | PASS | `A-1500x900-grid-comfortable-1-before-select.png`, `A-1500x900-grid-comfortable-2-after-select.png` |
| A-1500x900-compact-dense | D1H | 1500x900 | mouse | PASS | `A-1500x900-compact-dense-1-before-select.png`, `A-1500x900-compact-dense-2-after-select.png` |
| A-1180x820-grid-comfortable | D1H | 1180x820 | mouse | PASS | `A-1180x820-grid-comfortable-1-before-select.png`, `A-1180x820-grid-comfortable-2-after-select.png` |
| A-1180x820-compact-dense | D1H | 1180x820 | mouse | PASS | `A-1180x820-compact-dense-1-before-select.png`, `A-1180x820-compact-dense-2-after-select.png` |
| A-901x900-grid-comfortable | D1H | 901x900 | mouse | PASS | `A-901x900-grid-comfortable-1-before-select.png`, `A-901x900-grid-comfortable-2-after-select.png` |
| A-901x900-compact-dense | D1H | 901x900 | mouse | PASS | `A-901x900-compact-dense-1-before-select.png`, `A-901x900-compact-dense-2-after-select.png` |
| R-catalog-active | resize | 901→900→899 | pointer | PASS | `R-901x900-catalog-active-before.png`, `R-900x900-catalog-active-after.png`, `R-899x900-catalog-active-after.png`, `R-catalog-active-901-to-900.webm` |
| R-inspector-active | resize | 901→900 | keyboard focus + wheel | PASS | `R-901x900-inspector-active-before.png`, `R-900x900-inspector-active-after.png`, `R-inspector-active-901-to-900.webm` |
| F-transitions | transitions | variable | resize | PASS | `F-transition-900x900.png`, `F-transition-899x900.png`, `F-transition-901x900.png`, `F-transition-1180x820.png`, `F-transitions.webm` |
| K-forward-1500x900 | keyboard | 1500x900 | keyboard | PASS | `K-1500x900-forward-end.png` |
| K-backward-1500x900 | keyboard | 1500x900 | keyboard | PASS | `K-1500x900-backward-end.png` |
| K-forward-1180x820 | keyboard | 1180x820 | keyboard | PASS | `K-1180x820-forward-end.png`, `K-forward-1180x820.webm` |
| K-backward-1180x820 | keyboard | 1180x820 | keyboard | PASS | `K-1180x820-backward-end.png`, `K-backward-1180x820.webm` |
| K-forward-901x900 | keyboard | 901x900 | keyboard | PASS | `K-901x900-forward-end.png` |
| K-backward-901x900 | keyboard | 901x900 | keyboard | PASS | `K-901x900-backward-end.png` |
| K-forward-900x900 | keyboard | 900x900 | keyboard | PASS | `K-900x900-forward-end.png` |
| K-backward-900x900 | keyboard | 900x900 | keyboard | PASS | `K-900x900-backward-end.png` |
| K-forward-390x844 | keyboard | 390x844 | keyboard | PASS | `K-390x844-forward-end.png` |
| K-backward-390x844 | keyboard | 390x844 | keyboard | PASS | `K-390x844-backward-end.png` |
| B-1500x900 | independent | 1500x900 | mouse wheel | PASS | `B-1500x900-both-panes-scrolled.png` |
| C-1500x900-pointer-grid-comfortable | D2 | 1500x900 | pointer | PASS | `C-1500x900-pointer-grid-comfortable-after-load-next.png` |
| C-1500x900-enter-grid-comfortable | D2 | 1500x900 | enter | PASS | `C-1500x900-enter-grid-comfortable-after-load-next.png` |
| B-1180x820 | independent | 1180x820 | mouse wheel | PASS | `B-1180x820-both-panes-scrolled.png` |
| C-1180x820-pointer-grid-comfortable | D2 | 1180x820 | pointer | PASS | `C-1180x820-pointer-grid-comfortable-after-load-next.png` |
| C-1180x820-enter-grid-comfortable | D2 | 1180x820 | enter | PASS | `C-1180x820-enter-grid-comfortable-after-load-next.png` |
| B-901x900 | independent | 901x900 | mouse wheel | PASS | `B-901x900-both-panes-scrolled.png` |
| C-901x900-pointer-grid-comfortable | D2 | 901x900 | pointer | PASS | `C-901x900-pointer-grid-comfortable-after-load-next.png` |
| C-901x900-enter-grid-comfortable | D2 | 901x900 | enter | PASS | `C-901x900-enter-grid-comfortable-after-load-next.png` |
| D-evidence-pointer | evidence | 1500x900 | pointer | PASS | `D-1500x900-evidence-pointer.png` |
| D-evidence-enter | evidence | 1500x900 | enter | PASS | `D-1500x900-evidence-enter.png` |
| E-back-ordinary-390x844 | back | 390x844 | pointer/tap | PASS | `E-back-ordinary-390x844.png` |
| E-back-ordinary-900x900 | back | 900x900 | pointer/tap | PASS | `E-back-ordinary-900x900.png` |
| E-back-partial-390x844 | back | 390x844 | pointer/tap | PASS | `E-back-partial-390x844.png` |
| E-back-tall-390x240 | back | 390x240 | pointer/tap | PASS | `E-back-tall-390x240.png` |
| H-409-split | recovery | 1500x900 | mouse | PASS | `H-1500-409-stale.png`, `H-1500-409-after-reload.png` |
| H-503-split | recovery | 1500x900 | - | PASS | `H-1500-503.png` |
| G-low-1180x600 | fallback | 1180x600 | mouse | PASS | `G-low-1180x600.png` |
| G-low-1500x640 | fallback | 1500x640 | mouse | PASS | `G-low-1500x640.png` |
| J-1500x900 | containment | 1500x900 | - | PASS | `J-1500x900-inspector-end.png` |
| J-1180x820 | containment | 1180x820 | - | PASS | `J-1180x820-inspector-end.png` |
| J-901x900 | containment | 901x900 | - | PASS | `J-901x900-inspector-end.png` |
| X-swipe | limits | - | - | BLOCKED |  |
| X-screen-reader | limits | - | - | BLOCKED |  |
| X-real-zoom | limits | - | - | NOT RUN |  |
| X-browsers | limits | - | - | NOT RUN |  |
| X-live | limits | - | - | NOT RUN |  |

Full expected/measured values are in `inspector-matrix.json`.

## Recordings

| File | Bytes | SHA-256 |
| --- | --- | --- |
| `recordings/I-show-all-1180x820.webm` | 292565 | `e62546a9d9ad46e85464302d383d1fa3ac585a5204b7d448ee8e9cfc657806bf` |
| `recordings/I-show-all-390x844.webm` | 211153 | `912c1b9fb8d46b8b9cc48b512c8a4dfb14b727bc889889cc342d333675279b35` |
| `recordings/I-resize-reading.webm` | 672599 | `d410bb82915926624d136ce5fc65dce10dc33c8b40a9f8b91b4a922bb5e3eccc` |
| `recordings/R-catalog-active-901-to-900.webm` | 189360 | `48d521f8abd8f82edf59161fcb3370113c12bc5cdd1f0ae11316423412d1cef2` |
| `recordings/R-inspector-active-901-to-900.webm` | 194278 | `2c4c0e7066fdc30a7f6fbc43f392e60d72fc911cdfdf1c9e6e77ce0448c6101f` |
| `recordings/F-transitions.webm` | 605781 | `b2b6997545628cb7b6e72a3191a6e79f87794a4c6340af475995f2a1b1b96eca` |
| `recordings/K-forward-1180x820.webm` | 126825 | `65b258461c69464f4817a984a06d85a9ee7c2d79715bd3b36e3d434b0f286c11` |
| `recordings/K-backward-1180x820.webm` | 224972 | `635869d502e1071c5ab5df298e9552ffb270176d1ae9a8b6e3e0b138726753c4` |

## Screenshots

| File | SHA-256 |
| --- | --- |
| `screenshots/A-1180x820-compact-dense-1-before-select.png` | `76100bffcc1137e52c84fb5036eccbbcd7d496455558a66b213b14db424d0f89` |
| `screenshots/A-1180x820-compact-dense-2-after-select.png` | `9cac1b9ebeb062b21493310df709839c6ad16c5d2906c730615d09e9a287136c` |
| `screenshots/A-1180x820-grid-comfortable-1-before-select.png` | `cbe41adf38cbd344440066f40019afd769cfaf691c3305c3cdd4d4feac7db14b` |
| `screenshots/A-1180x820-grid-comfortable-2-after-select.png` | `ab99b584e4d42de1d42b88ff71c9c27a2812a8b532f360a12e944a91bb78d308` |
| `screenshots/A-1500x900-compact-dense-1-before-select.png` | `7de6e8707879f77c8e510b9859bcd0dd9e48233627764e33335afb8f781e03ab` |
| `screenshots/A-1500x900-compact-dense-2-after-select.png` | `e866fedb8df613ea49af18b05f2c4b2cb55121903d0227c55aceea3f4d476905` |
| `screenshots/A-1500x900-grid-comfortable-1-before-select.png` | `de15d7415afd324ad18fa202dc831b721a3f62b109269002c68cbe5e8aece2dd` |
| `screenshots/A-1500x900-grid-comfortable-2-after-select.png` | `c092aefa5983120e564a7d304c62fa4eb3fcda7752c73181f94cdb9ee31e322b` |
| `screenshots/A-901x900-compact-dense-1-before-select.png` | `1e72ab282a77acd5248241e5802fc9bcd9e53d34f0f16845e5dc4b97396e1814` |
| `screenshots/A-901x900-compact-dense-2-after-select.png` | `88284e6fc082766bfea5db1b1f065e26585f2a4030bd4f5037b830ffa0b91cea` |
| `screenshots/A-901x900-grid-comfortable-1-before-select.png` | `30cd56d5e886789eee4fb2c176c0c199172c1de03354289a1f00ed1d44aee35e` |
| `screenshots/A-901x900-grid-comfortable-2-after-select.png` | `0cd4c23467cf24fc24c387c1acf8ab987a0222674d557399c7417cca498e34a4` |
| `screenshots/B-1180x820-both-panes-scrolled.png` | `1aca8baa0c836f66ae3771da5ef99c2207949322442c7e77bfdd935de08bcd9c` |
| `screenshots/B-1500x900-both-panes-scrolled.png` | `ac31de9eae66febe49cec9189eda04684ccf04ea746655add20153950bdf7bad` |
| `screenshots/B-901x900-both-panes-scrolled.png` | `5f074a51adfeacfb2170600af67a5bbe71cb61952fa366a47ca0b3696b5c8670` |
| `screenshots/C-1180x820-enter-grid-comfortable-after-load-next.png` | `b9356b1b1b35ace7edcddb23b4f78e9d0e58397a772830bf1b278a19738edc94` |
| `screenshots/C-1180x820-pointer-grid-comfortable-after-load-next.png` | `1544ac691510c930b508a051ddb22451893c63d30c1f2bb411a910a5c4df8bc8` |
| `screenshots/C-1500x900-enter-grid-comfortable-after-load-next.png` | `31a3b0c0680ab850fdbb536ddda165580273f2e0ad9566d92bcd853863db1c6f` |
| `screenshots/C-1500x900-pointer-grid-comfortable-after-load-next.png` | `dbe0dfa47fa04965709fc9cce8b85e4ee1e431504bb0b302e0c010b05c57ac78` |
| `screenshots/C-901x900-enter-grid-comfortable-after-load-next.png` | `e15180be4e04f2748699954389cba4d425626444f610517980b615926f4f68d8` |
| `screenshots/C-901x900-pointer-grid-comfortable-after-load-next.png` | `4f6b9b620af8ea8bd0781dec0e7663a3f4b2f7d63a5e6bdce42c1ae6a72bb2dd` |
| `screenshots/D-1500x900-evidence-enter.png` | `78d05ad7ead1df1ba0a8e8e307395c302509eb968a7757fc77c4a865f68e9919` |
| `screenshots/D-1500x900-evidence-pointer.png` | `cbbe23ca2eee32dd9fd228bf370a2ae8bf724a8150c1a8a74aada3f6db29f2e1` |
| `screenshots/E-back-ordinary-390x844.png` | `7879e440f1b7741f1f24bd6ce1697303d990aa611ce0cb609117f2e616f84c04` |
| `screenshots/E-back-ordinary-900x900.png` | `fee93c77f443fddc14e97cd2f7bbdefa091365517b0939edd3be077846a3ffdc` |
| `screenshots/E-back-partial-390x844.png` | `76f2b458b8ecb38d483de5e829a9ca0f43f49d0c4550f59b20cfcc8d2466813e` |
| `screenshots/E-back-tall-390x240.png` | `cccdcd985bd842fe02fafa2d36fef565f05363c88dbf1f709838d36b366f2442` |
| `screenshots/F-transition-1180x600.png` | `e0072d4c3428420523d0f83ab9b63abd072b50ea0c190e2955296859151aa361` |
| `screenshots/F-transition-1180x820.png` | `28b4c73723b004d2699d7636604200babadb261a0db896f61a38ccea6830b34c` |
| `screenshots/F-transition-1500x900.png` | `90d07219152dfe122cd96ab1af81a151b4571ef9c1730745727debebfe29fbe0` |
| `screenshots/F-transition-899x900.png` | `d14cbd1a3c46999008af205b70afc83097bb50dd9880efd85fc6c3f4dc41da66` |
| `screenshots/F-transition-900x900.png` | `2ef88dd33597272600ab2a567b0562c4e03a2266c990f263b5d012733ca6dfb7` |
| `screenshots/F-transition-901x900.png` | `a5b7acd2cd351cef876019283a1759cafe1b5fc95ec03f332555932347c6833b` |
| `screenshots/G-low-1180x600.png` | `6068d0bc36ed1f2982435b4f49c75ce2b49ea1866d4adbd8fe6483b161be102c` |
| `screenshots/G-low-1500x640.png` | `058a0ea13b2fe06513bfa661e5f1a8299edb5a7f81b03243d65a78f568033862` |
| `screenshots/H-1500-409-after-reload.png` | `7492764e8713ea5d82dfc816a3a830489b2be72802cbe7dff93e69848be5407b` |
| `screenshots/H-1500-409-stale.png` | `429721110456f840bec252752c6f90a9b96025a0e97d9b6d50c920f40c9d0070` |
| `screenshots/H-1500-503.png` | `7d8d89bd42d0a4e30a654b56ffb6b8676e49b0a026062b09c27868419d61d711` |
| `screenshots/I-1180x820-claims-toggle-opened.png` | `ddd0b781e6518625b24cb217d9b5e3213c882d4d42ea9b3ea10274cde22bb27f` |
| `screenshots/I-1180x820-compact-dense-1-top.png` | `0bc6eced280cc28f39421c0d5035dd25d1d94a43f60aa4bf08a0551f08681d33` |
| `screenshots/I-1180x820-grid-comfortable-1-top.png` | `e6bfe2bac9c633115f806500c68a4ceb229a7b5e444a37d9ca1b14d57f92ba74` |
| `screenshots/I-1180x820-versions-toggle-opened.png` | `7b8b4ca6db680ed0847b951bf74e5bdd131b5a79d65ca62277067fee34b22188` |
| `screenshots/I-1500x900-409-after-reload.png` | `9b8bb8ed124a287065027c30b230636aec6f7f50bfb5ecc50d9f69ff5e06ae66` |
| `screenshots/I-1500x900-409-stale.png` | `1f1997b5cb335f3a1701024310706005c890f3b5110779242a215a5630b5bace` |
| `screenshots/I-1500x900-413.png` | `472930334ef1dd6a335d3d5da676beb9f31e8fb9a5bf049769f613e587d7cac4` |
| `screenshots/I-1500x900-503-after-retry.png` | `df6a800f2fd47a9f8c7aea78e0f90ab1d7251f4b25c845c28b04492a457c9de3` |
| `screenshots/I-1500x900-503.png` | `d2f136c9ac190877d7bb90b69be859fe3751562d245200be9ed4237250fa6718` |
| `screenshots/I-1500x900-claims-toggle-opened.png` | `1f3d59f85dbd6750d24c073b7b3bca3f0a2637bbf47e7b0ef85aae93f6d752fb` |
| `screenshots/I-1500x900-compact-dense-1-top.png` | `a457b57f6c0e889f6e4f65338a635fd66b9b317a08c53e03654ff151d195d781` |
| `screenshots/I-1500x900-evidence-boundary.png` | `7613d873695b00970a6880785fd01f473e0758e09bfcdb747e2d120900387f07` |
| `screenshots/I-1500x900-grid-comfortable-1-top.png` | `7b00f332209787e9957532d2ac0ffdfb3a91df009c2fcd7f18810f1d6327e4d3` |
| `screenshots/I-1500x900-inspector-end.png` | `9d485370d450df62ccc6bd6f7a0e851c9a970ea04bac06b4d9ed34a5eff04005` |
| `screenshots/I-1500x900-tab-end.png` | `61bc03ff23964e1e8a8cbb84402aa83d51215fe7ad8dd5dce13ca98a36e16aa5` |
| `screenshots/I-1500x900-unknown-empty.png` | `15162aa614b1486cfded004c413e1033982646fd0e7df87e7b8a11116d053435` |
| `screenshots/I-1500x900-verified-record.png` | `7b00f332209787e9957532d2ac0ffdfb3a91df009c2fcd7f18810f1d6327e4d3` |
| `screenshots/I-1500x900-versions-toggle-opened.png` | `261f7dc783572914399bcc62e2d9efc33605f430ae35a5ae892bb52bb8b8f9bf` |
| `screenshots/I-390x844-409-after-reload.png` | `a7c5b0850ea54fdc5d8c83aaae872106fe1ab7ce3c0d9b137ef0586661e43f65` |
| `screenshots/I-390x844-409-stale.png` | `0fedfdf59638757b99f325a49ddc602f0e5a5ee29489d533f210399b76f2568c` |
| `screenshots/I-390x844-413.png` | `52e02df3bc70ec3db0f177ecac35df290ef80ace05f422f8380c8898deee7fad` |
| `screenshots/I-390x844-503-after-retry.png` | `e4e0636c8478339dadea99d1a4312f755098f773507151025bc13ee3ebd171aa` |
| `screenshots/I-390x844-503.png` | `9eb5137eb146143751b6c20007961193cb6a330ce9bcf847c869087d4be3d40d` |
| `screenshots/I-390x844-back-after-expand.png` | `fd244e43153a94f22aace86b9e48bb52b4615772d21b6c39574df2f68ddf8658` |
| `screenshots/I-390x844-claims-toggle-opened.png` | `7ac382ab25967edabf58dbcd4cb61b398bd353c0585f6046b11fac0c616f1e01` |
| `screenshots/I-390x844-compact-dense-1-top.png` | `f4738c2ac01e801ffbe442d6fc929e6030c150cb365bce886b0f46154d868451` |
| `screenshots/I-390x844-evidence-boundary.png` | `2900ba5a8e8706c1ac573d03aa9b40e0e9a38cb6e2b1d4e0e0f12d3f6a1aa39d` |
| `screenshots/I-390x844-grid-comfortable-1-top.png` | `96c1355c2687a353a273e14a2467695b640c1fc9b6e0748308afe3b1d8cd2777` |
| `screenshots/I-390x844-inspector-end.png` | `517ccb10657584157d7f86e45984aa2f85841285cb07d8453ff72453b3f65f8f` |
| `screenshots/I-390x844-unknown-empty.png` | `5933c690bfcc0965e843342b832c43082aeb0c8de5f0e316056178e8fcd8f844` |
| `screenshots/I-390x844-verified-record.png` | `96c1355c2687a353a273e14a2467695b640c1fc9b6e0748308afe3b1d8cd2777` |
| `screenshots/I-390x844-versions-toggle-opened.png` | `699d8f1c06f53cab879350a249738eca6997ac31e3e80dcb122522c73d682048` |
| `screenshots/I-899x900-claims-toggle-opened.png` | `392eb78d29485c8fc188832581fa7492b9b07c757cc3f596e4018b13fd12d50f` |
| `screenshots/I-899x900-compact-dense-1-top.png` | `275b77cdf1060a5b417a67a80d81d1241f7fb5d4ea08fb0b5d0e81b76f24529d` |
| `screenshots/I-899x900-grid-comfortable-1-top.png` | `fb2781e09723dd257192f103cc256f37cd12ea854dee69a30debe09063654f8a` |
| `screenshots/I-899x900-versions-toggle-opened.png` | `b779a36050c0b3327a0dcb2a84c31aad947023373516771f8bd4527e4c3171b5` |
| `screenshots/I-900x900-back-after-expand.png` | `48d8a272771ce58155edc515ee4a666fc5eeedc508239ba44b469a515b732ac8` |
| `screenshots/I-900x900-claims-toggle-opened.png` | `b94cd8658997bb78d1be87e64120916717be5c557e17dd381762cf8f770fddf0` |
| `screenshots/I-900x900-compact-dense-1-top.png` | `1e64be976291024f9db9111da157b18ccdc871f40b612f93da19ef6392b3be98` |
| `screenshots/I-900x900-grid-comfortable-1-top.png` | `da609b3f867feb420fce5ea0d88cdffb5042274c328c2b61e2ba8d408936b67b` |
| `screenshots/I-900x900-tab-end.png` | `7fabcc43e41545ea32a00a943eb5f3d4daa92b5d0ac99ee49b35b08e9722feb9` |
| `screenshots/I-900x900-versions-toggle-opened.png` | `c7586dd2cde6dc713de8529742a9977670255bb17dea633e6136bf8230791aa6` |
| `screenshots/I-901x900-claims-toggle-opened.png` | `7f07d5c90baa425c426b9ebffb174376d6f88f06d3ac6addd78707c3eca8b1d5` |
| `screenshots/I-901x900-compact-dense-1-top.png` | `327f8b0f96efa8bd998390b5b607d271ab3f13d1c3d5094b47a7806abb3a9061` |
| `screenshots/I-901x900-grid-comfortable-1-top.png` | `8107912985b982c795cbd0df282fe390ad315b716e4bfc491aa925d1e498d2b0` |
| `screenshots/I-901x900-versions-toggle-opened.png` | `ca507339bb5ba25219c4d937f4353b6b601b8099c6b8dff0cb09a25bbcbaffac` |
| `screenshots/I-resize-1180x820-after.png` | `76baa1d9dda2970e065c55fb8d2b48b3317179b0634feecb769a543135c8dda4` |
| `screenshots/I-resize-1500x900-before.png` | `6cafa89add9458bd354a037205b40b9c05e82327c7a0946ce4e6a950b7566bc9` |
| `screenshots/I-resize-390x844-after.png` | `dd697a5ba34342bf5092bd35edd73d103fc39dbe09eab8f59427f8e4a2e34ae8` |
| `screenshots/I-resize-899x900-after.png` | `d002019a59ab2c1fa1595493de91b9cf9ff642386b6e15b52fe590e75d94dec0` |
| `screenshots/I-resize-900x900-after.png` | `fc80d7e1168abecde2d7202d670b33de02c432b06a61e76dd80a22859d41693e` |
| `screenshots/I-resize-901x900-after.png` | `bd69e7e54d45f4754c72143cd2fce82e3e1de0b39e249cf11f659f1c1914f8a5` |
| `screenshots/J-1180x820-inspector-end.png` | `aebdc46a9ddb988d8b53e3d3def836b384d10e065cc521bec558c7ae9f77b148` |
| `screenshots/J-1500x900-inspector-end.png` | `4af3f141d09b5f04b5006f9698e35a8f1d8455162d57bcd79b7dd6e3b22fae42` |
| `screenshots/J-901x900-inspector-end.png` | `e2ab97f7f38b23065fa878c6a1c3a56c2d5173ebc223c467e0045e00e81b28fc` |
| `screenshots/K-1180x820-backward-end.png` | `06cad95116497b499417e6c01f9278476b080cccc34d752525a3b7806b15596f` |
| `screenshots/K-1180x820-forward-end.png` | `7fb6361c667d9d2179e3bf5ce53a58363675011da3481bb5466bf1e4056e6798` |
| `screenshots/K-1500x900-backward-end.png` | `3ab65f240afe1947342b16a978c90212986a6458859b4359b49bfeae70f96a7f` |
| `screenshots/K-1500x900-forward-end.png` | `142ccd72d19ed6058f3cef9f5e503e45f3623d5909cc1081c3861e5d99363657` |
| `screenshots/K-390x844-backward-end.png` | `6a29d4da6ac9e8dae663b1ab89702ca6fc661b3234238a1449832f9b26149d17` |
| `screenshots/K-390x844-forward-end.png` | `3ca77406de5773eaacfdcab799209f23e164a050ea7c19ecfa86002ec7d52f96` |
| `screenshots/K-900x900-backward-end.png` | `a2d5ae72b3dc13930964cf5e891a60d7d6eb80e5a317f62e44e847673456553c` |
| `screenshots/K-900x900-forward-end.png` | `5f3b486a694067d04dff410fb3dd54b74984ce3003aab4b371f22eb2212e599a` |
| `screenshots/K-901x900-backward-end.png` | `42155e2cee1f42df327e7e5646b6b7b22e43151af3bbde3508a45be9e7d4814f` |
| `screenshots/K-901x900-forward-end.png` | `df9c6db22d6939e538dc92f16c89dae40c14a90b83a6c8ae06bd61707723f199` |
| `screenshots/R-899x900-catalog-active-after.png` | `d14cbd1a3c46999008af205b70afc83097bb50dd9880efd85fc6c3f4dc41da66` |
| `screenshots/R-900x900-catalog-active-after.png` | `2ef88dd33597272600ab2a567b0562c4e03a2266c990f263b5d012733ca6dfb7` |
| `screenshots/R-900x900-inspector-active-after.png` | `0551bd49f25e10532f3e9596426fd30977ec545b46d7e6e98d3f4a696a1c7ce8` |
| `screenshots/R-901x900-catalog-active-before.png` | `77700f0010f5028aa5ae61203ac0f3e7ccce64ff0aa15e153653affe3a4b0119` |
| `screenshots/R-901x900-inspector-active-before.png` | `09096a5102680fcfce324691679a91970537e4c5e709e3d5b79cae1248e028b7` |

## Reproduce

```
PYTHONDONTWRITEBYTECODE=1 python3 handoffs/v1-i1-2-inspector-evidence/capture_v1_i1_2.py
```
