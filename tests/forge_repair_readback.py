"""Run one output verification phase inside an operator-provisioned, fresh QA mayapy."""
import argparse
from pathlib import Path

from maya_toolkit import clean_handoff, forge_validation, shared_asset
from maya_toolkit.mirror_texture_transfer.files import read_bound_json


def main():
    p = argparse.ArgumentParser()
    p.add_argument("phase", choices=("seal", "open", "review-save", "review-read"))
    for name in ("qa", "package", "host", "report"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--seal", required=True)
    p.add_argument("--host-pin", required=True)
    p.add_argument("--execution", type=Path)
    p.add_argument("--execution-pin")
    p.add_argument("--approved")
    p.add_argument("--out", type=Path)
    p.add_argument("--kind", choices=("CLEAN_STRICT", "PRESERVE_VERIFIED", "REPAIRED"))
    p.add_argument("--model", type=Path)
    p.add_argument("--model-pin")
    args = p.parse_args()
    host = read_bound_json(args.host, args.host_pin)
    clean_handoff.qa_host(args.qa, host, initialized=False)
    import maya.standalone
    maya.standalone.initialize(name="python")
    try:
        from maya import cmds
        cmds.workspace(str(args.qa / "workspace"), openWorkspace=True)
        clean_handoff.qa_host(args.qa, host)
        if args.phase == "seal":
            evidence = forge_validation.validate_repair(args.package, args.seal, args.execution, args.execution_pin,
                                                        args.approved, args.out, args.qa)
        elif args.phase == "open":
            evidence = forge_validation.reopen_repair(args.package, args.seal, args.qa)
        elif args.phase == "review-save":
            evidence = forge_validation.save_review(args.package, args.seal, args.kind, args.qa, args.model)
        else:
            evidence = forge_validation.verify_review(args.package, args.seal, args.kind, args.qa,
                                                      args.model, args.model_pin)
        shared_asset.write_new(args.report, evidence)
    finally:
        maya.standalone.uninitialize()


if __name__ == "__main__":
    main()
