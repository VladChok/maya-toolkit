"""M5: inspect a pinned Modeler Lab export and derive a disposable layout task.

Read data only. Does not load a .mb, install FORGE or issue any grant.
"""
from collections import Counter
import json
import math
from pathlib import Path
import sys
import oracle as O
from evidence import require

PINS = {
    "Tron.fbx":"ecd86cbbfe1f7a56f5fa85ac3a7265a78f76493ea5cad6960b3bb4dab91c7986",
    "Tron_baseline.mb":"23a2da91e2108c985830703847fb3acddc1d888e2d97e5d9f1f82ec416fbf3d6",
    "mesh.json":"3ca45a901787cfd60bb5fec1dbb2c7cae0e7ab94cb4c1a57c0d1e73d31ca2022",
    "baseline.json":"279d4c311caf8ef7007fa97d8dbe4a5280d3c59723ab1b455274d636ecaef957",
    "uv.json":"dbfdc9660e1e294d557b50546e649de02ffdc7faa7a384b3c83500aa63b35bd2",
}


def uv_shells(layer, faces):
    coords, counts, indices = layer["uv"], layer["counts"], layer["indices"]
    require(all(len(pair)==2 and all(math.isfinite(n) for n in pair) for pair in coords), "UV_COORDS")
    require(counts == list(map(len, faces)) and sum(counts)==len(indices), "UV_ASSIGNMENT")
    require(set(indices)==set(range(len(coords))), "UV_INDEX")
    parent = list(range(len(coords)))
    def root(x):
        while x != parent[x]:
            x = parent[x]
        return x
    pos = 0
    for k in counts:
        for j in indices[pos+1:pos+k]:
            parent[root(j)] = root(indices[pos])
        pos += k
    return len({root(i) for i in range(len(coords))})


def layout(bounds):
    # Place four removable 1 cm registration blocks around a display footprint.
    # Inner faces are 1 cm beyond the rounded-out XZ extents. Base at y = 0.
    lo, hi = bounds
    xs = [math.floor(lo[0])-1.5, math.ceil(hi[0])+1.5]
    zs = [math.floor(lo[2])-1.5, math.ceil(hi[2])+1.5]
    return dict(kind="assembly.create",items=[dict(shape="cube",name="Forge_"+side+face,
                xyz=[x,0.5,z]) for side,x in zip(("Left","Right"),xs)
                for face,z in zip(("Rear","Front"),zs)])


def verify_layout(bounds, plan):
    # Verify actual projected cube extents against the mesh envelope, independently
    # from the name/order of each item. No editing the Modeler source.
    lo, hi = bounds
    corners, gaps = set(), []
    for item in plan["items"]:
        x,y,z = item["xyz"]
        require(item["shape"] == "cube" and y == .5, "REGISTRATION_BLOCK")
        sides = []
        for k,center in ((0,x),(2,z)):
            left = lo[k] - (center + .5)
            right = (center - .5) - hi[k]
            gap = max(left,right)
            require(1 <= gap < 2, "FOOTPRINT_CLEARANCE")
            gaps.append(gap)
            sides.append(left > right)
        corners.add(tuple(sides))
    require(len(corners)==len(plan["items"])==4, "CORNER_COVERAGE")
    return dict(corners=len(corners),minimum_gap_cm=min(gaps),maximum_gap_cm=max(gaps))


def audit(folder):
    for name, pin in PINS.items():
        require(O.sha(folder/name)==pin, "SOURCE_DRIFT "+name)
    mesh, = O.load(folder/"mesh.json")
    base = O.load(folder/"baseline.json")
    points, faces = mesh["points"], mesh["faces"]
    require(all(len(p)==3 and all(math.isfinite(x) for x in p) for p in points), "POINTS")
    bounds = [[f(axis) for axis in zip(*points)] for f in (min,max)]
    edges = Counter(tuple(sorted((a,b))) for face in faces for a,b in zip(face,face[1:]+face[:1]))
    counts = dict(vertices=len(points),polygons=len(faces),triangles=sum(len(face)-2 for face in faces))
    require(all(base[k]==v for k,v in counts.items()) and bounds==base["bounds"]
            and set(edges.values())=={2} and len(edges)==2979 and len(mesh["triangles"])==counts["triangles"],
            "GEOMETRY_DRIFT")
    layer = mesh["layers"]["map1"]
    shells = uv_shells(layer,faces)
    require(shells == O.load(folder/"uv.json")["shells"] == 27, "UV_DRIFT")
    damaged = dict(layer, indices=layer["indices"][:-1])
    try:
        uv_shells(damaged,faces)
    except ValueError as exc:
        require(str(exc)=="UV_ASSIGNMENT","UNEXPECTED_ERROR")
    else:
        raise ValueError("UNDETECTED_UV_FAULT")
    plan = layout(bounds)
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"scripts"))
    from maya_toolkit.code_mode.v1.b1.contract import assembly, plan_digest
    assembly(plan)
    return dict(asset="Modeler Lab P03 Tron",mode="offline_export_only",pins=PINS,**counts,
                registration=verify_layout(bounds,plan),
                edges=len(edges),bounds=bounds,uv_shells=shells,uv_count=len(layer["uv"]),
                injected_missing_uv_index="detected",candidate_plan=plan,plan_digest=plan_digest(plan),
                agent_runs=0,native_asset_execution="HOLD",defect_verdict_56="NOT_EVALUATED")


if __name__ == "__main__":
    print(json.dumps(audit(Path(sys.argv[1])), indent=2))
