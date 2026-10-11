# W1-B — scoped CRLF fix recommendation (no code change)

**Status:** proposal for W2 only. This review does not add `.gitattributes`, alter fixtures or normalize blobs.

## Observed cause

At integrated `2d12d361726f7fb79c6255a7372b59eff2c59f01`, `git ls-files --eol toolvault/fixtures` showed both tracked files as `i/lf w/crlf` in a Windows checkout with `core.autocrlf=true`. `toolvault/fixtures/sources/sample.py.txt` is digest protected: Git blob bytes are 164 LF bytes with SHA256 `3988bcd0aa5fca5b6718c0110ea9faa6d9512b66cc80faf02bd0f61143548cff`, matching `catalog-v0.1.json`; checkout bytes are 167 CRLF bytes with SHA256 `eec70699a01fe94b511a189d96f282b3962ba2bc2899f14ce57809da6c3e4bf8`. Preview returns 409 `stale_source`, and two focused tests fail/error. W1-A independently reported full Python 248/248 after a clean `core.autocrlf=false` checkout; W1-B did not repeat W1-A.

## Proposed exact rule

Add only these two lines to repository-root `.gitattributes` in a separately authorized W2 change:

```gitattributes
/toolvault/fixtures/catalog-v0.1.json text eol=lf
/toolvault/fixtures/sources/sample.py.txt text eol=lf
```

The leading slash scopes matching to the repository root. Exact filenames avoid forcing text conversion on future binary fixtures. Both current Git blobs already use LF; the intended patch changes attributes, not fixture content or SHA256. If future digest-protected fixtures are added, review their file type and add explicit rules with the associated fingerprint contract. Avoid `toolvault/fixtures/** text eol=lf` because it would force future binary files through text normalization.

## Side effects and STOP

- Existing clones may retain CRLF worktree bytes until checkout refresh. Verify in a **disposable clone**; do not overwrite local uncommitted fixture work. A tracked fixture blob change during normalization is a STOP requiring review.
- Contributors on Windows will see LF in these two files even when global `core.autocrlf=true`. Editors must not silently rewrite them to CRLF before digest-based tests.
- The rule affects checkout/commit normalization, not runtime decoding. It does not solve altered source contents, wrong catalog digests or platform-specific filesystem races.
- Check `git check-attr text eol -- <both paths>` and `git ls-files --eol <both paths>`; expected `text: set`, `eol: lf`, `i/lf w/lf`.
- Compare `git rev-parse HEAD:toolvault/fixtures/sources/sample.py.txt` before/after and SHA256 of worktree bytes to the catalog fingerprint. Any blob or fingerprint drift is a STOP.
- Run fresh Windows NTFS clones with both `core.autocrlf=true` and `false`: fixture preview HTTP 200 and digest match, focused fixture tests, full Python suite, JS checks and `git diff --check`. Preserve W1-A's separate Windows-only gate result; rerun it only if the W2 change or checkout behavior requires it.

**Decision requested from Friday:** authorize the narrow attributes change and Windows default-checkout regression in W2. No merge or production code change is implied.
