# P03.2 rollback and hold

No production installation or merge occurred. Existing Maya PID/listeners and installed sources were observed unchanged. No user scene was opened or inspected.

1. Only the launcher-owned child belongs to the P04 Job Object. Closing it releases that child; never attach/kill a working Maya PID or production port.
2. All attempted GUI children exited. The intended successful close path would remove child-only callback through original Bridge.stop and close the journal from kMayaExiting; **this path was not exercised**.
3. Keep failed launch stdout, host receipts, listener samples, source pins, branch, source ZIP, evidence ZIP and rollback bundle. Preserve the licensing failure as HOLD.
4. Profile/temp/bootstrap and fixture files are scoped to the QA output. Do not delete global Maya preferences, license stores, shared pairing files or installed releases. The existing-user licensing trial changed only a child environment variable, not a license configuration or credential.
5. Abandon the candidate by switching away from experiment/forge-code-mode-p032, retaining evidence. Any future integration needs a reviewed PR and reviewed revert; no automatic merge or installer is supplied.
6. Do not steal P03.1 journal ownership or replay UNKNOWN requests. Resolve original receipts and dead-owner evidence first.

STOP GATE: FRIDAY reviews this blocked evidence before another native run or next integration stage. The task does not authorize repairing licensing or weakening isolation to obtain a PASS.
