# MAYA-026 · Maya Agent Inspector P01

Use the [MAYA-028 capture mode](MAYA-028-visual-inspector.md) for reproducible images and offline visual hypothesis review.

Run a deterministic inspection of an FBX in a fresh Maya standalone process. It can also plan and verify a mirror bake for an explicitly designated pair of meshes. Names, pivots and other findings retain their own severities after a successful bake.

For object-level repairs on unfamiliar assets, see the [general repair mode](MAYA-027-general-repair-planner.md).

Put this checkout's `scripts/` on `PYTHONPATH`. Run from a shell with Maya's `mayapy`, NumPy and Pillow. Each invocation needs a new output directory.

```text
mayapy -m maya_toolkit.agent_inspector --model Character.fbx --output review-01
mayapy -m maya_toolkit.agent_inspector --model Squid_1.fbx --texture tex.png --source squid_leg_r --target squid_leg_l --history UV_Conflict_Original.json --dry-run --output plan-01
mayapy -m maya_toolkit.agent_inspector --model Squid_1.fbx --texture tex.png --source squid_leg_r --target squid_leg_l --history UV_Conflict_Original.json --apply --approve-plan PLAN_DIGEST_FROM_DRY_RUN --output run-01
```

Omit the optional historical report for a new asset. Inspect the reported issues, action IDs, conditions and rollback before approving a plan. Omitting `--apply` allows diagnosis and report creation only. A changed input file, limb selection, relevant finding, contract or conflict signature changes the plan digest. A digest binds an operator's choice to the plan; the caller supplies authorization. It is not an authentication credential.

**Read the result.** `Agent_Report.md` summarizes the run. `Agent_Report.json` contains the plan, issue records, actions, required checks and verification states. Per-stage UV files contain the original measurements. Only paths listed under `verified_outputs`, relative to `work_products/`, passed the technical checks. An incomplete run may retain diagnostic files for investigation. `TECHNICALLY_VERIFIED` applies to the selected operations; read `issues_after` for remaining review findings. The candidate is unassigned. Visual QA and production have separate states. Dry-run and inspection-only success exit 0. Blocked, stale, incomplete or failed runs exit 2 through the worker CLI.

**What is inspected.**

| Domain | P01 checks and interpretation |
|---|---|
| Geometry | Empty meshes, invalid triangulation, nonfinite or degenerate geometry, nonmanifold-edge review. Uses Maya's evaluated polygon meshes. |
| UV | Snapshot validation and first positive-area overlap per mesh. A complete MAYA-025 analysis classifies a designated writable region, protected reads and actual candidate writes. Source stacking can be intentional. |
| Materials and textures | Per-face material identity and connected surface shader, local file-node paths, and the supplied RGB/RGBA8 BaseColor. Relative file-node paths are checked against the original FBX directory. Missing files and unresolved tiled paths are reported for review. A scene with zero file nodes has zero file-node paths to verify. |
| Names | Duplicate short transform names and default primitive names. Actions on meshes require an unambiguous path. |
| Pivots and transforms | Singular or reflected world transforms, nonfinite pivots and world rotate/scale pivots outside mesh bounds. An external pivot can be deliberate. |

Snapshot validation reports the first invalid condition per mesh and proceeds to the next mesh. P01 supports local FBX, whole-mesh pairs, one UV set/tile, and one BaseColor. It does not evaluate rig semantics, every shader graph, arbitrary file formats, engine mip filtering or production readiness.

**Routing and rollback.** The [execution registry](../../scripts/maya_toolkit/agent_inspector/tool_registry.json) declares three operations. MAYA-025 is read-only. MAYA-024 writes a preview after a fresh clear UV inspection. SQUID-UV-001 is a reviewed copy-edit recipe for one source-model hash, texture hash, direction and measured conflict signature. It reuses the previous implementation and verifies the saved mesh and UV tables after reopening. A different model with the same triangle numbers cannot use it. Unsupported or ambiguous repairs stop for review. Discard the new output directory or reopen the original FBX to roll back. Store a published asset separately if a later workflow explicitly authorizes publication.

**Evidence.** Run `python -m unittest discover -s tests -p "test_*.py" -v`. The [acceptance runner](../../tests/agent_squid_acceptance.py) takes `--mayapy --model --texture --history --output`. This is an explicit test of the pinned copy repair. It launches fresh workers for dry-run, refusal of a stale confirmation and the matching approved plan. A fourth worker injects synthetic defects to exercise the five domains. See the [recorded execution](../../tests/evidence/agent_inspector_p01.json).
