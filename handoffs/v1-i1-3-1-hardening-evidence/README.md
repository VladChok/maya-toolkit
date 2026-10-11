# V1-I1.3.1 — Resize & Keyboard Hardening Evidence

Synthetic Registry v1 only. Chromium headless, device scale factor 1, Graphite dark theme. Generated from `hardening-matrix.json`.

- Baseline: `7b5d94d73268c1f411605694866b853e41239b7a`
- Baseline A1.3-02 measurement: 901x900 -> 900x900; selected card top **-204 px**, card height 821 px
- Captured (UTC): 2026-10-10T23:24:08Z
- Environment: Playwright 1.56.0, Chromium 141.0.7390.37, Python 3.13.16
- Result: **41 PASS / 0 FAIL / 2 BLOCKED / 3 NOT RUN**

The capture ran on the working tree whose product files have these hashes (they match the committed files):

| File | SHA-256 |
| --- | --- |
| `toolvault/ui/registry.html` | `95e7490e2f78c4c533f1130b4b4b69533654bece33d308e83a207c113bb06a3a` |
| `toolvault/ui/registry.css` | `7f364d57fa4ffedfe8c32f93c4605a1fb36bf032aca47bd9baab0027e90df850` |
| `toolvault/ui/registry-app.js` | `bd8de2580a711e29f093010c5b7b51c4686a43e6c8553498a3aa699ede776914` |

## Observations

| Id | Area | Viewport | Input | Result | Evidence |
| --- | --- | --- | --- | --- | --- |
| A-1500x900-grid-comfortable | D1H | 1500x900 | mouse | PASS | `A-1500x900-grid-comfortable-1-before-select.png`, `A-1500x900-grid-comfortable-2-after-select.png` |
| A-1180x820-grid-comfortable | D1H | 1180x820 | mouse | PASS | `A-1180x820-grid-comfortable-1-before-select.png`, `A-1180x820-grid-comfortable-2-after-select.png` |
| A-901x900-grid-comfortable | D1H | 901x900 | mouse | PASS | `A-901x900-grid-comfortable-1-before-select.png`, `A-901x900-grid-comfortable-2-after-select.png` |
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
| K-forward-390x844 | keyboard | 390x844 | keyboard | PASS | `K-390x844-forward-end.png`, `K-forward-390x844.webm` |
| K-backward-390x844 | keyboard | 390x844 | keyboard | PASS | `K-390x844-backward-end.png`, `K-backward-390x844.webm` |
| B-1500x900 | independent | 1500x900 | mouse wheel | PASS | `B-1500x900-both-panes-scrolled.png` |
| B-1180x820 | independent | 1180x820 | mouse wheel | PASS | `B-1180x820-both-panes-scrolled.png`, `B-independent-1180x820.webm` |
| B-901x900 | independent | 901x900 | mouse wheel | PASS | `B-901x900-both-panes-scrolled.png` |
| C-1500x900-pointer-grid-comfortable | D2 | 1500x900 | pointer | PASS | `C-1500x900-pointer-grid-comfortable-after-load-next.png` |
| C-1500x900-enter-grid-comfortable | D2 | 1500x900 | enter | PASS | `C-1500x900-enter-grid-comfortable-after-load-next.png` |
| C-1500x900-pointer-compact-dense | D2 | 1500x900 | pointer | PASS | `C-1500x900-pointer-compact-dense-after-load-next.png` |
| C-1180x820-pointer-grid-comfortable | D2 | 1180x820 | pointer | PASS | `C-1180x820-pointer-grid-comfortable-after-load-next.png`, `C-D2-1180x820-pointer-grid-comfortable.webm` |
| C-1180x820-enter-grid-comfortable | D2 | 1180x820 | enter | PASS | `C-1180x820-enter-grid-comfortable-after-load-next.png` |
| C-1180x820-pointer-compact-dense | D2 | 1180x820 | pointer | PASS | `C-1180x820-pointer-compact-dense-after-load-next.png` |
| C-901x900-pointer-grid-comfortable | D2 | 901x900 | pointer | PASS | `C-901x900-pointer-grid-comfortable-after-load-next.png` |
| C-901x900-enter-grid-comfortable | D2 | 901x900 | enter | PASS | `C-901x900-enter-grid-comfortable-after-load-next.png` |
| C-901x900-pointer-compact-dense | D2 | 901x900 | pointer | PASS | `C-901x900-pointer-compact-dense-after-load-next.png` |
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

