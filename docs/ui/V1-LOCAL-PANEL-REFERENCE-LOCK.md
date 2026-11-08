# V1 local panel reference lock

Direct build within the existing ToolVault design system, not a Maya UI redesign.
Method: Refero Design skill, existing product reference plus bundled craft-details
guidance for visible focus, form labels and clear empty/error states.

## References and decisions before implementation

| Decision | Source | Preserved role |
| --- | --- | --- |
| Dark graphite canvas `#14171b`, surface `#1b2026`, raised controls `#242b32`, text `#edf1f5`, border `#39424d` | Existing W3.2 `toolvault/ui/registry.css` | Existing product chrome and density, no new visual theme. |
| Teal `#83d9cb`, amber `#ffcc79` | Existing Graphite tokens, user request for colored type icons | Teal accents/Python type mark, amber focus/MEL type mark; text also states language. |
| Search and categories above list, source inspector beside list | Graphite Registry workspace/Inspector, mandatory user workflow | Find tools first; inspect exact source before review or permission. |
| Favorites filter and labeled buttons | User compact panel brief | Visible labels accompany color; no icon-only permission actions. |
| Distinct trust, review, permission and run confirmations, default No | User execution boundary | Discovery never implies execution authority. |
| Resizable splitter, minimum usable width, Ctrl+F, tab focus | Existing resize/keyboard donor and bundled craft-details focus guidance | Keep source inspection usable in a compact Maya dialog. |
| Plain text labels/source/results | Existing hostile-name rendering rules | Metadata is data and cannot inject rich text or commands. |

Primary reference is the existing Graphite system. Secondary references are the
user's Maya panel workflow and the bundled form/focus guidance. No external visual
redesign or generated bitmap is needed. Preserve the browser Graphite files and
their Native identity pins. The new Qt panel shares their colors and interaction
hierarchy; it does not claim to reuse DOM components inside Maya.

## Validation boundary

Ordinary CPython with real offscreen Qt widgets may validate layout and signals
against explicit Maya test doubles. Such images must be labeled OFFLINE QT / NOT
MAYA. Actual Maya screenshots, docking/focus/lifetime and runtime compatibility
remain blocked behind the separate G4 gate. No offline screenshot substitutes for
the required actual Maya acceptance.
