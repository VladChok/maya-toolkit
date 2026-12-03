# P03.1 rollback

PRODUCTION HOLD. This task did not install anything in Maya or change the working Bridge/scene.

1. Stop only an owned disposable QA child through the existing Job Object launcher; never target an artist PID or production listener.
2. Native harness removes its timer through the original Bridge.stop in its own child. Process exit releases child-only modules, fake receiver and profile. The transport test closes its own Service and joins the thread.
3. Keep source commit, installed before/after pins, audit, logs, fixture and SHA256 manifest. The generated missing-texture warning is expected; no missing file is created.
4. To abandon the candidate, retain/export evidence and switch away from experiment/forge-code-mode-p031. No production rollback is required. Do not delete another task's files or reset main.
5. A journal .owner sidecar after a crash is a deliberate HOLD. Archive it only after independently proving its previous process dead; never automatically steal ownership, replay UNKNOWN work or edit receipt rows.
6. If any separately approved future integration occurs, revert it through a reviewed PR. This candidate contains no installer/uninstaller and grants no live activation.

Source/evidence archives are hash-verified by tools/code_mode_p031_evidence.py. The source ZIP records the frozen commit in Git archive metadata. The bundle retains the candidate branch and history. No merge is performed here.
