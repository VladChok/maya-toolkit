---
name: maya-agent-inspector
description: Inspect a local Maya FBX, classify technical defects, select registered copy-only actions and validate the results against the current asset.
---

Follow the [MAYA-026 tool card](../../docs/tools/MAYA-026-agent-inspector.md). Use its standalone CLI in a new directory. Start with a dry-run. Supply explicit source and target only when the requested direction of a mirror bake is known.

For experimental read-only programmatic batching, use the [MAYA-029 Code Mode P01 card](../../docs/tools/MAYA-029-code-mode-p01.md). It is PRODUCTION HOLD: mock/recorded MCP and disposable standalone QA only. It does not authorize attaching to working Maya or executing ToolVault scripts.

When the input belongs to LGS, SID or Sunshine 23, identify it through the producer receipt or project library and use its [read-only FORGE adapter](../../docs/architecture/forge/PROJECT_INSPECTION_P07.md). Report the input SHA, technical findings, captured views and the consumer's outstanding gates. Keep artistic acceptance and rig/assembly readiness separate from diagnostic package integrity.

Review each blocker, remaining advisory and proposed action. Historical evidence is for comparison. Do not use a previous scene or PNG as proof that a new operation passed. If a repair is ambiguous, obtain the operator's decision on the concrete plan. Never manufacture a confirmation for an unapproved edit. An unsupported repair stays blocked even if the caller requests apply.

After execution, read the action checks, fresh UV diagnostics, residual issues and verified output hashes. Disclose the scope of technical validation separately from visual QA and production readiness. New tooling should go through code review and tests before registration.
