"""Run under mayapy in a fresh process. Dry-run is the default."""
import argparse
import json
from pathlib import Path
from .worker import run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, type=Path)
    contracts = parser.add_mutually_exclusive_group()
    contracts.add_argument("--clean-contract-sha256", help="Operator pin of the local normalized Clean handoff")
    contracts.add_argument("--portable-contract-sha256", help="Operator pin of a portable static Clean package")
    parser.add_argument("--qa-root", type=Path, help="Private process root with profile and workspace")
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
    native_pin = args.clean_contract_sha256 or args.portable_contract_sha256
    if bool(native_pin) != bool(args.qa_root):
        parser.error("The native handoff requires both its independent contract SHA and the QA root")
    if native_pin:
        from ..clean_handoff import qa_host
        from .worker import native_adapter
        try:
            _, manifest = native_adapter(args).custody(args.model.absolute().parent,native_pin)
            qa_host(args.qa_root,manifest,initialized=False)
        except Exception as exc:
            if not args.portable_contract_sha256:
                raise
            print(json.dumps(dict(status="HOLD",phase="before_maya_startup",reason=str(exc))))
            return 2
    import maya.standalone
    maya.standalone.initialize(name="python")
    try:
        if native_pin:
            import maya.cmds as cmds
            cmds.workspace(str(args.qa_root.resolve()/"workspace"),openWorkspace=True)
        report = run(args)
        print(json.dumps(dict(status=report["status"], plan=report.get("plan"), failure=report.get("failure"))))
        return 0 if report["status"] in {"DRY_RUN","TECHNICALLY_VERIFIED","INSPECTION_ONLY"} else 2
    finally:
        maya.standalone.uninitialize()


if __name__ == "__main__":
    raise SystemExit(main())
