# MAYA-028 · Visual Inspector P01

Use this read-only mode of MAYA-026 to collect diagnostic evidence for an unfamiliar polygon FBX. Its capture worker imports a staged copy into a disposable Maya standalone process. Temporary cameras, lights and diagnostic shading assignments exist only in that process. The original file and paint are hashed before and after the run.

## Capture

Put this checkout's `scripts/` on `PYTHONPATH`. Run from an isolated `mayapy` environment with a disposable `MAYA_APP_DIR` and `MAYA_SKIP_USERSETUP_PY=1`. Each output directory must be new.

```text
mayapy -m maya_toolkit.agent_inspector --visual-capture --model Beacon.fbx --texture Sample.png --asset-profile Profile.json --output capture-01
```

Add `--dry-run` to inspect inputs and see the capture intent without creating images. Repair, apply and mirror options require a separate run. For a material-only FBX, omit the PNG. A supplied PNG is an explicit shared BaseColor for every visible polygon. Supply one only when that interpretation is correct for the asset.

The optional profile can identify a pair for numerical comparison. Use full DAG paths if names are ambiguous. `front_axis` selects the direction from which the front camera looks at the asset. The default is +Z in Y-up and −Y in Z-up scenes. Left and right are camera positions relative to the canonical front. Artist-defined facing and pair intent can be supplied independently.

```json
{"asset_type":"character","front_axis":"+Z","symmetry_intent":"expected_match","pairs":[["SleeveA","SleeveB"]]}
```

## Package

Open `Visual/Contact_Sheet.png` to locate relevant evidence, then inspect the individual 512 × 512 PNGs. Six orthographic views cover front, back, left, right, front 3/4 and back 3/4. Framing projects the evaluated world bounds onto each camera and adds 12% margin. Each camera stores its world matrix, target, ortho width, clip planes, yaw and pitch.

| Pass | Source and interpretation |
|---|---|
| Shaded | Native Maya Software, neutral Lambert, default light. Shows surface shading independently of paint. |
| Textured | Native Maya Software, unlit RGB. Uses the explicit atlas, a supported direct PNG binding within the FBX directory or the source material's constant color. Unresolved bindings are marked magenta and identified in the manifest. |
| Wireframe | X-ray orthographic projection of original polygon edges extracted through Maya API 2.0. Interior and hidden edges are included. |
| Normal | Native Maya Software samplerInfo shading normal in camera space, mapped from [−1,1] to RGB [0,1]. Colors change with camera orientation. |
| Material ID | Native Maya Software flat colors keyed to original surface shader identity. Shading groups remain separately identifiable in the manifest. |
| UV layout | Native Maya UV snapshot, active UV set, 0–1 tile. One canonical layout is shared across all views. |

`Visual/Package.json` binds the 31 diagnostic images by SHA-256 to the source hashes, camera parameters, Maya version, render settings, current frame, asset profile, mesh/UV inventory, material assignments and the live MAYA-026 scan. PNG generation leaves visual QA at `NOT_VERIFIED`. A completed worker with a capture error records a diagnostic in `Agent_Report.json`. Discard the output directory to cancel a capture.

When the profile names symmetric regions, MAYA-024 can verify mirrored topology, winding and normals. On a supplied atlas the inspector samples both UV mappings at each matched triangle centroid. The result measures RGB disagreement for those samples. It does not locate all missing paint or establish which side is correct.

## Adapter and evidence matching

The local `MultimodalAdapter.observe(manifest, images)` protocol receives the structured package and verified local image paths. A provider returns the package ID and a list of observations. The library includes no provider credentials, model endpoint or network transport. Any future external integration must obtain its own data and cost authorization. The offline CLI accepts saved observations.

```json
{"package_id":"ID_FROM_PACKAGE","hypotheses":[{"kind":"paint_asymmetry","hypothesis":"One sleeve appears uniformly pale while the counterpart has horizontal bands.","subjects":["|SleeveA|SleeveAShape","|SleeveB|SleeveBShape"],"images":["Front_3Q_textured","Back_textured"]}]}
```

```text
python -m maya_toolkit.visual_inspector --package capture-01/Visual --observations observations.json --output Visual_Issues.json
```

`open_package` validates the complete named image set, paths and digests before use. `match` validates observation fields and attaches live findings, material bindings, UV metadata, paired-surface results and relevant camera directions. A positive result requires two distinct relevant directions and a scoped technical check. The supported fact belongs to the issue class. Free-text causal or artistic explanations still require review. A single camera, unknown artistic intent, intentional asymmetry and unmatched geometry leave a paint observation at `REVIEW`. Suspected missing paint also stays at `REVIEW`. Missing texture or material findings must match the observed mesh. The output contains zero repair actions. See the [visual issue schema](../../contracts/visual_issue.schema.json).

