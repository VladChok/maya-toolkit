# ToolVault V1 — baseline and Maya runtime gates

Audit date: 2026-11-08. This is source inspection, not Maya compatibility or runtime acceptance. No Maya/mayapy or shelf callback was executed by this audit. The Structura Coordinator does not apply: this project is `VladChok/maya-toolkit`.

## Source pins

| Source branch | Exact SHA | Role / limitation |
| --- | --- | --- |
| `main` | `ef08c952affb1ed90a236ccdf4fe995775ed54b1` | Repository recovery baseline, not an assembled V1. |
| `codex/toolvault-w2-clean-integration` | `be675a3edb84d76650e2f85b706574bba456912a` | Registry/API integration donor. |
| `codex/toolvault-w3-2-skip-policy` | `705020b2f090e4579eaa608542538298a654b1e5` | Includes UI resize/keyboard work and registry test policy. |
| `codex/toolvault-c4-i0-2-3-output-precedence` | `f006e636958beb8e72950328ecdc611a2b7d3602` | Acceptance-evidence validator donor, not a tool execution service. |
| `codex/toolvault-v1-i1-3-1-resize-keyboard` | `d6ed192dc3a66b9cef134716edee2fa7a1b79afb` | Graphite UI donor, ancestor of W3.2. |
| `codex/toolvault-native-exp01` | `8fcb80945453fe2e538dd86824454bd497d626ef` | W3.2 plus 11 Native files; chosen assembled source baseline. |
| `codex/toolvault-native-exp01-a1-independent` | `9ba8c5aa838253e8c08551c4a2a6c0e09b308a87` | Historical independent offline acceptance only. |
| `review/toolvault-native-g4-preflight` | `506aece42dcd9bd2dad4b8dcdd4296e7ff269bc4` | BLOCKED preflight, no Maya runtime. |
| `codex/toolvault-native-g4-d1-2-review` | `a2dd10c2ec631950e213e8f42476abd62f12bf7b` | Latest D1.2 runtime security design. |
| `codex/toolvault-native-g4-d1-2-a3-review` | `847676b5b06dd180205bf8ee99cb0d17c66aa7f1` | Conditional design ACCEPT, no runtime permission. |
| `codex/toolvault-native-g4-exp-i0-clean` | `ad9af45f9516bec15becd1a8d469d03b52e64c65` | Model experiment, not an accepting real-Windows runtime. |
| `codex/toolvault-native-g4-exp-i0-1-qa-fixes` | `d67d4d4728090f1045f848a08bf06710685a525a` | Five model QA corrections. |
| `codex/toolvault-native-g4-exp-i0-2-clean` | `32d16d86a6a321e02027dcfdd5284d13a5ad2b2e` | Q chronology correction; report says authored regressions NOT RUN. |
| `codex/toolvault-native-g4-f0-review` | `a4dcfe236c7ad825f7766808a94526ffc4a740f6` | Capability authorization packet, no blanket authorization. |
| `codex/toolvault-g4-f1-experimental` | `2e70f7afeb79a8b2220bde2cc35cc42404cc8c9c` | Bounded Windows controls, not Maya evidence. |
| `codex/toolvault-g4-f2-real-controls` | `c853b1f26ef56d5a291509bdbcac5ff03e790cf8` | Atomic Job/private-image controls, not Maya evidence. |
| `codex/toolvault-g4-f3-etw-controls` | `f021cc2bc368fa7dbaea72055b0bec5dd3aa8243` | Nonprivileged controls and synthetic decoder evidence; causal capability unproved. |

PR #2 is a source-only reference. It is not merged as a unit. No branch's independent tests establish that the user's recovered tools are safe or work together in Maya.

## Reuse and architecture

Native EXP-01 is a conservative integration base: its complete diff against W3.2 consists only of the Native launcher, shelf/module, isolated runner/runbook and launcher tests. Existing Registry/core/backend/Graphite file bodies are preserved. The historical Native adapter opens a **read-only external browser catalog**, not a native tool execution host.

Reuse `core/inventory_registry.py`, `inventory_intake.py`, `generation_store.py`, `registry_catalog_adapter.py` and existing Graphite UI for their existing registry/catalog roles. Reuse `maya_native/launcher.py`, `identity.py`, `jobguard.py`, `server_entry.py` and `maya_shelf.py` for the existing explicit read-only catalog entry point. Their invariants include fixed reviewed child entry, minimal child environment, numeric loopback, nonce/PID READY, exact endpoint ownership, static/CSP identity, atomic Job assignment and bounded cleanup. Do not add an HTTP code-execution route or treat catalog discovery as execution approval.

