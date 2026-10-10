# TOOLVAULT V1-D2.E1 — Browser Evidence

**Type:** evidence only, TAKE=0. Nothing in the prototype or product was changed or fixed.
**Source:** `d437ea71ff50130defd9de23f0d6cdfe21f19850` · `handoffs/v1-d2-visual-prototype/standalone.html`
**Source file SHA-256:** `f00789847040e70f5416a1bcbd911b5f119ae47d8b46d8fb81c6a3c2909c1798` (identical before and after the run: True)
**Captured:** 2026-10-10T18:47:46Z
**Status:** SOURCE PREPARED → **BROWSER TESTED (Chromium, synthetic data)** ≠ VISUALLY ACCEPTED. Visual acceptance is Friday's decision.

| Group | PASS | FAIL | BLOCKED | NOT RUN |
| --- | --- | --- | --- | --- |
| screens | 84 | 0 | 0 | 0 |
| geometry | 42 | 0 | 0 | 0 |
| interaction | 21 | 4 | 0 | 0 |
| limits | 0 | 0 | 2 | 3 |
| **Total** | **147** | **4** | **2** | **3** |
| supplementary (separate) | 3 | 0 | 0 | 0 |

The FAILs and limits are in [`visual-report.md`](visual-report.md). Every check is in [`visual-matrix.json`](visual-matrix.json), with ID, scenario, viewport, input, expected, actual, result, evidence and measurements.

## Contents

| Path | What |
| --- | --- |
| `visual-report.md` | Results by area, confirmed defects, observations, limits |
| `visual-matrix.json` | All checks and their measurements; SHA-256 of every PNG and WebM |
| `capture.py` | The script that produced everything here |
| `screenshots/` | 163 PNGs from Chromium, viewport size, device scale 1 |
| `recordings/` | 7 WebM videos of the dynamic scenarios |

## Environment and method

- Chromium **141.0.7390.37** (headless) via Playwright **1.56.0**, Python 3.13.16, Linux 6.18.44-fc-v114, device scale factor 1.
- The page loads from the **file:// URL** of the unchanged `standalone.html`. There is no server and no network; recorded requests show the page fetched nothing else.
- The prototype sets `color-scheme: dark` only.
- Viewports: 1500x900, 1180x820, 901x900, 900x900, 899x900, 390x844. Low windows for document scroll: 1180x600, 1500x640.
- 390×844 uses touch emulation for taps; scrolling is wheel or programmatic. Actions are slowed by 120 ms so the videos can be followed.
- Screens are opened through the prototype's own controls and its documented query entry points (`?view=…`, `&mode=compact`, `&density=dense`, `&tool=N`). The Review state selector drives the loading, empty, error, 409, 503, 413 and UNKNOWN scenarios.
- **Supplementary S07X:** the prototype fixture has no long version labels or claims. For S07X only, the harness changed the in-memory copy of the synthetic data in the running page; the file was not modified. S07X is counted separately and is not part of the prototype's evidence.
- Some first-run errors were in the harness, not the prototype, and were fixed before the final run (details in the report). The prototype was never changed.

## Reproduce

```
git checkout review/toolvault-v1-d2-e1-browser-evidence
PYTHONDONTWRITEBYTECODE=1 python3 handoffs/v1-d2-e1-browser-evidence/capture.py
```

Requires Playwright with Chromium. The script rewrites `screenshots/`, `recordings/` and `visual-matrix.json`. Video bytes differ between runs.

## SHA-256 of the screenshots

