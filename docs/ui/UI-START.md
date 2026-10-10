# MAYA TOOLKIT / TOOLVAULT — UI START v0.1

**Status:** REVIEW / BOOTSTRAP ONLY. This is not an accepted design system or a production UI release.

## Purpose
One GitHub entry point for UI Architect, UI Worker and reviewers. Read the repository as source of truth; distinguish implemented code, published documentation, reported external prototypes and missing materials.

## Startup sequence
1. SYNC: identify current branch, HEAD and relevant UI changes. Do not infer local worktree state from GitHub alone.
2. READ: [UI inventory](UI-INVENTORY.md) and [ToolVault architecture overview](../toolvault/ARCHITECTURE-OVERVIEW.md).
3. INSPECT: relevant Browser Manager frontend and read-only API implementation and tests at the actual commit.
4. CLASSIFY: implemented / source-inspected / reported / missing / visually accepted / not proven.
5. REPORT: BASELINE | SOURCES | UI STATE | GAPS | NEXT/STOP. No unrequested implementation.

## Known UI boundaries
- P10 Browser Manager: fixture Catalog → Inspector → synthetic Code Preview.
- Registry UI must respect family/package distinctions, UNKNOWN values, provenance/evidence, request-scoped generation and cursor/revision semantics.
- Registry source preview is not available. Never present synthetic fixture preview as a real Registry source.
- UI2-B.1 Floot prototype and UI2-B.2 reconciliation are referenced in the architecture overview, but their source files were not found in that documented checkout. Treat them as REPORTED until supplied and reviewed.
- C.3 production Registry UI and live intake are HOLD; no Maya runtime proof follows from browser tests.

## Publication policy
This document is a navigation stub, not a claim that references, screenshots, components or design tokens have been imported. Do not invent them. UI assets from external tools, local disks or purchased libraries require provenance, permission and explicit review before inclusion. No product code, main merge or runtime execution without separate authorization.

## Next
Inventory actual UI code, screenshots, external prototype exports and accepted decisions. Only then promote evidence-backed materials to `docs/ui/` or a dedicated frontend component library.
