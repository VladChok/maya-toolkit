# FORGE P09: inspect a static part with an embedded BaseColor

Use the existing `diagnose` command on an immutable GLB with a digest from its producer. Keep the producer's attachment manifest with a SID part. This route issues a diagnostic package; it does not approve the model for assembly or enable repairs.

```powershell
python -m maya_toolkit.forge --config $qaConfig diagnose $asset --source-sha256 $producerSHA
python -m maya_toolkit.forge --config $qaConfig verify-diagnostic $jobID $relocatedSceneDirectory
```

Use the existing isolated Maya 2026.3 RC01 config, the Toolkit scripts on PYTHONPATH and [Mesh Scout #19](https://github.com/VladChok/mesh-scout/pull/19) or its tested descendant [#20](https://github.com/VladChok/mesh-scout/pull/20). To pin the config too, place `--config-sha256 <operator-pin>` before the subcommand. Use the returned job ID, and find its `material_scene` directory in the artifact map. Copy that directory intact before the second command. Verification requires the original verified job, original source and matching config. The clean and PBR preserve profiles retain their existing allowlists; do not remove a sampler to force an input through them.

The profile accepts one static indexed mesh and one opaque material, unmultiplied embedded RGB/RGBA PNG on TEXCOORD_0, LINEAR magnification, LINEAR_MIPMAP_LINEAR minification and REPEAT on both axes. Omitted glTF wrap fields mean REPEAT. No URI, other sampler, UV transform, additional material/texture, vertex colour, rig or shader extension is accepted. The portable diagnostic is limited to 20,000 vertices and 40,000 triangles. It keeps the converter's own connected Phong shader and one file node, verifies every face and checks source normals, UVs and world-space corners. It is a BaseColor diagnostic, not a validation of the full source PBR shader.

On import the original file plug is connected to the pinned PNG, in sRGB, with the native Mipmap filter. Capture uses the bound file for all six textured views. Before preview overrides, the worker seals the mesh and its actual shader as `Scene.mb` beside `Source.glb`, `BaseColor.png` and `Contract.json`. It deliberately stores no physical texture path in the MB: opening that file alone in the GUI does **not** produce a verified or rebound scene. The public verifier opens private copies with references and script execution disabled, rebinds only the declared PNG, and rechecks all geometry, material assignments and node identities in another process. Evidence includes the actual native filter and the SHA-256 of the PNG and the MAYA-028 package. Cross-renderer mip selection and artistic appearance remain NOT_VERIFIED.

The project Python API `maya_toolkit.forge.project.inspect_asset` returns the same evidence and adds `material_scene`, `material_seal`, `material_readback`, `basecolor_sha256` and `project_material` for this profile. Use `rollback JOB` to revoke that job. `verify-diagnostic` then refuses even an unmodified external copy. Rollback does not delete copies held by the artist.

Runtime reference: the unchanged P08 SID elbow (`ebc7096e5c13fe7efd8f046215228c755a23490596dfa4cfccf07459dfaf4803`) yielded 31 views/passes including the UV sheet, with 168/168 faces bound to `P01B_sleeve` and PNG `ef8fa656119b859e3b2e7de4d87f40853090d890049370977dbe182f67722e0f`. Independent readback verified all 504 UV corners (max error zero), vertex identity and native normals (min dot 0.999999879). Runtime coverage is Windows/Maya 2026.3 with the pinned loader; other versions and source profiles require independent validation.
