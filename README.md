# VI Mesh Stamp P02 · Maya 2026.3

Tested clean commit `f9f2eb92d8e25dfac5ec4e511dfab7e90ef4d887` in [draft PR #57](https://github.com/VladChok/maya-toolkit/pull/57). Independent FRIDAY review pending. Replace Shell remains on HOLD.

[Run identity and exit codes](run.json) · [Exact snapshots](exact.json) · [Input hashes and FORGE](trial.json) · [GUI checks](gui.json) · [Brush recording](brush.mp4) · [Machine and raycast measurements](raycast.json)

![Maya palette](panel.png)

| Scene | Before | After | FORGE warning codes across both reports | First ray, ms | Median, ms | p95, ms |
| --- | --- | --- | --- | ---: | ---: | ---: |
| combined-shells | [PASS](forge/combined-shells-before.html) | [WARN](forge/combined-shells-after.html) | NONUNIFORM_SCALE | 0.1116 | 0.0048 | 0.0128 |
| curved-cloth | [PASS](forge/curved-cloth-before.html) | [WARN](forge/curved-cloth-after.html) | NONUNIFORM_SCALE | 0.0480 | 0.0053 | 0.0054 |
| high-poly-buttons | [PASS](forge/high-poly-buttons-before.html) | [WARN](forge/high-poly-buttons-after.html) | NONUNIFORM_SCALE | 0.1798 | 0.0069 | 0.0072 |
| incline | [PASS](forge/incline-before.html) | [WARN](forge/incline-after.html) | NONUNIFORM_SCALE | 0.0295 | 0.0046 | 0.0049 |
| offset-pivot | [PASS](forge/offset-pivot-before.html) | [WARN](forge/offset-pivot-after.html) | NONUNIFORM_SCALE | 0.0324 | 0.0050 | 0.0052 |
| oriented-buckles | [PASS](forge/oriented-buckles-before.html) | [WARN](forge/oriented-buckles-after.html) | NONUNIFORM_SCALE | 0.0375 | 0.0049 | 0.0051 |
| plane | [PASS](forge/plane-before.html) | [WARN](forge/plane-after.html) | NGON, NONUNIFORM_SCALE | 0.0273 | 0.0046 | 0.0047 |
| scaled | [WARN](forge/scaled-before.html) | [WARN](forge/scaled-after.html) | MIRRORED_TRANSFORM, NONUNIFORM_SCALE | 0.0410 | 0.0051 | 0.0053 |

The corresponding native JSON and HTML files are in [forge](forge). Download and open the HTML locally to view the rendered reports. The [manifest](sha256.json) covers all other files in this package.
