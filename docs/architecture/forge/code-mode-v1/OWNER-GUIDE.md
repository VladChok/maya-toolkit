# FORGE Code Mode V1 for Maya 2026

This edition runs in a private Windows Maya UI with a freshly created synthetic scene. The operator controls the host lifetime and which Codex client can inspect or model. A 600-second grant can be renewed by enrolling a new client. The host stays alive across disconnects. The durable capacity is 256 distinct intents per fixture session. Start a fresh fixture when that capacity is reached.

## Start the host

Use the repository checkout, Git, Python 3.13, a licensed Maya 2026.3 installation, and an owner-private local directory. The tested executable is the Maya installation at `E:\apps\Maya_2026\Maya2026\bin`. The launcher checks the known Maya, receiver and Companion source hashes before starting. Its private runtime uses an isolated profile, disables default command-port creation and retains Autodesk licensing. A stage created by the P03.2b procedure can be reused.

```powershell
$qaRoot = 'D:\forge-private-qa'
$stage = Join-Path $qaRoot 'private-maya'
$session = Join-Path $qaRoot 'session-001'
$bridge = Join-Path $env:USERPROFILE 'Documents\maya\2026\scripts'
$companion = Join-Path $env:LOCALAPPDATA 'MeshScout\forge-p04\p04'
$runtime = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313\python.exe'
# One-time preparation into new paths on the licensed workstation.
& $runtime -B tools/code_mode_p032b_stage.py --stage $stage --prepare --probe (Join-Path $qaRoot 'first-probe')
# A new output directory is required for each new session.
& $runtime -B tools/code_mode_p032b_run.py --mode v1-session --stage $stage --output $session --bridge-source $bridge --p04-source $companion
```

The foreground launcher supervises its own process tree. Leave it open. In a second shell, set the same variables and wait for `p04-port.json` in the session directory. The launcher installs and verifies immutable editions inside `$session\profile\forge-v1`, checks an upgrade and rollback, then starts the selected edition. No grant exists until the owner issues one.

```powershell
$profileDir = Join-Path $session 'profile'
& $runtime -B tools/forge_v1_install.py grant-inspect --profile $profileDir
# To give a new client controlled modeling, retire the current grant first.
& $runtime -B tools/forge_v1_install.py revoke --profile $profileDir
& $runtime -B tools/forge_v1_install.py grant-model --profile $profileDir
```

A grant allows writes only to objects this client creates in the disposable fixture. The existing reference, animation, geometry, material graph and textures are inspection inputs. The local account and its file permissions form the trust boundary. Keep the session directory private. The grant file contains ephemeral credentials and is excluded from the evidence export.

## Connect Codex

Set these values in a **separate Codex profile**. The example uses forward slashes in Windows paths. Start the MCP server with the selected profile and the operator-issued grant available. The supplied native test uses the installed Codex app-server with a disabled inference endpoint.

```toml
[mcp_servers.forge_v1]
command = "C:/path/to/Python313/python.exe"
args = ["-I", "-B", "D:/forge-private-qa/session-001/profile/forge-v1/releases/1.0.0/scripts/maya_toolkit/code_mode/v1/mcp.py", "D:/forge-private-qa/session-001", "serve"]
startup_timeout_sec = 30
tool_timeout_sec = 30
```

1. Call `forge_health` and check the session, scene, Bridge generation, operations, and hold state.
2. Use `forge_inspect` with `section=summary`, `offset=0` and `limit=3`. Named sections return paged rows. `forge_plan` runs P02 reads and bounded reducers. `forge_details` returns exact retained rows for the matching scene revision.
3. Generate a fresh lowercase UUID for each request. Preview a `primitive.create` with `name=Forge_Block` and `shape=cube`. Submit the returned preview request ID to `forge_apply`, using a new request ID. Use the returned object UUID with `forge_validate`.
4. A fixture material finding can be resolved with a `repair.material` preview and apply. Other typed edits cover absolute local translation, rename, whole-mesh assignment to one of two existing groups and relative translation of map1 UVs.
5. After a connection loss, preserve the local intent directory and reconnect with the same grant. Query `forge_status` using the original ID. A missing receipt, an expired grant, or `UNKNOWN` requires owner reconciliation. Replacing the ID would describe a new action.
6. Use `forge_disconnect` to retire the client, or the owner command `revoke` to revoke access externally. New grants have distinct client IDs and object ownership. Stop the isolated UI with `stop`. The host checks its named undo stack and the saved synthetic fixture before it exits.

```powershell
& $runtime -B tools/forge_v1_install.py stop --profile $profileDir
& $runtime -B tools/forge_v1_install.py status --profile $profileDir
```

The owner command returns a request ID and receipt. If it reports `UNKNOWN`, inspect the named receipt file in the session directory. A stopped or crashed session can be examined with the offline recovery command below.

## Roll back or recover

Immutable editions retain their original source copies, payload SHA-256 manifest and activation history. The installer accepts only new, explicitly initialized fixture profiles. It verifies the existing payload and expected active edition before switching the atomic pointer. A live host owns an exclusive lifecycle lease. A failed verifier or an intervening activation blocks rollback.

```powershell
# Use the history ID for the CURRENT activation printed by install, or in installer.json.
$history = (Get-Content (Join-Path $session 'installer.json') -Raw | ConvertFrom-Json).reactivated.history
& $runtime -B tools/forge_v1_install.py rollback --profile $profileDir --history $history
& $runtime -B tools/forge_v1_install.py status --profile $profileDir
# After process death, inspect the old fixture journal and revoke its client directory.
& $runtime -B tools/forge_v1_install.py recover --profile $profileDir
```

Recovery validates the hash chain under an exclusive lease. It marks incomplete operations `UNKNOWN`, leaves them held and reports their IDs. Inspect the saved fixture, full snapshots and journal before a separate operator decision. New fixture sessions use separate directories. The installed working Bridge and user scenes are outside this workflow.

## Reproduce owner acceptance

Use the same launcher with `--mode v1` for the offline Codex workflow, then `--mode v1-crash` for a distinct single-use directory. The crash run terminates only its pre-contained child after a real geometry change and before its durable completion. For the manual mode run `tools/forge_v1_operator_qa.py SESSION` from a second shell against a new session. It exercises grant, revoke, reconnection and clean stop. Use `tools/forge_v1_verify.py SESSION --source .` for each finished run. The verifier reads snapshots and receipts independently of Maya and the MCP gateway.

The full Windows regression command is `python -B -m unittest discover -s tests -p "test_*.py" -v`. The import-integrity command is `python -B tools/qa/verify_code_mode_import.py`. The repository Windows CI runs both. Native QA additionally requires the pinned licensed installation. Source and redacted evidence archives can be created with `tools/forge_v1_package.py NEW_OUTPUT REGRESSION_LOG WORKFLOW_RUN CRASH_RUN MANUAL_RUN`.