| File | SHA-256 |
| --- | --- |
| `screenshots/I01-1500x900-1-home.png` | `e536a65eee45f01b1a96d2bd9a917f0ab071b9d3569d0951177fa7dace04969e` |
| `screenshots/I01-1500x900-2-category-before-select.png` | `0c685c857c12abe7be2322a6a51909fd9f4e8ee6cef18aff1fa6849f735b6d68` |
| `screenshots/I01-1500x900-3-inspector.png` | `72521f831b687057b24addd239b279fec3089f03b95057428fc4bcb5a1e3c9f2` |
| `screenshots/I01-1500x900-4-deep-in-inspector.png` | `8e614f5e545ae3e437ea33bdf1c15a576d788ce006be1f60ec5d2e91fddda16a` |
| `screenshots/I01-1500x900-5-after-back.png` | `ff59ae25a9d866cd2e3e7a009639a708f8bb32e1cf2ab9aeb3c722cda348d428` |
| `screenshots/I01-390x844-1-home.png` | `d334657a1956100fa85bfdc452079d0118ce91b6255ce8770fec7c703facb188` |
| `screenshots/I01-390x844-2-category-before-select.png` | `81f2173b071ce47ee989b2c68f8c18372dcb6070d66c1de60e93d9d823c9849f` |
| `screenshots/I01-390x844-3-inspector.png` | `190ecf020f528f421837289b04d29bb2cb5cf6bf6df348b7edfa9229f61a3600` |
| `screenshots/I01-390x844-4-deep-in-inspector.png` | `8acf7d76657122696bfa81b7f4442d970c09572bc0c05c6bf6f0dd9951e7b770` |
| `screenshots/I01-390x844-5-after-back.png` | `f7cdc5373bd66f752e384f53bb16694bab719f76aaeaad50793bc4db23a52f7d` |
| `screenshots/I01-900x900-1-home.png` | `15f061d0be3ea3fabcef3ed00ee24ac29d1e5bb3c1dfcb023641402175d6484c` |
| `screenshots/I01-900x900-2-category-before-select.png` | `a21e9bb6077d142210c1d06d5bd56e43b14a961269d9ce11c1efe2e325c5eb8e` |
| `screenshots/I01-900x900-3-inspector.png` | `7dc93a0437e83b879625448febc2ffa60199c8e1c4c7b140ecf7f634a2bc62ec` |
| `screenshots/I01-900x900-4-deep-in-inspector.png` | `e35cf2a63ee5d38cc07cc3a2d40564efaa3c5388b9d906862689015cce285420` |
| `screenshots/I01-900x900-5-after-back.png` | `1f4011b1c30ed9aded2916ac23d95c730f0e66fb524933f10e57309c70acf2a1` |
| `screenshots/I02-1500x900-1-compact-with-selection.png` | `6ceae8718edbf2f3d0b59137f34801a95de42d4836ac76d88ccf9ce398a08084` |
| `screenshots/I02-1500x900-2-grid-with-selection.png` | `ac5130d78301eec2194bd79c3edc24c3d27147251cf366443559da62204736d3` |
| `screenshots/I03-1500x900-dense.png` | `5ef0e4cf0fa250502d74515593fb340267e945ec3ed2b2bf4609ea2ffbc3cbab` |
| `screenshots/I04-1500x900-1-search-curve.png` | `0949b357ad12d3f04822254c90ceaf878917ee821384a4dd45bb5fac867ae616` |
| `screenshots/I04-1500x900-2-sort-category.png` | `d602e4e5cece256db8010c5f9312e0c420b8d6105f4c57f45f2ba53cb136202f` |
| `screenshots/I05-1500x900-end-of-catalog.png` | `a578697cca2b0314c1a55e2b0f7d9f288ecad300dcecc0fe439387375e24449c` |
| `screenshots/I06-1500x900-keyboard-after-load-more-evidence.png` | `046e5ee92184e18b680d322950f58a5cbfb47c0c67a154bc20a548505fb35cff` |
| `screenshots/I06-1500x900-mouse-after-load-more-evidence.png` | `046e5ee92184e18b680d322950f58a5cbfb47c0c67a154bc20a548505fb35cff` |
| `screenshots/I07-1500x900-1-tab-to-first-card.png` | `420dce878f67ddc63d4e2dd7b5724221fc46ae6af645a604acbfcff67c76345e` |
| `screenshots/I07-1500x900-2-enter-opens-inspector.png` | `a604412e9b604ecd1a55b5e2fa7579c7f9e30f6561c9e40bcf80abd6c81c234f` |
| `screenshots/I07-1500x900-3-escape-closes.png` | `b1e1ca6896fa63dd6bc17b8f8b269abbd74b77ede80c41b9e02e6b7121d264ff` |
| `screenshots/I07-1500x900-4-space-opens-inspector.png` | `1941ead733090a4a89c1909e0a7244728d7d9d64ec1b5a9865067a08fea63fc8` |
| `screenshots/I08-1500x900-1-hover.png` | `b8464971dcbddc01b6a343b1b4e73a411bfa9e4c735aa87afca5aa9abe623789` |
| `screenshots/I08-1500x900-2-selected-and-hover.png` | `28397606725046a9541d6db07b9260c5b1c1220fd0c670e0d9683f4c3579503a` |
| `screenshots/I08-1500x900-3-keyboard-focus.png` | `fed2917b3a8c16a4c3e1374271951a74e50b5540c8a5702fbdfbef5f0b167301` |
| `screenshots/I09-1180x820-both-scrolled.png` | `be65fb9f1f41b716477d55215037bf16b80f90d5ae882868c96216e57a19e135` |
| `screenshots/I09-1500x900-both-scrolled.png` | `e4ab4391689ec35b4c3195f90a8962d478e3222b909a047abbd0651fbb739bee` |
| `screenshots/I09-901x900-both-scrolled.png` | `1d1fcfc2efda5d3ddb9291c39967952f7428e00105f0030ee33aa495dfc1e2f4` |
| `screenshots/I10-1180x600-document-end.png` | `ef0f5a55aae735ac2002225a7e410b2ef89f427f89015217769cafa785f0205c` |
| `screenshots/I10-1500x640-document-end.png` | `03e04b711cfa95656456cbe8650563693ae203fec805b3b4fe3849d607592d22` |
| `screenshots/I10-390x844-document-end.png` | `823a805bca702c305584d1ed022bd89664b001263f559f340481e599a1d92686` |
| `screenshots/I10-900x900-document-end.png` | `25bfead2207dd76e3d164016ab351a386ddd91ef5a57635b708c9f3393c58cc7` |
| `screenshots/I11-1180x820-1-before-select.png` | `e81947489f596fe2ec0e557df5e94752ab4a8c209a3fce6e2d3b40444cddf335` |
| `screenshots/I11-1180x820-2-after-select.png` | `bea707b6128f8fb7ee6aadbbfa12ff0ab9a4b7c697fc815ca132d4ca4f37b33a` |
| `screenshots/I11-1500x900-1-before-select.png` | `761060ea6b12e8110b23e985f47fe6499c4ee9ae53794ab2e29000f241c7d47f` |
| `screenshots/I11-1500x900-2-after-select.png` | `b950269d310ef3d711a5dc466014580a62ff57ae9b5c98550b3b6508e29a1c13` |
| `screenshots/I11-901x900-1-before-select.png` | `e86df2de0dbca23bee9e72e5a4117099c182e57aa1b1a2dbbaabf2e179d4e250` |
| `screenshots/I11-901x900-2-after-select.png` | `0eacd32f093f54fe24b107dc4f6474ac4615273c65737d616885be7845174cfa` |
| `screenshots/S01-1180x820.png` | `441acaee5ab5b78994bc5de99571acabfa9178432ffdf80ab6396fdc908f995d` |
| `screenshots/S01-1500x900.png` | `e536a65eee45f01b1a96d2bd9a917f0ab071b9d3569d0951177fa7dace04969e` |
| `screenshots/S01-390x844.png` | `d334657a1956100fa85bfdc452079d0118ce91b6255ce8770fec7c703facb188` |
| `screenshots/S01-899x900.png` | `8407c5ed7c6f12533bb017bb8d5457d4f4bff65574c54e1bcf5bece3b6ccb860` |
| `screenshots/S01-900x900.png` | `15f061d0be3ea3fabcef3ed00ee24ac29d1e5bb3c1dfcb023641402175d6484c` |
| `screenshots/S01-901x900.png` | `f409db7b47a054c9a3f5f857d626f5c28d4f3468d4c6d6bbced897b9101675de` |
| `screenshots/S02-1180x820.png` | `0f368ad18d6e192163bdc217ddb5c5e1d275d0e2feb357fc4cf25351b61f37f5` |
| `screenshots/S02-1500x900.png` | `78ea1f4ec4ee298fd5d1df37dad9fd6230c5fe7c26976d73a73b382e9369fd65` |
| `screenshots/S02-390x844.png` | `29bbed2ffcf0ac3d6362b4a27972c943a1bf0ba46713bf0ecd8c7bf2b1a305ff` |
| `screenshots/S02-899x900.png` | `113ab589a549b278f7202cd1f82ab1538dbceb6b7fd06c8a9badc446ad71e9bf` |
| `screenshots/S02-900x900.png` | `55ede85d83a55a240394cf5f926a9d5d5f9beb89b0cb4cbc739d03225a4e7083` |
| `screenshots/S02-901x900.png` | `ebf0b8afc59bfa8abf51be67f96a3a59295aa8550141d078a0d89ff925525bb0` |
| `screenshots/S03-1180x820.png` | `ac330240b6859e49de1263d7281d258f3444d39bfb9ff63bb6798ad51730aa13` |
| `screenshots/S03-1500x900.png` | `524aac5d05049ab2325b252820ed6c86b1679354d2ae72cbd03c9a6eee50f26a` |
| `screenshots/S03-390x844.png` | `6e057f3af7265188c41bd283363a566416319e95477d42d0803eb901bf2daff6` |
| `screenshots/S03-899x900.png` | `0ef3741a79b9e9e565abca82c74de193663fdf0f21d45b6492f9aea92f99d898` |
| `screenshots/S03-900x900.png` | `9be273058e720ec0257329723cb3430077cf45f32a0a12bee6ab8d01e3f7641d` |
| `screenshots/S03-901x900.png` | `5c87da0df7ef433525095c5097b65f5e1642e816a9f221d74e29a3c53b83291f` |
| `screenshots/S04-1180x820.png` | `a62eb0d4971019248a1df30fdc0a019a7899875283e11edd0fb9cb9c8f7bde5e` |
| `screenshots/S04-1500x900.png` | `a3214bc89f71564553beac8f45d9b6a520061216666ba0d9877798e89511cde4` |
| `screenshots/S04-390x844.png` | `7a9e91b94aa7804fefe6d2a785be20d000a59512e11ec8dc2d92c25223ae7e8f` |
| `screenshots/S04-899x900.png` | `2002cd6cf25b827acf178525644936374f3a0491e45a2e985cced09893f98b32` |
| `screenshots/S04-900x900.png` | `827a40ba85fcb4c4c6dfa05a559a7f3ad4e8621c8d3625f3c1e84cb48199c35f` |
| `screenshots/S04-901x900.png` | `1d4aa275221030a2ef82e263d0251db5fb5650c39ef3225d5b5e496efdf07894` |
| `screenshots/S05-1180x820.png` | `de091aa24a75ca47506b8eefb29ff45db9eb170db78b6ea77035f79c434a893e` |
| `screenshots/S05-1500x900.png` | `ddd1ff449e52b09bc0beb49e6b94de56722c1ce16c888e05de967e31c221909a` |
| `screenshots/S05-390x844.png` | `187748b26acfbf433e131b262d81a80fadfdfb75d86d028787cbee2e8ac4f024` |
| `screenshots/S05-899x900.png` | `6af52ea9ee51af92d0d12c5cafe08213fa3af53e22d14ecd7c515351c95e1e40` |
| `screenshots/S05-900x900.png` | `57de796335db5bd67bc861144f3f25ad7412041d5466762f7fd3da9dfcc037a7` |
| `screenshots/S05-901x900.png` | `92ef7f93c2b226e2a5213b3eab09184bdce343ce572acde85507fdffb06651bc` |
| `screenshots/S06-1180x820.png` | `bea707b6128f8fb7ee6aadbbfa12ff0ab9a4b7c697fc815ca132d4ca4f37b33a` |
| `screenshots/S06-1500x900.png` | `b950269d310ef3d711a5dc466014580a62ff57ae9b5c98550b3b6508e29a1c13` |
| `screenshots/S06-390x844.png` | `2ddb63f460a550a29f59e53046fc08ab64fa0e1c24b138823cbf643f92fc728b` |
| `screenshots/S06-899x900.png` | `018639ba47d2e30a5153c6f8618d8ba76ad10834212266e78ecac3b22a3f6e3f` |
| `screenshots/S06-900x900.png` | `3c8602de2fd144ff2e65dbfb588c524fbdc6ddc3edd692e8d8f4358ecf6b06ed` |
| `screenshots/S06-901x900.png` | `0eacd32f093f54fe24b107dc4f6474ac4615273c65737d616885be7845174cfa` |
| `screenshots/S07-1180x820-1-long-name.png` | `da2a70aa9d42fec3c117ac853c9d2f8cdd208a6fe80625ad4553abddf23a82c1` |
| `screenshots/S07-1180x820-2-after-load-more-evidence.png` | `9894e92a2b4c1e06c63d23dc768d469576da164dbea348535993d66c0ddbc6ec` |
| `screenshots/S07-1180x820-3-inspector-end.png` | `df2fc17bffa13b6671b56ff4f7aead4144346cbc39a221111c73b2f7342bf78d` |
| `screenshots/S07-1500x900-1-long-name.png` | `0a18f842a317d39944bb63c2bd22535e444df01d13a75f47fcb2a49bb339c87c` |
| `screenshots/S07-1500x900-2-after-load-more-evidence.png` | `66b5d203856d6971d11a2b87286ba9b4155fc108d0d6080ccdee047a910a9c3b` |
| `screenshots/S07-1500x900-3-inspector-end.png` | `385796ae26d173428d516b3945b8e3dfc220c8451d911d9a3c6cd92b6c31e510` |
| `screenshots/S07-390x844-1-long-name.png` | `902c53c963eb950ce4f8b28e5b7b49ed8f23d6c5ba0987da61ff063238fe1715` |
| `screenshots/S07-390x844-2-after-load-more-evidence.png` | `6a2c5487f5494bc195c291548b5aa3f23f266742ff5ea236461e32d01ce3f286` |
| `screenshots/S07-390x844-3-inspector-end.png` | `8ca44ed514808e7576edd8ba572f817b83ded28dcd24f8eac84dbb57b9ab306f` |
| `screenshots/S07-899x900-1-long-name.png` | `053bb8e051d8f6d9ba03b39fdd301b2dbfcd10e39ce16a05d5aceb967f456054` |
| `screenshots/S07-899x900-2-after-load-more-evidence.png` | `b3dbe41431c4d3e853cbdd86a60abbfbd395705e9488a61988401b2c415f9c70` |
| `screenshots/S07-899x900-3-inspector-end.png` | `aff7ded1b8f5575c818e32870783b355f4f9c22506a431d28d8a31f60157225b` |
| `screenshots/S07-900x900-1-long-name.png` | `d6ffb79718a5f658825a301b1e77944630c743452fab57d7dd2b02c2b8e4c471` |
| `screenshots/S07-900x900-2-after-load-more-evidence.png` | `5432c72dfd403f7fa8f0b1d0739059e7a5e31dd0e47e3e4e676ed6bab706f8b9` |
| `screenshots/S07-900x900-3-inspector-end.png` | `db57d26d30d22083109f63023a2bfe8aad12d9e52446b36a3c9946d31cb517ac` |
| `screenshots/S07-901x900-1-long-name.png` | `a95a2650fd85f08331de34d183f8ee0bbf51a74e5c3e24b3022722c1064fa9d8` |
| `screenshots/S07-901x900-2-after-load-more-evidence.png` | `b2cf8ff6b25d8aa3cdbc9f878d4f0731d1e1b9e36dc43212302e1588790f7b62` |
| `screenshots/S07-901x900-3-inspector-end.png` | `8db0038d1beed2300e3c495b655e5ff56d22b4888fe049e675ab4c6e7ea6ad42` |
| `screenshots/S07X-1500x900-1.png` | `91c7cfcfdea8d61026032135bb1a99070573eed42fd221699ecd28f708a08239` |
| `screenshots/S07X-1500x900-2.png` | `f2a366d6becc45a8c999ac622eb08a0d9fd458ab91431a48edb17330f78392e3` |
| `screenshots/S07X-1500x900-3.png` | `ed71c16a56fcb12e12f71deb535c3975f2acf7787379ba9bf49904fc775085ce` |
| `screenshots/S07X-1500x900-4.png` | `fabbb686939eb00f1c07d43a165be61e412cbbc1ff4a264facb867f2ddd075b4` |
| `screenshots/S07X-1500x900-5.png` | `e2cff55066d9722b04e19394e76b00e924672589d173d1f958a6b1a7acc51b23` |
| `screenshots/S07X-1500x900-6.png` | `194c740cdce050e610c2e05475decf44d9c2404b601a89d5ba7cd9fc48b0fd3f` |
| `screenshots/S07X-390x844-1.png` | `4ffe75b65282d1a961bafdd5b58ecef98aea7f764d416f27a1a37088a65e50fb` |
| `screenshots/S07X-390x844-2.png` | `a1ea97f982044741980835e4b2f349c7dfeae7d44e8582bcff8260ec94d4a31b` |
| `screenshots/S07X-390x844-3.png` | `ec3584e1757fc827606ac0238dd221d434abc459123645e8b511aa31ccbc37cc` |
| `screenshots/S07X-390x844-4.png` | `7259080c680253cda6ef7df519f4bc3fe79beaeb220d05416101ea09c69a07ed` |
| `screenshots/S07X-390x844-5.png` | `29b23a435c20cf8c98c6155deb8a13f52eb0cf0617ab74ac1b0c02eb20b766c4` |
| `screenshots/S07X-390x844-6.png` | `7ab76d9b7506e4ccfb1aa6b8e286adecde184af184ff188331b0092459ca0f69` |
| `screenshots/S07X-900x900-1.png` | `8674257fd1c93d9a34728ad5c843aded49c10ef06e83fcd82bad981a99682c66` |
| `screenshots/S07X-900x900-2.png` | `1b04a22e6e5ac35d65feb71e31f8a6e9120b5ecd03e9e2ff78ef372bf35c85d1` |
| `screenshots/S07X-900x900-3.png` | `4cddd51f7d15b4d317082ad3b527c6d5d2e473fab7153958cfabc6332197251a` |
| `screenshots/S07X-900x900-4.png` | `2d8aabf27a140863bb8b8beddd637661012348aff0800bde0e36df9f3c148e6f` |
| `screenshots/S07X-900x900-5.png` | `ad9dc1ce52e9b97ea1863628f6cb46c2f4e2f8193f951dbeaa55ab1b0fa86566` |
| `screenshots/S07X-900x900-6.png` | `3cb59cd01a0a020788666cc7083fea5d77a4981770570583bc7b5ce6ae0c288c` |
| `screenshots/S08a-1180x820.png` | `dcfbc4e328031b37d8d7a664b51a3727f73a11ed53102b98757d8e513b19828a` |
| `screenshots/S08a-1500x900.png` | `5723c7335d6dca2b6224459ac070337048b320cb396a9f025d0d66536355c992` |
| `screenshots/S08a-390x844.png` | `fa6ad02af380544471a4696c238f80836cf0908f4f4fdebcd8fbfdd70765b663` |
| `screenshots/S08a-899x900.png` | `f5836f7f6236dfb91df1c2f484fad10396cd86e8c2e73e727723dd77a97621f7` |
| `screenshots/S08a-900x900.png` | `52baab6893879cf86e2ed848227ad3f43e5391de450da7fc02fba1edfb0cb187` |
| `screenshots/S08a-901x900.png` | `e4435532968ee245af0b624bfbf650c2a24c958623dd91e4889f3e3b134dcc8b` |
| `screenshots/S08b-1180x820.png` | `9b3ea70620bf96326baac09ecf283bf9679774aec39cf0d2af3013d09f3e8a26` |
| `screenshots/S08b-1500x900.png` | `41ca97f6b2e9f411d5f99d94821891242b7cae073f073e6e38b939cb56645620` |
| `screenshots/S08b-390x844.png` | `58273ff084dc6c5abe1d936bd14d637409b036bafd5af1a89046f262ef3f33e9` |
| `screenshots/S08b-899x900.png` | `980e21e0870634b1e3288b482e44de3ef7f62f3bf6a02ead3cd6c215a18baf9e` |
| `screenshots/S08b-900x900.png` | `ac2a559b920107c3ed6a2191c967e916e6b95e1107351dadd8af638dcdd4557f` |
| `screenshots/S08b-901x900.png` | `2f20a6581ebf218cbcb7ca4b163c5f64685b7a881c30897c255a930f8d524730` |
| `screenshots/S08c-1180x820.png` | `eb6dca88ff7ec7acfa225b0abcef53f66cc3bb74e2b2cd88b650909a0425731a` |
| `screenshots/S08c-1500x900.png` | `2927040ca7a385f8bb648e5a5d10599e35dcb01030370a86466d7cb01355820a` |
| `screenshots/S08c-390x844.png` | `6ae95156a8aa78af9d28ce8c3093aa7f3ef5264aba64def89697ab011d20bc9d` |
| `screenshots/S08c-899x900.png` | `d120b4b157624b58a3a1c144ec391918e4cb43f6d14f2de53433e4c1ddcf89c2` |
| `screenshots/S08c-900x900.png` | `6a207e29a75e4d28883694f3558248c19cae984c53e5bc1783ae2a70953d8f21` |
| `screenshots/S08c-901x900.png` | `f38a4215cf6d4732a859d44a96f96aff211bdba271a4f001ece423bcee7d155c` |
| `screenshots/S09a-1180x820.png` | `08319196632246ac9053db51099f8623a5adef3f1e51959748b4b3611471e863` |
| `screenshots/S09a-1500x900.png` | `b843c0c44ce11257846262a3632f45f3ec1f4ff75a17e20cdcfcdca45ea544cc` |
| `screenshots/S09a-390x844.png` | `5e8b00f5273568b809e5050d686923b5043a37a623cce8b303bacc9ab2aa5fa2` |
| `screenshots/S09a-899x900.png` | `ce0023eb4fb4730cc03a5899c2e742f5ae8a7173fc7a27b186bacf70e5b75db6` |
| `screenshots/S09a-900x900.png` | `0ad3abdf0bca25c0d347c20b4fa6be139940950b9d7238a5efa7ae7a37ac89aa` |
| `screenshots/S09a-901x900.png` | `0514a3631501074df6145965789b813079ff492e9fa8db2e38e1d789259343db` |
| `screenshots/S09b-1180x820.png` | `ac64adee7efb3b388b67533f29ea5d1cd4bf1b2a2ca0c5540d16400faae47fdc` |
| `screenshots/S09b-1500x900.png` | `f0872bcbaac97fdcadce89937c64ce4343bc1143a84619dc9975dc9ba6bf1859` |
| `screenshots/S09b-390x844.png` | `e59e5d82c813a5546ee4b2ffb13b50e2e4045bb3717d752137ed3af346311302` |
| `screenshots/S09b-899x900.png` | `92a4215d8df6a2559fd1a0a6eec9879ed492588b6bef7684100235942d957059` |
| `screenshots/S09b-900x900.png` | `aaacd589e75579ddd806091cf78bd314cea3e7bf551f2364d8c78cba6c36bb6a` |
| `screenshots/S09b-901x900.png` | `155e2a79b26e1ba56300e9cd40abb88bfa0938c57b3d5c260ef5b5ec657e70e1` |
| `screenshots/S09c-1180x820.png` | `2e33fc22df15302a6093b6ac12009af7e12fea757ac46d6614913c3e305b35d8` |
| `screenshots/S09c-1500x900.png` | `f8249c896ed48d735a167d3f9c3980690b0a3c48605b70e5d112602773ee2018` |
| `screenshots/S09c-390x844.png` | `595d7f449b80d377b2f00e98ab7dd9235a4416472dd6462c8b8f3dd0276c04e8` |
| `screenshots/S09c-899x900.png` | `608e352e756ea2c400e5388d866e1bacaddc4db4ccad5ee33e859a4bde3498d7` |
| `screenshots/S09c-900x900.png` | `52260710e06a454f53631a2de6fd1397fd6d2c333c8987a6755080a1287770a3` |
| `screenshots/S09c-901x900.png` | `50ff23497448a887173e8a8f41fce94f949bae1e53a97aaa058a53b269b1752f` |
| `screenshots/S10-1180x820-1-catalog.png` | `d410508a1b646ef5cfc25d9fdfe2260203ae1cec300091900cac07a717480844` |
| `screenshots/S10-1180x820-2-inspector.png` | `ebf3cf0f57ad1bb37e452bb85354af61fb1ee07b765e3a9b8c3231ddb2e870b9` |
| `screenshots/S10-1500x900-1-catalog.png` | `835edfefaba7b9a3fa8d4b36b56f023ecc49477ab1a9a281e73ecb284aa48141` |
| `screenshots/S10-1500x900-2-inspector.png` | `4d15fcd361db9088d7c5c2e9a1c7c0b02ed2cc0a13d91e1101c50f76a5a394a0` |
| `screenshots/S10-390x844-1-catalog.png` | `a7e676e0fceb516cef2dc907f0be046d5f1c0ecffbd806a4473521a404d7adc3` |
| `screenshots/S10-390x844-2-inspector.png` | `f2a2c9c6cebf6897444766d329e703170059b36c695b77d92bbad1eb7e4ee15e` |
| `screenshots/S10-899x900-1-catalog.png` | `8c668598892786053e206765374bf11150e28728e3a2c2393738eac280c9b75c` |
| `screenshots/S10-899x900-2-inspector.png` | `a230a4e781a406b78e197bc92bcaa3f63bbf1951ff915dad01737527e1eb4bbb` |
| `screenshots/S10-900x900-1-catalog.png` | `dc9cc81b93f0da4f612d7cf13fdc4ba9bdda3d153569b1901193eec9a64fd61e` |
| `screenshots/S10-900x900-2-inspector.png` | `ea21dfcda930be764c1e325f83c41589b572ae650c83bebf73c6898d506e966a` |
| `screenshots/S10-901x900-1-catalog.png` | `a2582074a701af338d2afb12db8c7321f573d7c0531da1ac0ede352aa2ee2934` |
| `screenshots/S10-901x900-2-inspector.png` | `3a4bfdbb1632313162cb9baac0a6f4f47aacf19dcfb4d6e910dd9c1c1102416d` |

