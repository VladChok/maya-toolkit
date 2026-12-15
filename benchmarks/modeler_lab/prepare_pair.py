"""Default action is a read-only verification. No native or model action exists here."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from modeler_lab import plan

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--prepare',action='store_true')
    cli.add_argument('--version',type=int,default=3,choices=range(1,100),metavar='N')
    args=cli.parse_args()
    root=plan.LAB/f'pair-{args.version:02}'
    pair=plan.prepare(root) if args.prepare else plan.verify(root)
    print(pair['stage'],root)
    print('plan',plan.pin(root/'plan.json'))
    print('both scenes',pair['common']['scene'])
    print('reference images',len(list((root/'refs').glob('*.png'))))
