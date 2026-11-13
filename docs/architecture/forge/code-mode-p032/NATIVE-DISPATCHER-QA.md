# P03.2 — Native Dispatcher QA

**UI_GATE_BLOCKED. Prepared scenario is not native proof.**

Offline full repository regression: **90/90 PASS** (44 P01/P02, 40 accepted P03.1, 6 new P03.2 tests), CPython 3.13.15. New tests cover original tick preceding read, suppression on original-tick failure, closed hook retaining original behavior, wrong-thread rejection before native tick, cached client-thread baseline and oracle denial before Maya import. Import integrity and JSON/Python syntax checks also pass. Tests are rerun from the exported source ZIP. These results do not attest UI scheduling.

| Scenario | Existing proof | P03.2 native UI |
|---|---|---|
| Immutable request ID / duplicate suppression / lost ACK | P03.1 offline journal tests | NOT_RUN |
| QUEUED/RUNNING/COMPLETED/UNKNOWN | P03.1 offline transitions; prepared UI driver | NOT_RUN |
| Timeout while fixed native reader is active | Prepared delayed-publication fault injection, not kernel/API interruption | NOT_RUN |
| Queued cancellation / no late dispatch | P03.1 offline tests | NOT_RUN |
| UNKNOWN no automatic replay / recovery | P03.1 offline tests | NOT_RUN |
| Two clients and ownership conflict | P03.1 concurrent local-principal tests; not independent authenticated RPC clients | NOT_RUN |
| Scene/revision or generation change | P03.1 offline tests; UI driver currently tests logical revision invalidation and actual receiver restart | NOT_RUN |
| Preservation: mesh/UV/material/textures | Historical P03.1 limited standalone fixture; no new P03.2 proof | NOT_RUN |
| Animation / references / plugin typed data | Prepared richer oracle and fixture | NOT_RUN |

The prepared timeout injection sleeps inside a trusted reader before result publication; it must not be described as interrupting a long-running Maya API kernel call. The prepared scene-change check increments a logical revision, not an actual UI edit; an actual between-request edit remains an additional required test. The two-client case is two local principals submitting to one in-memory engine, not a new RPC/authentication protocol. These limitations remain even after a future successful timer run until separately tested.

No recovery witness item is queued or challenge sent. Original recovery code is copied unchanged only because original `_tick` imports it, and its mailbox stays empty. The proposed read hook is explicit and separate; no extension was installed in production.

Reproduction after the licensing blocker is independently resolved and rerun approved:

```powershell
py -3.13 -B -m unittest discover -s tests -p 'test_*.py' -v
py -3.13 -B tools/qa/verify_code_mode_import.py
py -3.13 -B tools/code_mode_p032_ui_qa.py --maya '<pinned Maya2026>/maya.exe' --maya-sha256 681191b037059d8c2dd824d8d94584aa3c60051ac6ab50311dd36b3c41989e95 --maya-scripts '<installed scripts>' --discovery '<evidence>/discovery-before.json' --output '<fresh QA output>'
```

`--user-license-context` is a disclosed normal-OS-licensing diagnostic option, not a bypass; it retains the ordinary OS LOCALAPPDATA while preserving Maya profile isolation. Do not retry indefinitely, broaden containment or adopt a working PID to manufacture a PASS. Failure to obtain autonomous evidence keeps integration stopped.
