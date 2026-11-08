"""Open the same read-only native widgets with ordinary Python, never Maya."""
from pathlib import Path
import argparse
import sys


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library-root', type=Path,
                        help='Explicit existing P1.3 root; never initialized here')
    args = parser.parse_args(argv)
    if Path(sys.executable).stem.casefold() in {'maya', 'mayapy'}:
        parser.error('Use ordinary CPython for this offline preview; Maya has a separate gate')
    from PySide6 import QtWidgets
    from .projection import ReadOnlyLibrary
    from .panel import create_panel
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(['ToolVault P1.4 OFFLINE'])
    reader = ReadOnlyLibrary(args.library_root) if args.library_root is not None else None
    panel = create_panel(reader, runtime_version='2026.3', runtime_kind='OFFLINE')
    panel.show()
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())
