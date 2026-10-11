# V1-I1.2 — BROWSER QA ENVIRONMENT RECOVERY

**FROM:** Friday  
**TO:** Browser QA / Test Infrastructure worker  
**TYPE:** Restore test execution capability, then run the existing bounded acceptance  
**STATUS:** ISSUED / ENVIRONMENT-ONLY / PRODUCT TAKE=0  
**Implementation pin:** `ba09c7262227e3edc922094c78adb87579da3fe3`

## Recorded blocker

The independent QA worker reports **zero dynamically executed scenarios** because both available browser launch paths failed:

1. Local runner: `helper_unknown_error: setup refresh had errors`.
2. Browser tool: `failed to write kernel assets: The system cannot find the path specified. (os error 3)`.

These messages are not product defects. Neither the original implementation tests nor static screenshot review count as independent dynamic acceptance.

Friday gate remains:
- UI Architect: **CONDITIONAL ACCEPT**, 43 PNG independently inspected, 0 WebM reproduced.
- P2-01 Verification location: **DEFER**.
- P2-02 pointer Show all focus cue: **DEFER**.
- Independent dynamic QA: **REQUIRED / BLOCKED**.
- Merge into `main`: **BLOCKED**.

## Ordered recovery procedure

1. Collect exact OS/runtime environment, runner invocation, working directory, full stderr/stdout, relevant environment variables **redacted** and runner version. Locate the failure stage (setup refresh vs. browser process launch vs. asset directory write). Do not guess from the abbreviated error.
2. Check filesystem availability and writable temporary/artifact directories, permissions, path existence, available disk space, executable resolution and browser binary availability. Use a harmless file-write probe in a dedicated temporary test directory.
3. Run a minimal independent browser smoke outside ToolVault: start Chromium (or supported equivalent), load a static local page, take one screenshot, close. If this fails, stop with infrastructure diagnosis. Do not change Inspector.
4. If cloud/browser runner remains blocked, use a **local isolated Playwright runner** on a clean checkout of the pinned commit. Existing evidence capture scripts and tests may guide commands, but do not claim they are independent observations if merely replayed. Avoid live Registry and credentials.
5. Once the minimal browser smoke passes, execute the exact bounded scenarios specified in `handoffs/V1-I1-2-FRIDAY-DYNAMIC-ACCEPTANCE.md`. Capture fresh evidence and reproducible commands, separating new observations from author evidence.

## Pass / fail reporting

- **ENV READY** only when the independent runner has actually launched a browser and captured a test image in its own environment.
- **ENV BLOCKED** when both pathways still fail; include error output, minimal reproduction and which layer fails.
- **DYNAMIC ACCEPT** requires successful live execution of the critical Inspector scenarios without new P0/P1.
- **DYNAMIC FAIL** requires specific reproduced product defect.

## Constraints

- **No edits to product code** (`registry-app.js`, CSS, P12, backend, schema, or test expectations).
- **No changes to `main` and no merge.**
- Do not reset/delete existing evidence or rewrite implementation history.
- Environment-only remedies require explicit paths, reversible steps and a brief change log.
- Do not introduce a new redesign or conflate static review with dynamic interaction evidence.
- **TAKE=0 on product.** Return an environment diagnosis and the independent QA result to Friday.
