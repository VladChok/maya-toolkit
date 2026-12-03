# FORGE V1 + T3 Local LLM — READY_FOR_OWNER_TEST

Candidate under test for Maya was PR #38, commit `b44a13ac5ddd3cbc76957c32d4ed05612385c357`. No changes were needed in its Python package, transport or original main-thread dispatcher. The new candidate adds the Windows launcher, isolated model adapter, acceptance driver, verifier and owner instructions. Production remains on hold.

| Test | Observed outcome |
| --- | --- |
| Owner acceptance | Original V1 edition in fresh licensed Maya 2026.3 UIs. Each acceptance made 23 Codex MCP calls. The host also refused a modeling preview under a read-only grant and refused an unsupported bevel. A reconnected client observed the original receipt and the host denied the revoked client. Under a new modeling grant both cube and plane were moved, assigned the fixture material, UV-translated and validated. 7 new faces and 12 vertices. Undo reproduced the baseline of each session. Saved scene, reference and texture hashes matched. |
| Direct compatibility | T3 OpenCode connected to the 10-tool V1 MCP service. Devstral submitted `summary` as a request UUID on an inspection call. A separate native Ollama probe returned a real structured tool call. |
| Adapted T3 workflow | Three completed T3 turns on independent fixtures. Each turn included ten successful structured function calls and eight native operations. Health and plan are control operations. The first two runs had detailed project instructions. For the third, the model derived steps and coordinates from the user request. It attempted one premature preview, saw the denial, recorded a plan and completed the workflow. No native intent was admitted for that denial. |
| Ground truth | The original main-thread dispatcher recorded one execution per native request. The final mesh has 6 faces and 8 vertices at [2,0,0]. P032_SG covers all 6 faces. The native validation response records map1 and one shell. Full undo restored the original scene. |
| Uncertainty | Fresh separate Maya process stopped after a real edit before its terminal receipt. Successor recorded UNKNOWN, held the queue and dispatched zero replay operations. Unit tests use the real V1 SessionClient intent logic to simulate a lost ACK and reconnect through both status and duplicate apply. |
| Scope and cleanup | Grant issued only to a fresh disposable session. Unauthorized operations and cross-principal handles refused. Each temporary model endpoint bounds local messages and rejects calls outside its model-visible allowlist. Final confirmation also revoked the principal explicitly, checked denial and released its private T3 process tree. |

## Local installation

The final launcher verified the 90 reviewed runtime and bootstrap files against the source tree of PR #38. The canonical manifest SHA-256 is `d6af90a592a8d4559d6daae5b54f96a0c109978b5e17b867410398cc4643acd4`. The final Codex acceptance snapshot before modeling and after Undo was `7ae5e853719c5690dafc5268f24d62c09301cef1b8b5406767df1a2feb62bd93`. The regression ran 144 tests. The import verifier checked the 44 approved files, 42 protected files and the 23 original registry entries.

| Component | Observed version or SHA-256 |
| --- | --- |
| Maya 2026.3 | Product 26.3.0.3310, API 20260300. maya.exe `681191b037059d8c2dd824d8d94584aa3c60051ac6ab50311dd36b3c41989e95` |
| Maya Python Bridge | mesh_scout_maya.py `e151c3a76b83e3fc14a85deded3e0912148639b0e1646d72dc2a9bf0b3ff240c`. Companion server and adapter, installed receiver and recovery hashes are in owner-pins.json. |
| T3 | T3 Code (Beta) 0.1.8.0. Executable `08c88508634ae5b1d77e9a9c2f65793ad9fba2d844b4b5a4382b4d14382e8cfc`. Server archive `020e467c9be0cadd297a7295ef0deeeb02690d6a1d3cc1f6dbb45d6076a39051` |
| OpenCode | 2.2.7. Executable `e06a04f8ec2cbaab32262e9af1474975228a5e8d9ae516da67ac4d1cf0bade8a`. Local provider uses @ai-sdk/openai-compatible with Ollama. |
| Ollama | 0.40.16. Executable `4ccefcbfecc50fb6526471adabbc20869dd614e29e351120b15083cb174b0b8a`. The test contacts loopback on port 11434. |
| Model | Local devstral:24b, 23.6B Q4_K_M, digest `9bd74193e93935e9d8564d88607b220a9d341c4a36b748cffcbd9ad4f47a9ca9`. Tool support observed in ollama show, a direct probe, and actual T3 turns. |

## Measurement

| Run | T3 wall clock | Time in model requests | Model requests | Input tokens summed | Output tokens summed | Largest single prompt |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| First end-to-end with explicit plan | 88.814 s | 83.502 s | 9 | 68,572 | 352 | 8,236 |
| Repeat with explicit plan guidance | 44.705 s | 39.431 s | 9 | 68,498 | 347 | 8,220 |
| Owner phrase with model-derived plan | 159.853 s | 153.742 s | 11 | 83,484 | 498 | 8,291 |

The model endpoint counted Ollama's streamed usage and actual tool-call IDs. OpenCode independently recorded their input and output, and the host journal recorded native state transitions and verified results. The input sum counts history repeated between engine requests. The loaded context reported by Ollama was 16,384 tokens. The final SHA-256 of the restored owner-phrase snapshot was `2aee2795fb68db5af0168132b3cd0148b10505b554257d36a7c1aa290bdc85eb`.

## Limits and earlier failures

T3 was exercised through its installed CLI and private server. Its Electron typing interface was outside the measured path. The provider still advertises ambient T3 tools internally. A separate local endpoint projects the allowlist before Ollama sees the request and validates structured calls before forwarding the response to OpenCode. It never generates calls on the model's behalf. The MCP view only resolves short handles and uses the existing V1 client to commit a prior preview.

A preliminary long-lived UI ended with Windows code 0xC0000409. That run had no durable scene-operation row. Its obsolete clients were revoked offline. The cause of that process exit remains unconfirmed. A subsequent preliminary model turn stopped after confusing a preview with an object, without dispatching a write. Explicit preview stage, a typed next-call hint and a recorded plan were tested in fresh sessions. Owner acceptance and all three included successful T3 runs preserved peer Maya processes and listeners.

The model's short natural-language report is preserved verbatim. Its validation scope is limited to this authored mesh. UV overlap, self-intersection, arbitrary modeling requests, existing user objects, production installation and other models remain outside acceptance.

[Owner commands and rollback](OWNER-T3-RU.md)
