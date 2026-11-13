# V1 native QA and review handoff

The tested payload was installed into three separate local Maya profiles. Each run verified the same V1 edition manifest `54020f7ee2456cc88a3906c9be24e03caf83465797aef847ad83256f3a70b4c4`. The independent reader compared installed Python package bytes with the candidate checkout and reconstructed the hash-chained receipts. The delivery manifest records the exact source commit and tree.

| Run | Observed result |
| --- | --- |
| Codex workflow | 33 external Codex MCP tool calls, 7 committed workflow writes, 2 authored meshes, 7 new faces and 12 vertices. The maximum JSON text result was 882 UTF-8 bytes. Zero model turns. |
| Connection and fault controls in the same run | 35 original main-thread native dispatches, 36 durable intents across all clients. Terminal states were 33 completed, two expected failures and one cancelled before dispatch. A TCP reset before ACK was resolved using the original receipt after exactly one native create. |
| Failed-write rollback | An injected verifier failure after native translation produced a failed receipt. SHA-256 of the complete pre-command and post-undo snapshots matched. The unaffected Maya selection, references, animation, textures, saved files and other mesh payloads passed the scoped checks. |
| Full workflow rollback | Undo of the named QA chunks restored the original snapshot digest `f57b6bcde028a8d91539a854d627cfe86b22a03e1749d783b3b5a131f02ddd96`. The deliberately missing texture was still reported after geometry and material edits. |
| Process death | The controller observed a real new Maya mesh after the durable RUNNING transition, then closed only the owned job before completion. The successor saw UNKNOWN, a held queue and zero recovery dispatches. Saved fixture hashes matched. |
| Manual host | Started with zero grants, denied edits to the inspection client, refused a concurrent installer, revoked the old principal and kept the same session/scene/generation across a new grant and reconnection. The external operator issued a clean stop. |
| Installer | 0.9.0 read edition to 1.0.0, rollback to the original activation and reactivation of the byte-identical V1 edition. The UI imported from the installed profile. |
| Regression | 135 local Windows tests passed. The approved import check covered 44 imported files, 42 protected files and the original 23 registry entries. The GitHub check belongs to the draft PR head. |

The native environment was Maya 2026, API 20260300, Maya Python 3.11.9 and local Codex CLI 0.167.0-alpha.4.1. Codex executable SHA-256 was `83f5c2dd2ac2902e0d96ba5d8ccdd27d513f57df4a9ab73e06a5a518028e9a2f`. The fixture used the Autodesk IK solver data node. Every authoritative run observed one owned P04 loopback listener, zero owned commandPorts and stable peer process/listener snapshots.

Earlier iterations exposed uppercase Maya UUIDs, an unrelated peer listener change before the first run finished and the signed-zero axis drift from xform undo. The original runs remain in the local output directory. The accepted UUID is canonical lowercase on the wire and translated at Maya lookup. Translation writes only its native compound attribute. No tolerances or oracle exclusions were added to conceal the drift.

See [scope and known limitations](ADMISSION.md) and [reproduction and rollback](OWNER-GUIDE.md). A subsequent production trial needs an owner decision and independent architectural acceptance.
