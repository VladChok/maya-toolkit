---
name: maya-uv-conflict-inspector
description: Inspect Maya UV overlap, shared texels, bilinear footprints and protected atlas writes before selecting a safe mirror-transfer repair.
---

Follow the [MAYA-025 tool card and agent handoff](../../docs/tools/MAYA-025-uv-conflict-inspector.md). Run the existing inspector on the host main thread with the full asset and original PNG. Keep the original and any reviewed repair copy separate.

Quote concrete region and triangle IDs, UV area, resolution, shared centers and mapped color witnesses. Retain the report if correspondence or resource checks fail. A subpixel intersection or matching witness colors do not authorize bypassing MAYA-024. Treat source-only stacking separately from writable overlaps.

After an authorized repair on a copy, reopen it, run both tools, audit the actual PNG against protected filter taps, and review all four real-asset views. Report only the verification scopes actually executed. The pinned Squid recipe and its UV ID are fixture-specific.
