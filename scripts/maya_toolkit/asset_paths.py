"""Resolve local references from FBX metadata and preview reports before reading files."""
import os
from pathlib import Path, PureWindowsPath
import stat


def local_file_path(raw, asset_dir=None, *, literal=False):
    """Scene-declared bindings stay under asset_dir. A caller-supplied absolute input may be elsewhere."""
    if not isinstance(raw, str) or not raw or "\x00" in raw or (not literal and any(c in raw for c in "<>#%$")):
        return None
    windows = PureWindowsPath(raw)
    path = Path(raw)
    if any(part == ".." or part.endswith((".", " ")) or PureWindowsPath(part).is_reserved()
           for part in windows.parts if part != windows.anchor):
        return None
    if (raw.replace(chr(92), "/").startswith("//") or ":" in raw[len(windows.drive):] or windows.is_reserved()
            or (windows.anchor and not path.is_absolute())):
        return None
    if not path.is_absolute():
        if asset_dir is None or ".." in path.parts or ".." in windows.parts:
            return None
        path = Path(asset_dir) / path
    if asset_dir is not None and (not path.is_relative_to(asset_dir) or ".." in path.parts):
        return None
    if os.name == "nt":
        from ctypes import windll
        if windll.kernel32.GetDriveTypeW(path.anchor) == 4:  # DRIVE_REMOTE
            return None
    # Avoid following a junction or link to a location outside the declared local path.
    for entry in (*reversed(path.parents), path):
        try:
            mode = entry.lstat()
        except FileNotFoundError:
            break
        except OSError:
            return None
        if stat.S_ISLNK(mode.st_mode) or getattr(mode, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            return None
    return path
