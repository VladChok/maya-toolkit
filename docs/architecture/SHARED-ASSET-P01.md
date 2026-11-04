# Shared Asset Contract P01

The [normalized Clean Maya scene handoff](NORMALIZED-CLEAN-HANDOFF.md) extends this adapter with an independently verified native scene input to MAYA-026/027/028.

Use this read-only file adapter between a Mesh Scout Clean Import job and the existing MAYA-026/027/028 workers. It covers one static GLB, one mesh, one material and one local BaseColor PNG from the P09 converter. The repair registry and the original receipt retain their own contracts.

1. From a trusted job, record SHA-256 for the original disk receipt, GLB, working GLB, FBX, material manifest, weld report and PNG. Store those seven relative paths in a local manifest's `pins` map. Also record `job_id`, `source_provenance`, `bridge_source`, `toolkit_base`, `mayapy_sha256` and `maya_exe_sha256`. Keep the manifest's own digest separately. Preserve the job at `<private-root>/intake/<job UUID>/`.
2. The opt-in evidence harness uses the specific owner-created P01 capture. In a trusted shell set `PYTHONPATH` to this checkout's `scripts`. Run the following command with operator-selected paths and a fresh output directory directly under the private root. The optional dependency directory holds only a previously installed, mayapy-compatible PIL package. Never point it to global site-packages.
3. The harness initializes fresh Maya 2026.3 standalone processes. It checks executable and Bridge digests, plugin availability, workspace, batch mode and autosave. It submits preserved capture bytes to an authenticated ephemeral receiver and uses the already pinned converter FBX. It exercises actual Clean Import, inventories the native result and independently runs Toolkit's scan, capture and general dry-run on the converter FBX. Input from a web page cannot choose a script, executable or repair. The fixture allowlist bounds native execution. Arbitrary native assets require their own security review.
4. Link the reports with the second command. The record contains the immutable receipt digest, source and derivative digests, clean scene identity, coordinate frame, material, measured agreement, reports and package ID. The join reads all 31 PNGs. The verified manifest is the trust anchor. Hashes record provenance inside a trusted private job directory and do not authenticate a malicious local author of fresh evidence.

```text
python tests/mesh_scout_pilot.py --job <private-root>/intake/<uuid> --manifest <manifest.json> --bridge <pinned-p09-payload-maya> --mayapy <trusted-mayapy.exe> --qa-deps <private-PIL-parent> --output <private-root>/validation
python -m maya_toolkit.shared_asset --job <private-root>/intake/<uuid> --manifest <manifest.json> --manifest-sha256 <independent-sha256> --run <private-root>/validation --output <private-root>/SHARED_ASSET_CONTRACT.json
```

The adapter creates a complete, new JSON record. An evidence-backed HOLD writes the diagnostic and returns exit 2. Missing/invalid evidence returns exit 2 without creating a record. Existing destinations are preserved. A reviewable plan still requires independent operator approval through the existing Toolkit digest mechanism. The adapter has no apply or publish mode. Rollback for the adapter is to discard its own private output.

On the tested capture, Mesh Scout's clean scene reproduced the receipt. The converter FBX retained eight vertices, 12 faces and the UV fingerprint. Its position and the live per-face BaseColor binding differed. The standalone planner refused TRS normalization on the textured shader. The resulting state was `HOLD_REPRESENTATION_MISMATCH`, with zero actions. The source adapter and read-only diagnostic boundary were exercised; this fixture produced no accepted repair or reopened repaired scene. Capture does not establish artistic acceptance.