Full expected/measured values (bounds, scroll offsets, active element, selected family, direction) are in `hardening-matrix.json`.

## Recordings

| File | Bytes | SHA-256 |
| --- | --- | --- |
| `recordings/R-catalog-active-901-to-900.webm` | 203938 | `7a2e9d0bce372b841d4dadc9eeaa0498c6fc95f965dae45a54d4e7da6d5e5ea1` |
| `recordings/R-inspector-active-901-to-900.webm` | 183495 | `27edfc05c1bcc50259b6d820f5f2fc77ce85bc6c2bba43d71970997642978cac` |
| `recordings/F-transitions.webm` | 629655 | `16233088bbe9c02e144a9b06453948237b97a2630aca6aa24b1d04471a2e2cff` |
| `recordings/K-forward-1180x820.webm` | 128057 | `5b8cd3059a39ab6eae78b9c7ca76ecfce14c8415adf653ba295ca2533afda067` |
| `recordings/K-backward-1180x820.webm` | 220454 | `6090d80d56fbb56e5985fc39e519389cbdce2f2a229c37e2025ff30eafaff2e0` |
| `recordings/K-forward-390x844.webm` | 74414 | `2579ed38d02a8ac58a3805f6dfda7ed0254d3c20ad43dc7a7e707eed2670238b` |
| `recordings/K-backward-390x844.webm` | 169464 | `077b8ef1ccdc29e98f1d209f96893c2ace27514d7c4bd9ae42cf209830afcddb` |
| `recordings/B-independent-1180x820.webm` | 247634 | `31f86e228b9f237e2e40476f0cf651b553e74998e7103e653133405118dee0a2` |
| `recordings/C-D2-1180x820-pointer-grid-comfortable.webm` | 181306 | `5c5d3d2681abdeb1be240b46f75ba9239d2f0a38e6c7c346901cb153decac2cc` |

## Screenshots

