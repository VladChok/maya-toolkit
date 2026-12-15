"""Identical optional compact mesh description for both arms. No art preset or scene writes."""
import json
from unittest.mock import patch
from .front import fit
from modeler_lab import astra,bridge,cycle
from modeler_lab.plan import save,digest,encode,require

EXTRA="""
The supplied grid is approximate (up to 0.204 cm error). The tool also accepts a compact mesh based on
the actual evaluated Maya surface. Use this compact format to avoid transmitting thousands of floats.
Supply mesh = {"outline":[[x,y,h],...],"interior":[[x,y,h],...],"gap":0.04}.
Each point is in world centimetres. h is the desired positive offset in Z above the actual surface.
You design every point. Outline is one SIMPLE ordered perimeter, without closing duplicate.
Go around all tips, notches and the base. Use 14-30 bold, well-spaced perimeter points and 4-16 strictly
interior points to sculpt your ridge, directional facets and transitions. Keep points separated (>0.15 cm).
Avoid narrow tips folded back on themselves. Keep a margin for interpolation over folds (e.g. perimeter
heights around .85 and high ridges around 1.4). Front and rear use a shared projected triangulation with
edge refinement on folds, split planar UV shells and flat normals. The backing is lifted locally for clearance.
Check actual measurements and PNGs before deciding. For a revision supply the entire revised mesh.
Do not output your proposal as prose. Call the appropriate tool(s), then answer ONLY with the JSON action.
Use the current frame string verbatim. Finish only on a subsequent turn after visual inspection.
"""


def catalog(arm):
    tools=bridge.catalog(arm)
    props=tools[0]['inputSchema']['properties']
    def points(low,high):
        return dict(type='array',minItems=low,maxItems=high,
                    items=dict(type='array',items=dict(type='number'),minItems=3,maxItems=3))
    compact=dict(type='object',properties=dict(outline=points(3,40),interior=points(0,24),
                 gap=dict(type='number',minimum=.02,maximum=.09)),required=['outline','interior','gap'],
                 additionalProperties=False)
    props['mesh']=dict(anyOf=[compact,props['mesh']])
    return tools


class Artist(cycle.Trial):
    def __init__(self,arm,folder,host,ask):
        from .compact import bounded
        super().__init__(arm,folder,host,bounded(ask,folder))
        if arm=='B' and folder.parent.name=='run-04':
            from .resume import restore
            self.ask=restore(self,ask)

    def dispatch(self,name,args):
        if name==self.tools[0]['name'] and 'outline' in args.get('mesh',{}):
            require(args.get('frame')==self.frame and not self.proposed and not self.wrote,'FRAME')
            save(self.folder/f'artist-{self.turn}.json',args)
            full=fit(self.source,args['mesh'])
            args=dict(args,mesh=full)
        return super().dispatch(name,args)


def control(controller,*args):
    original=cycle.prompt
    with patch.object(astra,'catalog',catalog), patch.object(cycle,'catalog',catalog), \
         patch.object(cycle,'Trial',Artist), patch.object(cycle,'prompt',lambda:original()+EXTRA):
        return controller(*args)
