# ToolVault W1-A — Windows QA summary

**Status: PASS WITH CONDITIONS**

Pinned commit `2d12d361726f7fb79c6255a7372b59eff2c59f01` was tested on Windows 10 Pro 19045, Python 3.13.15, and NTFS. All **32/32 Windows-only tests passed** (19 walker/ABI, 13 generation-store/NTFS). The definitive full Python suite passed **248/248**, with **0 FAIL, 0 ERROR, 0 SKIP**.

An initial Windows clone with global `core.autocrlf=true` changed a digest-checked LF fixture to CRLF and caused two read API failures. A fresh byte-preserving clone at the same SHA passed. The passing full-suite log also contains four non-failing loopback socket tracebacks during browser tests. These observations are documented in [the full report](WINDOWS-TEST-REPORT.md).

No product or test source was edited, and the dedicated temporary directory was empty after execution. The W1-A backend gate is ready for Friday’s review, subject to recording the checkout configuration and diagnostic socket logs. PR #2 remains draft; this QA result gives no merge approval.
