"""Install or roll back an edition in a newly initialized disposable profile."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from maya_toolkit.code_mode.v1 import VERSION
from maya_toolkit.code_mode.v1.install import initialize, install, rollback, exclusive, verify

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('init','install','status','rollback','recover','grant-inspect','grant-model',
                                          'revoke','stop'))
    parser.add_argument('--profile', type=Path, required=True)
    parser.add_argument('--bridge-source', type=Path)
    parser.add_argument('--p04-source', type=Path)
    parser.add_argument('--version', default=VERSION)
    parser.add_argument('--history')
    args = parser.parse_args()
    if args.action == 'init':
        result = dict(root=str(initialize(args.profile)))
    elif args.action in ('recover','grant-inspect','grant-model','revoke','stop'):
        from maya_toolkit.code_mode.v1.install import root_for, plain
        root_for(args.profile)
        folder = plain(args.profile).parent
        if args.action == 'recover':
            from maya_toolkit.code_mode.v1.recovery import inspect_offline
            result = inspect_offline(folder)
        else:
            from maya_toolkit.code_mode.v1.operator import submit
            result = submit(folder,args.action)
    elif args.action == 'install':
        if not args.bridge_source or not args.p04_source:
            parser.error('install requires --bridge-source and --p04-source')
        result = install(args.profile,args.bridge_source,args.p04_source,args.version)
    elif args.action == 'rollback':
        result = rollback(args.profile,args.history)
    else:
        with exclusive(args.profile) as root:
            result = json.loads((root/'active.json').read_bytes())
            verify(root,result)
    print(json.dumps(result))

if __name__ == '__main__':
    main()
