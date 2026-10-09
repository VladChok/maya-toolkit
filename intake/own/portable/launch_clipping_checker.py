# Paste this file into Maya Script Editor (Python) and run it,
# or run it directly as a file (e.g. via "Source Script...").

import importlib
import os
import sys

# When this file is run as a real file (Source Script, drag-and-drop onto
# a shelf, etc.) Maya gives it a proper __file__, so the tool folder is
# whatever folder this script itself lives in -- portable across machines.
# When it's pasted into the Script Editor and run from there, __file__
# does not exist, so fall back to the studio-default path below (edit it
# once for your machine if the tool lives somewhere else).
try:
    TOOL_FOLDER = os.path.dirname(os.path.abspath(__file__))
except NameError:
    TOOL_FOLDER = os.path.join(os.path.expanduser("~"), "Documents", "maya", "2026", "scripts")

if TOOL_FOLDER not in sys.path:
    sys.path.insert(0, TOOL_FOLDER)

import clipping_checker

importlib.reload(clipping_checker)
clipping_checker.show()
