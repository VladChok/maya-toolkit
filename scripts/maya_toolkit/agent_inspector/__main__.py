"""Run under mayapy in a fresh process. Dry-run is the default."""
import argparse
import json
from pathlib import Path
from .worker import run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path, help="New directory")
    parser.add_argument("--texture", type=Path)
    parser.add_argument("--source", help="Painted mesh")
    parser.add_argument("--target", help="Opposite writable mesh")
    parser.add_argument("--history", type=Path, help="Optional historical MAYA-025 report for comparison")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--apply", action="store_true", help="Execute the registered copy-only plan")
    modes.add_argument("--dry-run", action="store_true")
    parser.add_argument("--general-repair", action="store_true", help="Plan registered static-mesh repairs")
    parser.add_argument("--visual-capture", action="store_true", help="Create a read-only diagnostic image package")
    parser.add_argument("--asset-profile", type=Path, help="Optional visual asset profile JSON")
    parser.add_argument("--pivot-strategy", choices=("keep","bounds-center","bounds-base"), default="keep")
    parser.add_argument("--approve-plan", help="Confirm the exact digest shown by the dry-run for a reviewed edit")
    args = parser.parse_args()
    if args.visual_capture and (args.apply or args.approve_plan or args.general_repair or args.source or args.target or args.history):
        parser.error("--visual-capture runs separately from repairs and mirror requests")
    if args.asset_profile and not args.visual_capture:
        parser.error("--asset-profile requires --visual-capture")
    if args.general_repair and (args.source or args.target or args.history):
        parser.error("--general-repair requires a separate run from a mirror pair or UV history")
    if args.pivot_strategy != "keep" and not args.general_repair:
        parser.error("--pivot-strategy requires --general-repair")
    import maya.standalone
    maya.standalone.initialize(name="python")
    try:
        report = run(args)
        print(json.dumps(dict(status=report["status"], plan=report.get("plan"), failure=report.get("failure"))))
        return 0 if report["status"] in {"DRY_RUN","TECHNICALLY_VERIFIED","INSPECTION_ONLY"} else 2
    finally:
        maya.standalone.uninitialize()


if __name__ == "__main__":
    raise SystemExit(main())
