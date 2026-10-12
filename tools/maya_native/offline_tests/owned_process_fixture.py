"""Fixed ordinary-CPython child; explicit controls only, no arbitrary commands."""
import ctypes as C
import os
from pathlib import Path
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import g4_supervisor as g


def local_file(name):
    g.require(name in ("fixture.bin", "frame.bin", "peer.json"), "fixture: file")
    p = Path.cwd() / name
    stat = p.lstat()
    g.require(p.is_file() and stat.st_nlink == 1 and not p.is_symlink()
              and not getattr(stat, "st_file_attributes", 0) & 0x400,
              "fixture: alias/reparse")
    return p


def main():
    g.require(sys.implementation.name == "cpython" and os.name == "nt"
              and Path(sys.executable).name.lower() == "python.exe",
              "fixture: ordinary CPython")
    g.require(Path.cwd().name.startswith("toolvault-g4-control-"), "fixture: private cwd")
    g.require(len(sys.argv) in (2, 3, 5), "fixture: argv")
    mode = sys.argv[1]
    g.require(mode in ("idle", "open", "pipe", "creator", "controller"), "fixture: mode")
    win = g.Win()
    if mode == "controller":
        g.require(len(sys.argv) == 5, "fixture: controller argv")
        handles = [int(x) for x in sys.argv[2:4]]
        g.require(all(0 < h < 2**64 for h in handles), "fixture: inherited handles")
        g.controller_death_fixture(win, *handles, sys.argv[4])
        return 0
    if mode == "creator":
        g.require(len(sys.argv) == 2, "fixture: creator argv")
        g.creator_fixture(win)
        return 0
    if mode == "idle":
        g.require(len(sys.argv) == 2, "fixture: idle argv")
        time.sleep(5)  # Self-exit bound if controller disappears.
        return 0
    if mode == "open":
        g.require(len(sys.argv) == 2, "fixture: open argv")
        # Only the fixed synthetic data file. This may wait on the parent's
        # RWH guard; the parent owns a kill-on-close Job and retained handle.
        with win.handle(win.k.CreateFileW(str(local_file("fixture.bin")),
                                          0xC0000000, 7, None, 3, 0x200000 | 0x80, None)):
            pass
        return 0
    g.require(len(sys.argv) == 3, "fixture: pipe argv")
    spec = g.strict_json(local_file("peer.json").read_bytes())
    g.exact_keys(spec, ("process", "token"), "fixture peer")
    frame = local_file("frame.bin").read_bytes()
    g.pipe_client_send(win, sys.argv[2], spec["process"], spec["token"], frame,
                       g.Deadline.after(5))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (g.Refusal, OSError):
        raise SystemExit(70)