V1 adds typed acquisition and per-spawn instance identity to the reused launcher results, plus a targeted Shelf close operation. This lets the local panel clean up a newly acquired server even when opening the browser fails, while refusing to close a later replacement or remove its quit hook. The existing four positional LaunchResult arguments and zero-argument close API remain compatible. No HTTP/API execution or child-entry behavior is added by this lifecycle amendment.

The new execution path must remain in Maya's trusted process, selected through a local Maya UI and revalidate explicit per-tool authorization. An approved source digest must be invalidated on source changes. Python/MEL compatibility and dependency checks are prerequisites, not proofs that arbitrary code is harmless. Reviewed trusted scripts retain normal Maya authority; this is not a sandbox or a guarantee of scene safety.

Keep the existing external Graphite catalog available; a compact local panel may share its visual tokens and catalog concepts without replacing Maya UI or weakening Native identity checks. Shelf/hotkey/pie bindings must reference stable tool identity and the same local authorization dispatcher, never inject source through HTTP.

## Runtime gates remain binding

The original `tools/maya_native/G4-RUNBOOK.md` states: “do not execute this script, Maya, mayapy, or an actual shelf callback without separate Friday G4 authorization.” Its `-FridayAuthorizedG4` flag is a scope guard, not human authorization. Startup suppression must be proven before launch. The preflight records the old runner as unsafe to invoke as-is on the owner's account.

Historical static issues include `.mod` using `MAYA_VERSION` instead of documented `MAYAVERSION`, lexical evidence-path checks, incomplete environment isolation, inherited cwd, unbounded GUI wait and no GUI Job/watchdog. A corrected module token does not resolve the other issues or prove module loading.

D1.2's R0 prerequisites require all of the following before any Maya start:

- Explicit bounded FRIDAY R0 contract naming cells, account/VM, reviewed executable/fixture hashes, resource budgets and human STOP operator.
- Independently accepted candidate plus verified disposable containment. Owner profile/library data must be inaccessible to the probe; production installation/shared sources protected. `MAYA_APP_DIR` alone is insufficient.
- Reviewed startup/module/package/plugin/Python inputs and positive canaries, independently observed startup completion and complete access/write monitoring. Four proposed cells distinguish Python setup suppression and plugin autoload suppression; these are proposed, not already approved starts.
- Separate trusted external collector with fresh authenticated BEFORE/AFTER receipts; probe must not read owner profile data. AFTER is final only after authority quiescence and verified owned exit.
- Atomic owned creation, independent watchdog, attested caller retirement, finite deadlines and no next cell while outstanding creation authority, cleanup or evidence is unresolved.
- Separate permissions for VM/account setup, ACL/licensing/network changes, privileged observer/guardian, enlarged budgets and host-to-VM authentication. None is implied by this V1 work.

R0 has no ToolVault, catalog, browser, real library or mayapy. R0 PASS alone does not authorize full Native N-1…N-10. The full Native gate additionally needs actual module/shelf/quit/scriptJob evidence, nested Job compatibility and lifetime-safe external-browser ownership. The user browser must not be captured and killed by the GUI Job; general breakaway is not an accepted workaround.

D1.2 A3 ACCEPT closes design objections only. Its 497-case inventory is 264 policy / 225 actual Windows / 8 actual browser cases; design review is not their execution. F3's published controls record `capability_proof=false`, zero kernel ETW observations and F0-01 `NOT_RUN_NOT_PROVEN`. Its contract defaults to `NOT_AUTHORIZED`. No experimental branch establishes Maya runtime readiness.

The preflight historical installed PE pin is Maya 2026.3 `26.3.0.3310`: maya.exe SHA-256 `681191b037059d8c2dd824d8d94584aa3c60051ac6ab50311dd36b3c41989e95`, mayapy.exe `26379ed42b138fd9d82d8f0176930a8f2c28db4b8bf8b5ee5f6dd0e57750ba0c`. These are historical file resources, not a current runtime version observation.

## Current evidence status

| Check | Status | Limit |
| --- | --- | --- |
| Source branch composition and Native/G4 gate audit | PASS | Git source inspection only. |
| Maya/mayapy startup, actual panel/shelf, open/close/reopen | BLOCKED | Separate bounded runtime gate unsatisfied. |
| Real Maya command execution and result/error observation | BLOCKED | Requires independently reviewed V1 candidate and runtime authorization. |
| Real user tools, favorites and dependencies in Maya | NOT_RUN | No real tool is automatically approved by discovery. |
| Scene/profile preservation, process cleanup in Maya | NOT_RUN | No runtime evidence; mock/process controls do not substitute. |
| Screenshots of actual Maya UI | NOT_RUN | No synthetic screenshot may be presented as Maya evidence. |

V1 is not complete until the real Maya acceptance criterion is observed and independently reviewed. Offline implementation/test results must be reported separately from these blocked runtime rows. Production installation, working-profile changes and main merge require the owner's separate approval.
