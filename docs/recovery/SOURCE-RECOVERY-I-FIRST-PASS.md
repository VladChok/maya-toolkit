# SOURCE_RECOVERY_I — Archive audit

Date: 2026-10-09

The first local collector indexed **159** candidates. Its uploaded ZIP contains **81** files (53 Python and 28 MEL). The remaining **78** were excluded by the collector (64 icons and 14 flagged text files); they are not present in this ZIP.

All 81 staged files matched the SHA-256 hashes recorded in `review.csv`.

Python 3 static parse: **49 PASS, 4 FAIL**. Failures: `colorizer.py`, `Match01.py`, `ml_utilities.py` (legacy print statements); `contextConnector/Qt.py` (indentation).

Recovered source leads include the gradient preview, Clipping Checker, Live Thickness, Modeling Pie, Center Pivot, UV Padding tools, GN Import/Export package and RizomUV Bridge.

**No source files from the uploaded ZIP were committed to GitHub at this stage.** Keep existing originals unchanged. Third-party rights and local path checks precede import. A complete local collector is needed for the 78 absent candidates. Live Maya tests remain unperformed.
