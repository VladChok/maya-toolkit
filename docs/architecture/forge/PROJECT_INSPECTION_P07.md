# Read-only inspection of project assets

Use the project adapter when an artist asks for a model check. The source project provides the model identity, custody record and stage-specific meaning of a result. FORGE supplies a separate Maya process and the same MAYA-026 scanner and MAYA-028 capture used in RC01.

| Identify the input | Project entry point | Result scope |
|---|---|---|
| Successful LGS job, independently pinned receipt and recorded cleaned.glb | `lgs.py forge inspect` in local-generation-studio | Generated shape, producer dimensions, original job inventory |
| Registered SID P02 library delivery, part ID and geometry GLB | `3d-lab/scripts/sid_forge.py` in Sid_profile | Static part, documented socket and bone, measured placement in explicit coordinate frames |
| Sunshine 23 P04.2 HEAD_BEARD_01 with its reviewed project records and original LGS job | `tools/forge/inspect_part.py` in roblox-character-pipeline | Diagnostic of the generated head. R6 fit, authoring, rig and Studio import have separate gates |

Use the specific consumer record if both LGS and Roblox describe a job. LGS remains the producer. A standalone filename cannot establish SID or Roblox membership. Request the job or library receipt if its owner is ambiguous. The project reports list eligible operations; this mode proposes no executable repair. Artist intent is a separate decision.

## Run the shared command
Use the pinned RC01 Mesh Scout checkout with this Toolkit branch, isolated Maya 2026.3, and absolute local paths in the operator-owned RC01 host config. Point the controller Python's PYTHONPATH to this Toolkit's scripts. The project-facing API accepts the source path, externally verified SHA and host config. It invokes the same CLI, checks the committed journal again and returns paths/pins for Project_Diagnostic.json, Agent_Report.json and the diagnostic image package.

~~~powershell
python -m maya_toolkit.forge --config "$qaConfig" diagnose "$staticGlb" --source-sha256 "$sourceSha256"
python -m maya_toolkit.forge --config "$qaConfig" status "$jobId"
~~~

The original P07 diagnostic profile accepts one static, embedded, image-free GLB mesh, one indexed triangle primitive, authored positions and normals, optional UV0, optional constant PBR factors, and a single node with optional rotation and translation. For one embedded BaseColor with the supported sampler, see [P09 material diagnostics and portable readback](PROJECT_BASECOLOR_P09.md). Use existing sealed-scene flows for their other supported textured profiles. Other formats, network dependencies, skins, morphs, unknown attributes or multiple primitives stop here. A separate receipt or approved path never grants permission to execute content from GLB metadata. Shader preservation and rig interchange need additional proof.

The pinned Mesh Scout converter runs headlessly with clean disabled, on an isolated diagnostic copy. The run records its FBX and material manifest. Both the Agent Report and Visual Package contain the hash of the converted FBX and the hash of the original GLB. Source triangles are compared with world-space Maya face corners; counts, ordered indices, normals, UVs, bounding box, transforms, pivots and observed material assignments are reported separately. Use the provided fields when assessing scope. A verified package can contain blocker findings about the asset.

## Visual evidence and permissions
A mesh with UVs uses the existing 31-image format. If both the source and the Maya reader find zero UV corners, the project-only `project-no-uv/1` format contains 30 genuine camera frames, a contact sheet and an explicit unavailable UV record. It must be opened with `open_package(directory, project_diagnostic=True)` and checked against the project's independent pins. The ordinary RC01 reader preserves its full UV-layout requirement. Six textured views can show the constant shader or diagnostic fallback for an unassigned material. They do not demonstrate the presence of a painted texture.

`DIAGNOSTIC_VERIFIED` confirms the report and bound captures for that input. G1, G3 and G4 apply. The READ/DIAGNOSE-only job has no repair or asset-delivery capability. `export` and `repair` refuse it; `resume` never changes mode. Diagnostic rollback revokes the local journal. Original assets, producer workflows and working Maya preferences are outside the write scope. See the three project adapters for their receipts and the independent P07 report for the observed limits.