| File | SHA-256 |
| --- | --- |
| `screenshots/A-1180x820-grid-comfortable-1-before-select.png` | `4cb88f7026c23961955dab718182288f0e1107e41d8ddbc268afea933832920b` |
| `screenshots/A-1180x820-grid-comfortable-2-after-select.png` | `57b7a6511f1d5d3bb1399459ab96a26d8095c8119e1b53c25f8f566321db3463` |
| `screenshots/A-1500x900-grid-comfortable-1-before-select.png` | `319a48157dedfdb491b75487668b8835f153d18b7dbc52e2a9f8c23266b9e584` |
| `screenshots/A-1500x900-grid-comfortable-2-after-select.png` | `87b7de9946972760f7966ade72b7883b8727e65558cac2d34c443f15c5979be3` |
| `screenshots/A-901x900-grid-comfortable-1-before-select.png` | `30cd56d5e886789eee4fb2c176c0c199172c1de03354289a1f00ed1d44aee35e` |
| `screenshots/A-901x900-grid-comfortable-2-after-select.png` | `cfc4f1f8829f016ae6ea266c7800aea6e13118037ae41dda3dbc2a175f942abd` |
| `screenshots/B-1180x820-both-panes-scrolled.png` | `9706c99e5f3ea7c15a4e4dbc3dc01fda3da3dde9eef5a7e8332afbc0a6ad16d4` |
| `screenshots/B-1500x900-both-panes-scrolled.png` | `45fb5dc9e8f94c4cfd9aa4c75784ec832d5239771976fcd9a04a620c5b828d5a` |
| `screenshots/B-901x900-both-panes-scrolled.png` | `1bbd528ce5fa35b61f7d5cdc457e148e97ce3d066fc0fcf94274be550f88e67a` |
| `screenshots/C-1180x820-enter-grid-comfortable-after-load-next.png` | `c43bc6f1928dd3374b53f620bf9986bc646f54db7865b76f8536ca7aae325f98` |
| `screenshots/C-1180x820-pointer-compact-dense-after-load-next.png` | `90367eef35b86e11350a82a41f537e805e1c5b35f9e6cc9b62617a587f0a9360` |
| `screenshots/C-1180x820-pointer-grid-comfortable-after-load-next.png` | `6d1ef618c126619594217eae76dfd292d727e12536335680cee1b3370cac5d06` |
| `screenshots/C-1500x900-enter-grid-comfortable-after-load-next.png` | `561f8b47ee8a06aa7cd30b63034caa5d0f756f763a233668bb826727254ca477` |
| `screenshots/C-1500x900-pointer-compact-dense-after-load-next.png` | `75809dc3397102dfe3a28ce380fd19a5aa241816f3afbc5e4bba3933098c812d` |
| `screenshots/C-1500x900-pointer-grid-comfortable-after-load-next.png` | `b5005cf84c1a07086399340c91b9971117400c2c70897ed1735473fa53726519` |
| `screenshots/C-901x900-enter-grid-comfortable-after-load-next.png` | `92cc401c5d8b172574bf538b9bfb823029481f38e7066df19baf5f64c0b4bd41` |
| `screenshots/C-901x900-pointer-compact-dense-after-load-next.png` | `f7aacec5d72c3f284b3316de574f681ab24aa64a06b403393d5eb5fae15d6fb0` |
| `screenshots/C-901x900-pointer-grid-comfortable-after-load-next.png` | `2c8a4ba87c057755ae1d994114a143f277b0a96276efb44195001955b71a0253` |
| `screenshots/D-1500x900-evidence-enter.png` | `96e906bf8fd98dd9dc1c358e46cdc81970d23d66b56df045af89db26f2f7b0aa` |
| `screenshots/D-1500x900-evidence-pointer.png` | `93ef2560a27818761d79b413a9815c50f3bba78a8aa7d770e4c58899b73479e0` |
| `screenshots/E-back-ordinary-390x844.png` | `0c1118754c0bb33fa17da664a984791e12d15ca5e061fe4c7dd5273768cbef85` |
| `screenshots/E-back-ordinary-900x900.png` | `fee93c77f443fddc14e97cd2f7bbdefa091365517b0939edd3be077846a3ffdc` |
| `screenshots/E-back-partial-390x844.png` | `fe08d3cda6cb82491eb0905c27751237935a28bf46687fb1dba9efba393b6504` |
| `screenshots/E-back-tall-390x240.png` | `d52703004036df30179055cb4cc81a4a5cbf7117230c28c187c81fa13484aa72` |
| `screenshots/F-transition-1180x600.png` | `e0072d4c3428420523d0f83ab9b63abd072b50ea0c190e2955296859151aa361` |
| `screenshots/F-transition-1180x820.png` | `98a7209f6787de328497cf133b61a69eeab358e57b27427ebab0d1e98d95a4e2` |
| `screenshots/F-transition-1500x900.png` | `62a95c64a3b9f19a26354724c8c5b29c72b6f9e0bea71906d30c4f8f5a9565fd` |
| `screenshots/F-transition-899x900.png` | `d14cbd1a3c46999008af205b70afc83097bb50dd9880efd85fc6c3f4dc41da66` |
| `screenshots/F-transition-900x900.png` | `2ef88dd33597272600ab2a567b0562c4e03a2266c990f263b5d012733ca6dfb7` |
| `screenshots/F-transition-901x900.png` | `dd75eda12525ebd2b811ecedc57e4e5a162bb1b192a2871919afd82d7e04b09d` |
| `screenshots/G-low-1180x600.png` | `6068d0bc36ed1f2982435b4f49c75ce2b49ea1866d4adbd8fe6483b161be102c` |
| `screenshots/G-low-1500x640.png` | `058a0ea13b2fe06513bfa661e5f1a8299edb5a7f81b03243d65a78f568033862` |
| `screenshots/H-1500-409-after-reload.png` | `8ea8c3db2c4d82a6519fca867d4a36fd3301ce43fa40d1e80da4e913845e1f43` |
| `screenshots/H-1500-409-stale.png` | `612780c47a0cee5c588a88a0b87ddaa4f46c3f614a58ebb085d27ae6572cc466` |
| `screenshots/H-1500-503.png` | `19d79ab01253a6898c368aa21d41eacfbd04a7125c307307da0e40e7e2619b3e` |
| `screenshots/J-1180x820-inspector-end.png` | `289235cf59e6490da78c88e9c80073e25188432290ec3b25e14ebe966bf3ddb4` |
| `screenshots/J-1500x900-inspector-end.png` | `4d2525e5b90e91843734adadc1e3ee78e238973e2c6ef4da119f833aadd2c384` |
| `screenshots/J-901x900-inspector-end.png` | `8a69777d372e78befaa4761ce7a85b81851f8b0e7383a2aaa0958e6d2660aecf` |
| `screenshots/K-1180x820-backward-end.png` | `275245f0a6bdf4b723b9d22cdd70ce72617021b81b8183d9e3d42130208b5176` |
| `screenshots/K-1180x820-forward-end.png` | `15573fa622d1a62e416ec117db6a88d8d199fdb452b60875f25521ba9faaf787` |
| `screenshots/K-1500x900-backward-end.png` | `c8377cd9c26a76b1ab345d85818fd790a0c1c6d1c3c6177c43f90b9ff7ac6b6f` |
| `screenshots/K-1500x900-forward-end.png` | `899c68b571ec7a27cb3b77eefcc653205e0f251fb4c0d0fac894dba481971cd6` |
| `screenshots/K-390x844-backward-end.png` | `5004280821d138d01acc43fe8d10307759c091cde149f565c21ca646b94a1839` |
| `screenshots/K-390x844-forward-end.png` | `62001180a8fd4726971c55b391fc00892ca88b177d35fe1dfb7f81d7a49fd9d9` |
| `screenshots/K-900x900-backward-end.png` | `922bbdc9a3f284775066ad65d8b34f622d1d8f04d36e23df2ad4ff9fed1e3fec` |
| `screenshots/K-900x900-forward-end.png` | `7145977d10dbe41e2c0260a695584db62004a86d4018ffcfe4d853b94e2ad813` |
| `screenshots/K-901x900-backward-end.png` | `b4886eabd381f38421f5a13a705c9d6186291436536b9d3c9a085b4badf98c97` |
| `screenshots/K-901x900-forward-end.png` | `898777166f8179f519bf3a3f0b86598fa46679d8816f9213143aec98918c594a` |
| `screenshots/R-899x900-catalog-active-after.png` | `d14cbd1a3c46999008af205b70afc83097bb50dd9880efd85fc6c3f4dc41da66` |
| `screenshots/R-900x900-catalog-active-after.png` | `2ef88dd33597272600ab2a567b0562c4e03a2266c990f263b5d012733ca6dfb7` |
| `screenshots/R-900x900-inspector-active-after.png` | `ef472d6eb3956a6c9389c13f2cde71ad66d2023435ffa3e06794181884d4dad2` |
| `screenshots/R-901x900-catalog-active-before.png` | `f7dc8e5cb6ac7c66395b2c7074cd07b1cf4b5ccb0278c2ffcf68c37418c166db` |
| `screenshots/R-901x900-inspector-active-before.png` | `8ab81b8afcb466d4013f20ba340c24ec4ad79215e47784d93d6367e85b705c27` |

## Reproduce

```
PYTHONDONTWRITEBYTECODE=1 python handoffs/v1-i1-3-1-hardening-evidence/capture_v1_i1_3_1.py
```
