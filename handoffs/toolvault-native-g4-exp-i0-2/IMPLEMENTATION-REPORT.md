# TOOLVAULT NATIVE — G4-EXP-I0.2 IMPLEMENTATION REPORT

Mode: targeted QA-02 correction / TAKE=1. Static validation only.

Baseline: `d67d4d4728090f1045f848a08bf06710685a525a`.
Branch: `codex/toolvault-native-g4-exp-i0-2-chronology`.
Original QA report: `6047411a73209f2415b3fc23aefe001c7e54d3af`.
The remaining repeated-Q counterexample and correction requirements come from
FRIDAY's G4-EXP-I0.2 request in the conversation; no new published review SHA is claimed.

## Correction and closure rationale

`Ledger.verify_q` records a successful `Q_verified` event while holding the ledger
lock, after all existing completeness, chronology, provenance and STOP+10 checks.
The event advances `last_event_ns` to the verification time. The certificate's
ledger digest is computed after that event, so live certificate matching includes
the new boundary and cleanup digest. No certificate or wire schema is relaxed.

Subsequent cleanup/Q must satisfy `last_event_ns <= observed_ns <= now_ns`.
Existing timestamped ledger mutations use the same boundary through `_event_time`.
A backwards operation is rejected before recording a new event; existing failure
paths latch INCOMPLETE and invalidate the live certificate. Later valid timestamps
cannot restore Q or finalization authority in that ledger.

Static trace of the required counterexample: STOP=0, request=1 s, caller exit=2 s,
RETIRED=3 s, cleanup=8 s and Q=9 s issue a model certificate and advance the boundary
to 9 s. Cleanup=4 s / Q=5 s fails the existing ordering predicate. It returns no
certificate, leaves the boundary at 9 s and permanently invalidates the earlier Q.
The authored regression also establishes model AFTER/finalization before the
violation, then checks revocation and inability to restore authority at later times.

QA-02's remaining defect is corrected by source inspection. Runtime regression
success and independent acceptance are not claimed.

## Authored regressions — NOT RUN

All four methods are in `QA02QWatermark` in `experiments/g4_exp_i0/test_qa_regressions.py`.

| Method | Purpose |
| --- | --- |
| `test_exact_Q9_then_cleanup4_Q5_latches_and_revokes_finalization` | Exact required counterexample, sticky INCOMPLETE, old-Q invalidation and finalization revocation. |
| `test_cleanup_before_last_Q_rejected_even_when_verification_is_later` | Cleanup=8.5 s / verification=9.5 s cannot bypass the Q=9 s boundary. |
| `test_backdated_mutations_after_Q_latch_without_recording_event` | Earlier repeat STOP and caller-exit mutations reject without changing history or the boundary. |
| `test_increasing_Q_cleanup_and_mutations_preserve_valid_finalization` | Increasing cleanup/Q/mutation timestamps yield valid current Q and AFTER; repeat STOP preserves the original STOP deadline. |

The first three negative regressions would detect the baseline defect: the baseline
accepts their backwards operation. The positive control checks the advanced boundary,
certificate freshness and continued valid model finalization within STOP+10.

Inventory: 98 existing authored tests + 4 new = 102; 30 QA regressions in total.
No unit tests, runner, fixture actor, capability discovery or Windows experiments ran.

## Static validation

- `static_checks.py`: STATIC_OK with Python 3.12.14 using `-I -S`.
- 14 Python files parsed and compiled to code objects without importing or executing
  experiment modules or tests; no bytecode files written.
- 44 unique experiment IDs preserved: EXP-A=9, EXP-B=35. Matrix unchanged.
- R1 restart replay oracle v2, original pins, evidence contract and
  FAKE/SYNTHETIC/REAL_WINDOWS labels preserved; cases remain NOT_RUN.
- Original regression source is unchanged after excluding the documentation header
  and the added class. Original model-test source is unchanged.
- All 17 manifest source SHA-256 entries independently rechecked with Get-FileHash.
- `git diff --check`: PASS. Only the four existing files listed below changed;
  all other baseline tracked files, including production Native and CI, are unchanged.
- Model validation is not Windows identity, cleanup, restart, timing or transport proof.

Evidence: `static-checks.json`, `git-static-checks.json`, `fixture-manifest.json`.

## Exact changed files

Modified:

1. `experiments/g4_exp_i0/lifecycle.py`
2. `experiments/g4_exp_i0/test_qa_regressions.py`
3. `experiments/g4_exp_i0/qa-regressions.json`
4. `experiments/g4_exp_i0/static_checks.py`

Added:

5. `handoffs/toolvault-native-g4-exp-i0-2/IMPLEMENTATION-REPORT.md`
6. `handoffs/toolvault-native-g4-exp-i0-2/fixture-manifest.json`
7. `handoffs/toolvault-native-g4-exp-i0-2/static-checks.json`
8. `handoffs/toolvault-native-g4-exp-i0-2/git-static-checks.json`

## Remaining runtime assumptions and scope

The clocks, identities, cleanup evidence and certificate authority are FAKE model
inputs. This correction supplies no independent OS cleanup evidence and no accepting
REAL_WINDOWS backend. Existing strict schema, Q session/epoch/BEFORE/live-ledger
provenance, STOP+10, QA-01/03/04/05 code paths and runner cancellation implementation
are preserved. Behavioral regression proof awaits a separately authorized offline
model-test run with the approved interpreter; this static pass used Python 3.12.14.
Real Windows experiments and production readiness remain outside this correction.

No push or merge. STOP FOR FRIDAY REVIEW.
