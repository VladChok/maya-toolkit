# P03.2 — UI Timer QA Report

**HOLD / AUTONOMOUS_TIMER_NOT_VERIFIED**. No manual fallback.

| Attempt | Result | Interpretation |
|---|---|---|
| Initial prelaunch | tasklist access denied | No Maya launched; enumeration replaced with read-only Windows Toolhelp |
| ui-qa-r2 | Maya exit 251, no UI/bootstrap evidence | Restricted launch ended before the experiment; not a timer result |
| ui-qa-r3 | Maya exit 253, ADLSDK_STATUS_LICENSE_CHECKOUT_ERROR | Normal desktop launch failed during licensing, isolated LOCALAPPDATA |
| ui-qa-r4 | Maya exit 253, same checkout error | Existing OS user licensing context, isolated MAYA_APP_DIR; same blocker |

For the three Maya launch attempts, the original working Maya PID remained 44748, its listeners were unchanged, each owned child exited, and all three copied installed source SHA256 values matched before/after. These are external process/socket/source checks, **not an assertion that the working scene contents were inspected**. The working process was never contacted. Selected installed source discovery (17 files) also matched before/after.

| Required observation | P03.2 result |
|---|---|
| Original MTimerMessage callback registration in UI | NOT_RUN: Python bootstrap not reached |
| Autonomous execution / normal UI idle | NOT_VERIFIED |
| Maya API only on native main thread | OFFLINE_GUARDS_PASS; native UI proof NOT_RUN |
| Actual UI close / callback cleanup | NOT_RUN; early child process exit and OS cleanup observed only |
| Receiver stop/restart and stale callback suppression | NOT_RUN |
| Production Bridge conflict | No changes observed in source hashes and original listener ownership; live identity/scene state not queried |

No timer function was manually invoked to produce replacement evidence. No screenshot, fixture, UI event stream or native read receipt exists for these failed starts. The final source harness includes reviewed-by-tests thread guards added after the failed attempts and was not subsequently run in UI; no native validation is attributed to that frozen version.

Full application stdout logs, host receipts, bootstrap files and listener samples are in evidence. Licensing diagnostic caches/credential directories and user profile files are excluded from the delivery. Only the observed checkout code is attributed; the logs do not prove whether licensing, account context, helpers or one-process containment caused it. No global license change, extra helper permission, user-scene interaction or production Bridge workaround was used.

**STOP:** do not integrate. Resolve normal licensing for a separately owned UI instance without touching the working scene, review containment implications, then explicitly rerun this gate. P03.1 standalone manual callback proof remains separate historical evidence.
