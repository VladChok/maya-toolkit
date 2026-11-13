---
name: forge-code-mode
description: Use the experimental FORGE P02 finite read-only reducers, mock or recorded MCP data, and scoped diagnostics; no live Maya activation.
---

Read the [P02 contract](../../docs/architecture/forge/code-mode-p02/ARCHITECTURE.md) and [connection/rollback guide](../../docs/architecture/forge/code-mode-p02/CONNECT-ROLLBACK.md) for Code Mode work.

The product gateway supports the fixed read/filter/select/aggregate/compare grammar and opaque detail handles. Preserve source findings and explicit incomplete checks when requesting summaries. Use pages or projections when a detail response exceeds its budget.

This integration is PRODUCTION HOLD. Do not activate the installed Bridge, open another commandPort, install dependencies in Maya, or run fixture setup in a working scene. Native fixture launchers create their own contained standalone process. Benchmark-only tools and geometry fixtures do not establish a live production RPC.

For verified scope, source provenance and test counts, read the [integration record](../../docs/architecture/forge/code-mode-integration/INTEGRATION.md). Historical 214-test P02 evidence belongs to the source baseline; this PR deliberately imports only Code Mode and its required support.
