# Portable Clean package for static BaseColor scenes

P03 transfers a Mesh Scout Clean Import through a local package that can move between directories. The operator pins the SHA-256 of `Portable_Contract.json` when the producer exits. A fresh QA process verifies that pin before initializing Maya. The runtime target is Windows, Maya 2026.3 / API 20260300 and the pinned P09 Bridge 0.6.0.

| Entry | Use |
|---|---|
| `Portable_Clean.mb` | A copy of the normalized scene with the existing material graph and per-face membership. The file-node filenames are empty on disk. This keeps Maya from following a producer path while opening the scene. |
| `textures/<64 lowercase SHA-256 digits>.png` | Byte-exact BaseColor images from the embedded source GLB. The loader constructs each path from the verified digest under the selected local package. |
| `provenance/` | Source GLB, original Clean receipt for this run, converter FBX, working GLB, material manifest and weld report. The consumer verifies their SHA-256 and cross-checks the job, working geometry and material chain. |
| `Portable_Contract.json` | Terminal record. Binds the scene SHA, job ID, provenance pins, approved Maya executable hashes and measured Clean baseline. Its own SHA is supplied through the trusted operator channel. |

Open the package through the Inspector. Double-clicking the bare MB leaves its file slots empty. In the private scene the loader restores only those slots recorded by the producer, using verified paths inside the moved package. It compares the result to the original Clean scene before the Inspector, capture or repair planner can proceed. A saved MAYA-027 repair uses these resolved absolute paths, so keep the approved package at the same location while using that derivative.

```text
mayapy -m maya_toolkit.agent_inspector --model <package>/Portable_Clean.mb --portable-contract-sha256 <operator-pin> --qa-root <private-root> --output <new-report-dir>
```

Use the same command in a fresh process with `--visual-capture`. For a pivot plan add `--general-repair --dry-run --pivot-strategy bounds-center`. After review, replace `--dry-run` with `--apply --approve-plan <reviewed-digest>` and select a new output directory. The registry checks the plan and dependency digest again. Moving the package after planning can change the repair digest. To roll back, reopen the original sealed package.

Prepare the QA process as described in [the P02 host instructions](NORMALIZED-CLEAN-HANDOFF.md). Set the private Blender user resource directory and pin the approved Blender executable for a fresh conversion. Browser metadata supplies asset bytes only. The opt-in producer uses the authenticated ephemeral receiver, bounded upload chunks, the pinned converter and the native Clean Import. Its positional invocation is:

```text
mayapy tests/portable_clean_pilot.py export <label> <private-root> <new-case-directory> <trusted-host-manifest> <host-manifest-sha256> <p09-bridge-directory> <owned-or-licensed.glb> <source-sha256>
```

Record the seal hash separately, then move the entire `export` directory to `relocated`. Start a new QA process for the Inspector or the harness's `readback` phase. For the latter append the separately recorded seal SHA to the producer argument list with the phase changed to `readback`. The harness checks that the old directory is absent. The `repaired` phase for the two approved pivot operations also takes the plan digest and the terminal apply report SHA.

Measurements cover shape and transform identity, complete face-to-group sequence, material links, UV sets and corner indices, evaluated and locked normals, world and local vertices, bounds, pivots, hierarchy and transforms. On the tested mixed-material asset, face-corner colors were compared too. The P02 float32 bound applies only to components of evaluated normals. Source custody permits local, embedded PNG BaseColor with the verified P09 graph. Geometry and source conversion must satisfy the upstream Clean gates. Unsupported requests return HOLD. Keep seals in a trusted channel and package directories under operator control.

## Compatibility evidence

The captured TwoParts job completed relocation, inspection, 31-image capture, an approved two-pivot repair and independent readback. Each of the 24 source faces kept its PNG. A separate FaceMaterials fixture used two same-named source materials on one mesh. Each groups six triangles. All 12 source faces kept the correct PNG. The four Khronos props and one KayKit game prop stopped inside Mesh Scout. Rollback succeeded in each case. P03 acceptance is **ACCEPT_WITH_LIMITS**. See [measured results and source hashes](../../tests/evidence/unified_p03_compatibility.json).
