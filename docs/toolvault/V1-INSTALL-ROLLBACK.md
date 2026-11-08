# ToolVault V1 candidate — isolated setup and rollback

This is a review candidate, not a production installation. Real Maya 2026.3 acceptance is blocked until [the runtime gates](V1-BASELINE-AND-GATES.md) are met and FRIDAY separately authorizes the bounded run. Do not execute the historical isolated Maya runner merely because it exists. Do not run these steps in the owner's working Maya profile.

## Reviewed source and dependencies

Use the exact reviewed commit of `codex/toolvault-v1-completion`. It combines Native EXP-01/W3.2 and the C.4 output-precedence branch; the [baseline packet](V1-BASELINE-AND-GATES.md) records their exact source SHAs. The existing Graphite Registry remains a separate read-only catalog. The local panel does not publish real source bytes or execution through HTTP.

The panel uses Maya's bundled Python 3, `maya.cmds`, `maya.mel`, `maya.OpenMayaUI`, PySide6 and shiboken6. Do not pip-install alternate Qt packages into Maya. Ordinary CPython unit tests, offscreen Qt tests and browser tests are not Maya compatibility evidence.

The candidate also corrects the dormant Native `.mod` condition to `MAYAVERSION:2026`, matching [Autodesk's module description syntax](https://help.autodesk.com/cloudhelp/2026/CHS/Maya-DEVHELP/files/Distributing-Maya-Plug-ins/DistributingUsingModules/Maya_DEVHELP_Distributing_Maya_Plug_ins_DistributingUsingModules_ModuleDescriptionFiles_html.html). The file is not installed by this work; actual module loading remains a separate runtime check.

PR [#2](https://github.com/VladChok/maya-toolkit/pull/2) was inspected as a source reference only. At this audit it is open Draft, base `main` `ef08c952affb1ed90a236ccdf4fe995775ed54b1`, head `codex/toolvault-v1-i1-2-inspector` `2d12d361726f7fb79c6255a7372b59eff2c59f01`, 30 commits and 564 changed files. Its description explicitly separates synthetic Inspector acceptance from the cumulative full-stack gate. It was not merged as a unit.

## Manual isolated setup after authorization

1. Satisfy the independent review, disposable account/VM, startup-input suppression, monitoring, watchdog, before/after receipt and bounded authorization conditions. Keep the owner's scene, library and profile inaccessible to the probe account.
2. Copy the reviewed checkout and separately reviewed fixture bytes into the authorized disposable environment. Record their commit and SHA-256 values in the evidence packet. Preserve the originals unchanged.
3. Create a fresh absolute ToolVault state path on a local fixed drive, outside Maya preferences and outside the script library. This path is independent of `MAYA_APP_DIR`. It stores ToolVault settings only; it is not a general isolation boundary.
4. Start only the explicitly authorized Maya executable under the accepted containment. In its Python Script Editor, after replacing the two example paths with the approved paths, run:

```python
import sys
sys.path.insert(0, r"C:\ToolVault-QA\reviewed-checkout")
from toolvault.maya_local import panel
panel.show(profile_dir=r"C:\ToolVault-QA\state-v1")
```

No module, shelf, userSetup, plug-in, hotkey or workspace is installed by this command. Repeating `show()` focuses the existing valid panel. `panel.close()` closes and deletes it. The local panel itself has no execution child process. The optional **Graphite Registry** button invokes the separately configured Native catalog adapter, whose read-only server and quit hook have their own runtime matrix. The panel records the identity of a server instance it creates, including a fresh instance whose browser opening fails, and closes only that instance when the panel closes. An already open or subsequently replaced catalog remains owned by its original caller. Missing Registry configuration produces a message; it does not grant a local execution path.

## Discovery, review and execution

Choose a local scripts directory and explicitly confirm trust for discovery. This is permission to read candidate files, not permission to execute them. Symlinks, junctions/reparse points, network paths and unsupported file types are rejected or skipped; bounded enumeration can stop when its limit is reached. A `.py` or `.mel` file is a candidate. Packages requiring an installer, bespoke entry point, relative imports or implicit MEL procedure invocation need a separately reviewed wrapper and are not silently rewritten.

Use search, category and Favorites to select a candidate. The detail pane shows language, source, declared dependencies, version bounds, status and the digest of source plus sidecar. Python is parsed without importing it; MEL requires manual source review. Static checks do not prove safety. Read source and metadata before **Mark reviewed**, then use the separate **Allow execution** action. Only the current reviewed and compatible snapshot may be added to favorites or allowed to run. Favorites do not confer execution authority.

**Run selected** requires an explicit confirmation and rechecks the selected tool's approval, content digest, compatibility and available declared dependencies. Python executes the approved text as a standalone `__main__` script; MEL evaluates the approved text in Maya. Defining a function or MEL procedure does not automatically call it. Code runs on Maya's main thread with the full authority of the trusted Maya process; it is not sandboxed. Success means the call returned without an exception, not that every possible scene effect was validated. The result area displays completion, captured output or an error; MEL output may also appear in Maya's Script Editor.

Any edit to source or sidecar invalidates review and approval. Repeat inspection, review and explicit approval for the new digest. The persisted settings file is `toolvault-local-v1.json` beneath the explicitly selected ToolVault state directory. It stores the selected root and digest-bound review/approval/favorite state. Treat that file and its account as trusted. Do not share or hand-edit approvals to bypass review. State is local and is not a Registry `VERIFIED` claim.

## Sidecar contract

For `my_tool.py`, use `my_tool.py.toolvault.json`; for MEL use `my_tool.mel.toolvault.json`. UTF-8 JSON supports these fields only:

```json
{
  "name": "My tool",
  "category": "Modeling",
  "description": "What the selected source does and its known limitations.",
  "dependencies": ["python:maya", "plugin:examplePlugin"],
  "maya_min": "2026.3",
  "maya_max": "2026.3"
}
```

Declare an empty dependency array if none are required. `python:<top_level_module>` checks module availability without importing discovered scripts; `plugin:<name>` requires an already loaded Maya plug-in. ToolVault does not load or install missing dependencies. The example plug-in token is illustrative and would block execution unless actually loaded. Missing metadata or unknown compatibility blocks approval. Version bounds are declarations, not observed runtime evidence.

## Shelf, Hotkeys, Pie Menus and future VI contract

V1 does not modify Maya's Shelf, Hotkeys or Pie Menus automatically. The shared entry point is `toolvault.maya_local.panel.invoke(tool_id)`, using the existing active panel/profile or an explicit `TOOLVAULT_LOCAL_PROFILE` configured before opening the panel. Only a stable 64-character hexadecimal tool ID belongs in a binding. The dispatcher rediscovers and revalidates current bytes, approval, runtime compatibility and dependencies, then shows the selected tool confirmation before execution. The digest displayed at confirmation is passed to the core as `expected_digest` and must still match when execution begins. Cancellation never runs a tool. A stale identifier/digest or missing approval fails closed and returns to inspection. Bindings must not embed script source, an arbitrary Python expression, a filesystem `exec`/MEL `source` command or an HTTP endpoint.

Shelf buttons may open the panel or request selection of one tool; Hotkeys and Pie Menus should use the same dispatcher. Creating or saving those bindings in a working profile requires the owner's separate approval. Future VI / Maya Command OS can pass the same identity/digest request to the trusted local UI. It must not translate remote text directly into executable code. Labels, category and a colored language icon are presentation data; neither a label nor a favorite bypasses approval.

## Acceptance evidence to collect

In the authorized isolated Maya 2026.3 environment, independently record open/close/reopen, real folder discovery and search, source/dependency inspection, digest-bound review/approval, favorites and root persistence, Python/MEL version probe output, the expected-error fixture, scene invariance, external before/after profile receipts and complete owned process shutdown. Use PASS / FAIL / BLOCKED / NOT_RUN for each row and preserve the first failure. Capture actual Maya screenshots with build/version context. Offscreen Qt renders or synthetic Registry browser captures must be labeled separately and cannot fill those Maya evidence rows.

The authored fixtures are in [`toolvault/fixtures/local_scripts`](../../toolvault/fixtures/local_scripts/README.md). They intentionally read version/output or raise an error and do not edit scene or preferences. They are not the real user's library, not automatically approved, and not proof of any recovered tool's runtime behavior.

## Rollback

Close the panel with its window close control or `panel.close()` and verify any catalog instance created by that panel has exited. A cleanup failure leaves the panel open with an error for review. If the separately configured Graphite Registry adapter was opened by another authorized caller in this isolated session, close it through that caller or `toolvault.maya_native.maya_shelf.close_catalog()` only when it is the known owned instance. Perform normal Maya quit and confirm cleanup through the independent observer. Never terminate unrelated browser or Maya processes.

After quiescence and final external receipts, retain evidence and the ToolVault state file for FRIDAY. Remove only the exact disposable checkout/state/profile paths accepted by the run contract after verifying their resolved absolute paths. Because this procedure installs no module, userSetup, shelf, hotkey or plug-in, no working-profile uninstall is required. Do not delete, restore or overwrite the owner's Maya preferences as part of rollback. A future production installation needs its own owner-approved installation and rollback plan.