## Recordings

| File | Bytes | SHA-256 |
| --- | --- | --- |
| `recordings/I01-flow-1500x900.webm` | 523792 | `a22003d81865c65856df16773c6932db10b55be7c7e89a793253a6ac658309b9` |
| `recordings/I01-flow-900x900.webm` | 381081 | `1b9cbcc6e0c5dbb66d6dfbc5d5f1e96a23d44b898eb11bbc0a700c9f692af614` |
| `recordings/I01-flow-390x844.webm` | 226366 | `592c598ca9aa3e5fe30370b88980cd9a65913dc6bd2983acdf96a8c54c1e71e9` |
| `recordings/I02-I08-1500x900.webm` | 2102411 | `efda81d8743147e7cc0ae50bbd931b99c5ac46dc70180be6f0f6b593297a076a` |
| `recordings/I09-pane-scroll-1500x900.webm` | 341534 | `25ed5056948ee1d5e663b8a58f65386aef5c09c3db22c1c70afe606bda478ff0` |
| `recordings/I09-pane-scroll-1180x820.webm` | 271014 | `2a568151dab65bfbc6e5a3ab724d8c726d3bc4c30f147ca49d658f028440fb45` |
| `recordings/I09-pane-scroll-901x900.webm` | 216198 | `2a64f9cc8fdac489992cae2f376fd4b872a49a5cbbf42980cca8ee142c7a5d01` |
