# Normalized Clean Maya scene handoff

For the portable multi-mesh compatibility pilot, see [Portable Clean package](PORTABLE-CLEAN-P03.md).

P01's converter FBX precedes Mesh Scout's static bottom-center normalization and construction of the native BaseColor graph. P02 transfers the result of Clean Import as Maya Binary. Its supported scope is the existing P01 owned static GLB with one mesh, one material, one UV placement and one local PNG on Windows / Maya 2026.3. The original FBX diagnostic path continues to work.

The producer runs in a new, disposable mayapy process. It binds all seven P01 inputs, checks the actual receipt and verifies that the new nodes belong to that import. It copies the original image bytes into the package and repoints only the existing file node, preserving its verified color space. It checks the native scene against the in-memory baseline and writes the seal last. The package contains the original job, fresh receipt, scene, image, source manifest and baseline. Record the seal's SHA-256 through the trusted local launcher after the producer exits. This pin is the authority to open these specific native bytes. A hash supplied by a web page is not an operator pin.

Use the P01 harness with the existing owned intake and a new output directory. The validated converter output is reused to build the clean scene only in the producer.

```text
python tests/mesh_scout_pilot.py --export-normalized --job <trusted-job-dir> --manifest <inventory> --manifest-sha256 <independent-pin> --bridge <p09/payload/maya> --mayapy <approved-mayapy.exe> --qa-deps <private-PIL-parent> --output <new-package-dir>
```

For each read, start a new mayapy with its own QA root. Create profile, workspace, local and temp subdirectories, set TEMP/TMP and LOCALAPPDATA to them, and launch from workspace. Set MAYA_APP_DIR to profile, MAYA_SKIP_USERSETUP_PY=1 and PYTHONNOUSERSITE=1. Clear inherited MAYA, PYTHON, QT and MESHSCOUT overrides first; expose only this checkout's scripts and the approved mayapy-compatible Pillow directory via PYTHONPATH. The runtime checks the approved mayapy and companion Maya binary, API, batch mode, actual profile/workspace and disabled autosave. Use a new report directory for each invocation.

```text
mayapy -m maya_toolkit.agent_inspector --model <package>/Normalized_Clean.mb --clean-contract-sha256 <operator-seal-pin> --qa-root <this-private-process-root> --output <new-report>
```

Use the same invocation with --visual-capture or --general-repair for separate capture and dry-run processes. Native input excludes explicit texture overrides and mirror requests. Opening verifies source custody, receipt, MB and PNG digests, then opens a private staged copy with script nodes disabled and references unloaded. It compares DAG identities, transforms and pivots, world points, ordered UVs, normal IDs/locks, smoothing and actual per-face shader assignments. It follows shader and placement connections and checks texture bytes, path and color space. The diagnostic package therefore samples the real material.

The package uses an absolute verified texture binding. Moving it requires a freshly sealed export at the new location. The trust boundary is an operator-controlled local job and approved producer; it does not cover arbitrary native scenes or hostile processes with write access to the QA directory. Geometry, UV, normal indexing/locks and material data are compared exactly. Maya Binary readback of evaluated unit normals is checked within one binary32 epsilon per component. Measured maximum on the pilot cube was 2.14e-8. Source and reopened bounds both start at zero centimetres on Y.

The optional QA harness tests a second native file with a default transform name. After verifying the pristine scene it introduces only that name on a disposable copy, verifies the exact delta, and replans on an independent reopen. Apply requires a matching operator-reviewed plan digest and the existing MAYA-027 executor. A final fresh process checks the resulting MB against the original baseline allowing only the approved rename. Discarding a fixture run is the rollback. Preserve the package and PNG while any saved MB still refers to them.

See tests/normalized_clean_acceptance.py for the readback, control, plan, deny, apply, reopen and negative cases. It accepts only its fixed QA phases. Tests do not grant approval for a future repair.
