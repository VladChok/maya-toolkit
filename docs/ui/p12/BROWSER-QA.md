# P1.2 browser and privacy QA

**PASS: 15 tests, 0 failures, errors or skips**, 14.656 seconds, exit 0. Tested on 2026-11-08 using ordinary Windows CPython 3.13.15, Playwright 1.62.0 and actual headless Chromium 151.0.7922.34. No Maya, mayapy, catalog tool, donor build or installer was run.

The tested implementation is `c68ea0dcfffabc800a0f0d5b42bf21db65123985`, including the reviewed correction that places real long titles and IDs in document flow. The full preview file SHA-256 map was identical before and after the final test run, and remained identical during publication of the screenshots. See the [sanitized machine record](evidence/browser-qa.json) and [screenshot manifest](screenshots/manifest.json).

## Coverage

| Case | Observed result |
| --- | --- |
| Pinned snapshot and status axes | PASS: exact original catalog/source/Top10 byte hashes; 83 families, 16 separate ancillary records, 418 linked sources; no approval, loaded-state or current-test promotion. |
| Daily-tool search and empty state | PASS: Center Pivot, Cylinder Measure, UV Shell Picker, Clipping Checker and Modeling Pie Menu found; selected details match their IDs. No-results message distinguishes filtering from uninstallation. |
| Collections, origins and scopes | PASS: independent expected ID sets for Top10, Our tools, Installed evidence, External/integrations, Legacy and Ancillary; origin/scope counts and model/UV category behavior checked. |
| Favorites and layout | PASS: session-only favorites and compact mode; favorites do not change permission and clear after reload. No localStorage/sessionStorage writes. |
| Favorite removal focus | PASS after correction: removing the last favorite keeps focus on a stable control. The initial observed focus loss to BODY is retained in local first-failure evidence. |
| Keyboard navigation | PASS: Ctrl+F, card arrows/Home/End, Enter selection, Tab out of the card region, Inspector tab arrows/Home/End and tab selection. |
| Narrow Inspector navigation | PASS after correction: selection focuses its title, Escape returns to search, and Ctrl+F reveals and focuses search instead of targeting a hidden input. |
| Resize, scrolling and motion | PASS at 1500×900, 1180×820, 900×900 and 390×844; no document/control horizontal overflow; reduced-motion removes transitions. |
| Actual long titles and identity labels | PASS after correction: all 83 family and 16 ancillary titles/IDs checked in grid and compact layouts at all four widths, totaling 792 card-layout samples. No title/ID intersection, clipped text box or title/ID extension outside its button was found. |
| Missing or changed data | PASS: missing catalog and wrong byte hash display a closed error state, zero cards and disabled controls. |
| Malformed, private or upgraded metadata | PASS: malformed JSON, private-path fixture, execution-approval upgrade, runtime promotion, unresolved reference and count mismatch are rejected. Some cases deliberately substitute matching test-only pins to reach semantic validation; product pins/files are unchanged. |
| Literal rendering | PASS: HTML/event-handler markup in an explicitly test-pinned title remains literal text; no injected element, event effect or external request. |
| UI network behavior | PASS: browser interactions issued only GET requests to the same numeric-loopback origin and fixed preview assets. No automatic mutation request, external service, source-loading or private-file request was observed. Public evidence links were inspected without following them. |
| Fixed server boundary | PASS: 14 explicit probes cover GET/HEAD, missing/source/traversal/encoded/query paths, foreign Host/Origin, and empty-body POST/PUT/PATCH/DELETE/OPTIONS rejection. These deliberate negative probes are separate from the UI traffic assertion. |
| Owned fixture shutdown | PASS: a separate QA-owned static server started on an ephemeral port, served a page and was terminated only through its own process handle. Its reader stopped and the root-owned preview remained available. This is bounded forced cleanup; real-console graceful Ctrl+C propagation is **NOT_RUN**. |

## Reproduce

Use an existing reviewed ordinary CPython/Playwright environment. Start the preview separately as described in the [owner review guide](README.md), then run from the checkout root:

```powershell
python -B tools/qa/p12_browser_qa.py --url http://127.0.0.1:PORT/ --out ABSOLUTE_QA_OUTPUT_DIRECTORY
```

The script never stops the supplied preview server. Only its separate lifecycle-test fixture is terminated. Exit 0 requires both successful tests and unchanged preview file hashes; exit 2 means the UI changed during the run and the results require a stable rerun. Test-local response routes are confined to fresh browser contexts and do not modify source or catalog files.

## Actual browser images

- [1500×900 catalog and Inspector](screenshots/preview-1500x900.png)
- [1180×820 catalog and Inspector](screenshots/preview-1180x820.png)
- [900×900 catalog and Inspector](screenshots/preview-900x900.png)
- [390×844 catalog](screenshots/preview-390x844.png)
- [1500×900 source-provenance Inspector](screenshots/inspector-sources-1500x900.png)
- [390×844 narrow Inspector](screenshots/inspector-390x844.png)

These show the functioning metadata preview, not Maya runtime. Category illustrations are labeled as illustrations. Art/product acceptance against the owner's reference is separate from these functional checks. All execution remains DENY / NOT_GRANTED.