## Limits and validation

### Comparing independent captures

Each package keeps its own SHA-256 identity, even when two renders look alike. Verify each
terminal Agent_Report and Package before comparing runs. Input hashes, camera matrices,
render settings, technical inventory, material assignments and pass descriptors must match.
In P03, changing the relative camera depth of two opaque Squid meshes in a disposable
scene changed whether fresh Maya Software processes reproduced the same Front/Back
pixels. An immediate rerender in the same scene was stable. Across processes a fixed
scene and fixed camera parameters alone do not establish identical pixels.

The capture worker creates one temporary shading engine per visible mesh and original
material partition in sorted DAG-path order. It keeps that engine's face membership for
all four native passes and switches its surface shader connection. Shader nodes and
texture nodes remain shared. This avoids variable enumeration of several mesh members
in a single diagnostic shading engine and preserves multi-material face assignments.
The manifest records this layout in the scene settings. The Squid acceptance harness
requires all 31 file hashes and the package ID to match across three fresh workers.

For a calibrated asset and host, the offline release check accepts an external lock
containing the ordered IDs of 3–64 independently captured reference packages. Freeze its
SHA-256 before starting held-out runs. Retain the model, atlas, profile, Maya/Python and
renderer build with the evidence. Use new references and a separate review after an input
or environment change. Keep the prior lock when investigating an unexpected result.

```text
python tests/visual_repeat_gate.py --references ref01 ref02 ref03 --candidate new-run --lock reference-ids.json --lock-sha256 APPROVED_DIGEST
```

Give the run directories containing Agent_Report.json and Visual/. The gate checks all 31
frames. Wireframe, material ID and UV layout must agree exactly in decoded RGBA across
the references and candidate. For shaded, textured and normal passes, every candidate
RGBA tuple must occur at the same coordinate in the same frame in at least one approved
reference. PNG mode and decoded image metadata must agree. One unseen tuple gives
REVIEW. Damaged packages, changed state and missing calibration give no equivalence.
There is no percentage, channel-distance or image similarity threshold.

WITHIN_REFERENCE_OBSERVATIONS describes the sampled population. It can admit a new
combination of individually observed pixels and can flag a legitimate renderer outcome
absent from calibration. It grants no artistic approval, no transfer of observations to
another package ID, and no permission to repair. Uncalibrated assets can still be captured
and reviewed individually. Beacon retains its exact-repeat regression check.

P01 captures evaluated visible polygon meshes at one frame. The bounded inventory covers up to 256 meshes and 500,000 edges. Instancing, unsupported renderable surface types and empty frame readbacks can stop capture. UV diagnostics cover one tile. Unlit previews omit transparency, layered shading, procedural graphs, arbitrary UV transforms and the production renderer. Region labels come from the supplied observation. The matcher checks mesh identity and technical evidence, without predicting a pixel-level segmentation.

The [acceptance runner](../../tests/visual_capture_acceptance.py) generates a two-atlas character, captures both atlases, reruns the sample independently, checks control differences per pass and exercises material-only capture. Pass `--squid` and `--texture` to include the real Squid. The [recorded evidence](../../tests/evidence/visual_inspector_p01.json) separates runtime reproducibility, the scoped Codex image review and production QA.

```text
python -m unittest discover -s tests -p "test_*.py" -v
python tests/visual_capture_acceptance.py --mayapy PATH_TO_MAYAPY --output NEW_DIRECTORY --squid Squid_1.fbx --texture tex.png
```

### SID neutral-frame head

Use the explicit profile with the artist GLB from SID PR #9. Place the original
`Head_Receipt.json` and `part-manifest.json` beside it. The profile checks the
three reviewed byte digests before the native run.

```text
python -m maya_toolkit.forge --config HOST.json diagnose Head.glb --source-sha256 08d1b6dc715fc65e7b6aabcecd20a8b6b0ec6eb12d7546456f0836e63491c449 --sid-head
```

Read the job's `vertex_color` directory for skin and hair appearance. Its six
Maya Hardware 2.0 images show the neutral-frame vertex colors. `Display.json`
records the oriented face counts, comparison against decoded linear glTF
corners, native sRGB representation and a CPV-off control. The generic Maya
Software textured pass shows the imported shader constants. The attachment
manifest identifies the rig and socket; this static diagnostic cannot verify
assembly, animation or artistic approval. It authorizes no repair or export.
An absent sidecar, altered digest, unknown profile or unavailable native
renderer leaves the diagnostic on HOLD.
