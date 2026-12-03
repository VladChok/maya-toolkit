"""Run exactly one owned P01.1 diagnostic session on the pinned staged fixture."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

TOOLS=Path(__file__).resolve().parents[1]
ROOT=TOOLS.parent


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arm',choices=('idle','snapshot','connected','read','reconnect','wheel-open','wheel-guarded'))
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--fixture',type=Path,required=True)
    parser.add_argument('--stage',type=Path,required=True)
    parser.add_argument('--baseline-receipt',type=Path,help='Previous verified disposable installation manifest')
    args=parser.parse_args()
    sys.path[:0]=[str(TOOLS),str(ROOT/'scripts')]
    if args.baseline_receipt:
        release=args.baseline_receipt.resolve().parent
        manifest=args.baseline_receipt.read_bytes()
        if hashlib.sha256(manifest).hexdigest()!=BASE_MANIFEST:
            raise RuntimeError('BASELINE_INSTALL_MANIFEST_DRIFT')
        for name,pin in json.loads(manifest)['files'].items():
            if hashlib.sha256((release/name).read_bytes()).hexdigest()!=pin:
                raise RuntimeError('BASELINE_INSTALL_BYTES_CHANGED')
        sys.path.insert(0,str(release/'scripts'))
        # Select this edition before the common external launcher imports the installer.
        from maya_toolkit.code_mode.v1 import install
        if not Path(install.__file__).resolve().is_relative_to(release):
            raise RuntimeError('BASELINE_INSTALLER_REQUIRED')
    from forge_camera_fixture import PINS, file_sha
    from forge_owner import check_runtime, check_install
    from code_mode_p032b_run import run
    from maya_toolkit.code_mode.v1.install import plain
    fixture=plain(args.fixture)
    if any(file_sha(plain(fixture/name))!=pin for name,pin in PINS.items()):
        raise RuntimeError('INPUT_PIN_DRIFT')
    bridge=Path.home()/'Documents/maya/2026/scripts'
    service=Path(os.environ['LOCALAPPDATA'])/'MeshScout/forge-p04/p04'
    stage=plain(args.stage)
    check_install(stage,bridge,service)
    settings=dict(arm=args.arm,fixture=str(fixture),launcher_pin=check_runtime(ROOT),
                  edition='054721b' if args.baseline_receipt else 'instrumented')
    mode='queue' if args.arm in ('idle','snapshot','wheel-open','wheel-guarded') else 'v1-session'
    return run(stage,plain(args.output),bridge,mode,service,camera_study=settings,
               qualification_viewport=args.arm!='wheel-open')


BASE_MANIFEST = 'e9f9a1772e56b23d86fed2e02046a2cc980b6650960af80e28bae932c6e915ad'

if __name__=='__main__':
    sys.exit(main())
