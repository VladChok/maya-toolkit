"""Reconcile existing observations offline. No provider or renderer is started."""
import argparse
import json
from pathlib import Path
from .analysis import match, open_package


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package",type=Path,required=True)
    parser.add_argument("--observations",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    package,_=open_package(args.package)
    report=match(package,json.loads(args.observations.read_text(encoding="utf-8")))
    with args.output.open("x",encoding="utf-8") as stream:
        json.dump(report,stream,indent=2,allow_nan=False)


if __name__=="__main__":
    main()
