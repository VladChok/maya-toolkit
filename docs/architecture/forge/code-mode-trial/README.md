# FORGE Code Mode · P03.6 to P04

Engineering handoff for independent review of an isolated read-only trial candidate. Production admission, working Maya installation, and merge are on HOLD. A trial installation and access to any user scene need separate authorization. Earlier FRIDAY decisions at 648de2d cover P03.2b–P03.5 only. [Previous decisions](https://github.com/VladChok/maya-toolkit/pull/36#issuecomment-6853532124)

| Stage | Source tested | Evidence and recommendation |
|---|---|---|
| P03.6 | bdc43bacbe03aae8bd9ace82292f2b4766b0379e and 22358296ce74c51c003eede6099238211d3e1327 | [Admission and source pins](ADMISSION-RECOVERY.md). Review read-route startup, durable identities, explicit grants, revocation and authority limits. |
| P03.7 | 5cfe0eaeb6e7691348b561703557670cb3278f30, 321188e6b38275f77231cf131ff07b3477c580db and 49d6ca23157aa9f2101b0b40c1df039f599b2370 | [Recovery and native process death](ADMISSION-RECOVERY.md). Review OS lease, durable UNKNOWN, receipt access, preservation of dirty owner metadata and no-replay evidence. |
| P03.8 | 1bad93a0809ce2d360fca734d52566ee3e95bbfc | [Fixture and oracle scope](SCENE-QA.md). Review the measured domains of the synthetic scene. |
| P03.9 | 5162807ddaf662d658ebad49ebb0033c660381c4 and 22358296ce74c51c003eede6099238211d3e1327 | [Codex benchmark](BENCHMARK.md). Review measured output and latency, and the unmeasured model-context fields. |
| P04 | 321188e6b38275f77231cf131ff07b3477c580db | [Modeling proposal](P04-MODELING-DESIGN.md). Six proposed capability names remain denied. Review design only. |

Final integration source `ed21b9e5cc455c8fee1fc7f527c998efebd7743b` also passed original P04 response-byte equivalence and a full enrolled Codex/Maya benchmark. Its individual receipts and the earlier trials retain their distinct source identities.

The engineering review target is READY_FOR_PRODUCTION_TRIAL_REVIEW for this isolated candidate. [FRIDAY accepted P03.6, P03.7 and P03.8 with limits](https://github.com/VladChok/maya-toolkit/pull/36#issuecomment-6854420564) at b3ca50d1. That review excluded later enrollment, native process-death evidence, P03.9 and P04. The installed Host/Bridge, existing users and installed ToolVault are outside the trial. The import receiver in native QA is a fixture double. Read operations, HTTP service, Maya dispatcher and its timer are native. See [rollback](ROLLBACK.md), [machine receipts and snapshots](evidence), and [Draft PR #36](https://github.com/VladChok/maya-toolkit/pull/36).

For reproduction use the stage-pinned commits and the P03.2b private runtime instructions. Run the Windows Python suite with `python -B -m unittest discover -s tests -p "test_*.py" -v` and `python -B tools/qa/verify_code_mode_import.py`. Run `tools/code_mode_p037_recovery.py` against a new private output folder, and `tools/code_mode_p032b_run.py` against a licensed, previously validated staging copy with an unused output folder and respectively `--mode admit`, `crash`, `complex`, or `codex`. The launcher requires the operator-selected pinned source directories for P04 and Maya. Run `tools/code_mode_p03_verify.py` against each result. Run `tools/code_mode_p035_measure.py` with the offline pinned tokenizer. The private profile and vendor runtime are excluded from the handoff.
