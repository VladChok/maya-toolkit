# Maya Toolkit implementation notes

- Read the existing knowledge index and tool card before introducing a new tool.
  Keep preserved `recovery/originals/` source intact.
- New geometry algorithms belong under `scripts/maya_toolkit/` with Maya-independent
  tests; import Maya lazily in host adapters and use the host main thread.
- Maintain independent unit, Maya runtime, visual QA and production evidence.
  `READY_FOR_REVIEW`, artifact generation and a transport reply are not visual PASS.
- Register new tools in `contracts/maya_knowledge_index.json`, linking their card,
  implementation, tests, Codex skill and scoped validation evidence.
- Run `python -m unittest discover -s tests -p "test_*.py" -v` for P01 changes.
  Maya fixture runners reset their own scenes and must run in disposable standalone
  processes, never in the user's working Maya session.
- Do not change sibling repositories, global Maya preferences, or asset originals
  as part of a tool implementation. Do not merge a draft without review.
