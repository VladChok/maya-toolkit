# RECOVERY_A — Maya knowledge and scripts inventory

## Objective
Recover existing Maya Python/MEL snippets, scripts, shader experiments, UI tools, V-Ray utilities, pipeline decisions and tests from accessible conversation material and source locations.

## Acceptance criteria
- Each candidate has an ID, scope, status and evidence/provenance field.
- Source code is copied unchanged into an appropriate recovery location once obtained.
- A distinct review step classifies duplicated, superseded and incomplete versions.
- Claims of Maya execution/verification are backed by tangible proof.
- Final tools are promoted into `scripts/` only after manual/technical review.

## Source sweep
1. Project Maya/VRAY conversation records and attached files.
2. Previously shared Maya snippets, prompts, JSON and handoffs.
3. Existing accessible GitHub repos containing Maya-related work.
4. Local files *only if provided or explicitly made accessible*.

## Status vocabulary
- `LEAD`: mentioned but no original source recovered.
- `SOURCE_RECOVERED`: original code or document exists in this repo; unverified.
- `EXPERIMENTAL`: prototype is present; production behavior unverified.
- `IMPLEMENTED`: implementation is present and reviewable; no Maya proof implied.
- `VERIFIED`: execution evidence recorded against a stated Maya environment.
- `LEGACY`: archived or superseded, kept for reference.
- `BLOCKED`: specific missing dependency/evidence prevents progression.

## Safety and provenance
Do not put raw conversation dumps, usernames, emails, absolute personal machine paths, tokens or sensitive project details in the repo without inspection, despite its private visibility. Keep an attribution link or origin description and identify uncertainty.

## Next checkpoint
For each initial LEAD, find original chat or file, capture the last known version and predecessor versions, and record whether any tests genuinely ran inside Maya.
