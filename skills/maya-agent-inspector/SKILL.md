---
name: maya-agent-inspector
description: Inspect a local Maya FBX, classify technical defects, select registered copy-only actions and validate the results against the current asset.
---

Follow the [MAYA-026 tool card](../../docs/tools/MAYA-026-agent-inspector.md). Use its standalone CLI in a new directory. Start with a dry-run. Supply explicit source and target only when the requested direction of a mirror bake is known.

Review each blocker, remaining advisory and proposed action. Historical evidence is for comparison. Do not use a previous scene or PNG as proof that a new operation passed. If a repair is ambiguous, obtain the operator's decision on the concrete plan. Never manufacture a confirmation for an unapproved edit. An unsupported repair stays blocked even if the caller requests apply.

After execution, read the action checks, fresh UV diagnostics, residual issues and verified output hashes. Disclose the scope of technical validation separately from visual QA and production readiness. New tooling should go through code review and tests before registration.
