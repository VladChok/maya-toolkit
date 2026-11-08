# Third-party notices — ToolVault managed P1.3

## GT Tools

Selected narrow adaptation: ScriptLibraryArchiveService._validate_archive_sizes. The model slug helper was inspected as an optional donor; it is not claimed as included here. The surrounding importer, preferences, execution and installer modules are not vendored.

Source pin: `TrevisanGMW/gt-tools@b4bb26fe9a18940ef2923dc2008d42cb80670dec`.

- [Archive source](https://github.com/TrevisanGMW/gt-tools/blob/b4bb26fe9a18940ef2923dc2008d42cb80670dec/gt/tools/script_library/script_library_archive.py)
- [Model source](https://github.com/TrevisanGMW/gt-tools/blob/b4bb26fe9a18940ef2923dc2008d42cb80670dec/gt/tools/script_library/script_library_model.py)
- [Original license](https://github.com/TrevisanGMW/gt-tools/blob/b4bb26fe9a18940ef2923dc2008d42cb80670dec/LICENSE)

ToolVault changes make size budgets explicit, integrate with stricter bounded archive preflight and keep generated display names separate from path/identity validation. These adaptations do not retain or claim GT Tools' complete runtime.

```text
MIT License

Copyright (c) 2020 Guilherme Trevisan

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Reference-only research

Carton at `c417c4f2e8ed5fec70f4366a10d6ac58419d08f9` was read for lifecycle/test ideas. Its package metadata declares MIT, but an exact root license notice was unavailable. No Carton source or tests are included.

Maya Drag and Drop Installer at `9f14647da6e174b7c95fd917baca55eed53005af` was read for historical packaging context only. No source, asset, drop hook or Shelf installer is included.

