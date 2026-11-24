import json, os, sys, tempfile, traceback
from pathlib import Path

root = Path(__file__).resolve().parent
release = root.parents[1] / "scripts"
temporary = tempfile.TemporaryDirectory(prefix="smartmirror-v1-qa-")
profile = Path(temporary.name)
os.environ.update(MAYA_APP_DIR=str(profile), MAYA_SKIP_USERSETUP_PY="1",
                  CLEAR_AUTOSTART_DISABLED="1", CLEAR_SMART_MIRROR_ISOLATED="1")
sys.dont_write_bytecode = True
sys.path.insert(0,str(release))
from maya import standalone
standalone.initialize()
from maya import cmds
from maya.api import OpenMaya as om
from SmartMirror import engine,seam
from fixtures import ring_mesh

out = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd() / "smartmirror-regression.json"
report = dict(maya=cmds.about(installedVersion=True), cases={}, cube_axis_checks=0)

def save(status):
    report["status"]=status
    out.write_text(json.dumps(report,indent=2),encoding="utf8")

def mirror(node, axis="X", space="World", expected="found", exact=False, repeat=False):
    path=engine.mesh_path(node)
    transform=cmds.xform(node,q=True,worldSpace=True,matrix=True)
    points=om.MFnMesh(path).getPoints(om.MSpace.kWorld)
    plane=engine.plane_for(node,axis=axis,space=space)
    candidate=seam.resolve(path,plane,.05)
    assert candidate.state==expected,(node,candidate)
    if exact:
        assert seam.projected(path,plane,candidate.vertices)=={}
    output=engine.apply(node,plane,seam_vertices=candidate.vertices or None)
    result_path=engine.mesh_path(output)
    result=seam.inspect(result_path)
    assert not any(result[k] for k in ("laminaFaces","nonManifoldVertices","nonManifoldEdges",
                                         "duplicate_faces","degenerate_faces","boundary")),result
    output_points=om.MFnMesh(result_path).getPoints(om.MSpace.kWorld)
    def key(p):return tuple(round(v,5) for v in (p.x,p.y,p.z))
    values={key(p) for p in output_points}
    assert len(values)==len(output_points),node
    assert all(key(p-plane.source*2*plane.distance(p)) in values for p in output_points),node
    assert all(abs(a-b)<1e-7 for a,b in zip(transform,cmds.xform(output,q=True,worldSpace=True,matrix=True)))
    assert all((a-b).length()<1e-8 for a,b in zip(points,om.MFnMesh(path).getPoints(om.MSpace.kWorld)))
    if repeat:
        next_result=mirror(output,axis,space,exact=True)
        assert all(next_result[k]==result[k] for k in ("vertices","edges","faces"))
    return result

def test_guard(name, coordinates, expected):
    shape=om.MFnMesh().create([om.MPoint(*p) for p in coordinates],[len(coordinates)],list(range(len(coordinates))))
    path=om.MDagPath.getAPathTo(shape)
    plane=engine.plane_for(None)
    try:
        seam.projected(path,plane,(0,))
    except ValueError as error:
        assert expected in str(error),str(error)
        report["cases"][name]=str(error)
    else:
        raise AssertionError(name)

try:
    original=cmds.polyCube(subdivisionsX=2)[0]
    report["cases"]["original_cube_exact_and_repeat"]=mirror(original,exact=True,repeat=True)
    report["cases"]["sphere"]=mirror(cmds.polySphere(subdivisionsY=20)[0],"Y",exact=True)
    report["cases"]["cylinder_ngon_caps"]=mirror(cmds.polyCylinder(subdivisionsY=2)[0],"Y",exact=True)
    report["cases"]["closed_low_poly"]=mirror(ring_mesh("LowPoly",[-2,0,2]),exact=True)
    report["cases"]["irregular_displaced_rows"]=mirror(ring_mesh("Spacing",[-2,-.21,[.02,-.012,.015,-.007],.17,2]))
    triangles=ring_mesh("Triangles",[-2,[.025,-.01,.02,-.01],2])
    cmds.polyTriangulate(triangles,constructionHistory=False)
    report["cases"]["triangles"]=mirror(triangles)
    ngon=cmds.polyCylinder(subdivisionsY=2)[0]
    pts=om.MFnMesh(engine.mesh_path(ngon)).getPoints(om.MSpace.kWorld)
    for i,p in enumerate(pts):
        if abs(p.y)<1e-7:
            cmds.move(0,.025,0,f"{ngon}.vtx[{i}]",relative=True,worldSpace=True)
    report["cases"]["shifted_seam_and_ngon_caps"]=mirror(ngon,"Y")
    for name, scale in (("negative_scale",(-1.2,1.1,1.4)),("nonuniform_scale",(1.3,.65,1.7))):
        node=ring_mesh(name,[-2,.02,2])
        cmds.xform(node,translation=(3,5,-2),rotation=(25,-32,17),scale=scale)
        report["cases"][name]=mirror(node,space="Object",repeat=True)
    test_guard("true_inversion",[(1,0,0),(.25,0,0),(.25,1,0)],"invert face")
    test_guard("true_collapse",[(1,0,0),(0,0,0),(0,1,0)],"collapse")
    test_guard("local_ngon_fold",[(1,0,0),(.25,0,0),(2,1,0),(2,3,0),(0,3,0)],"invert a triangle")
    cmds.file(new=True,force=True)
    for x in range(1,11):
        for y in range(1,11):
            for z in range(1,11):
                node=cmds.polyCube(subdivisionsX=x,subdivisionsY=y,subdivisionsZ=z,constructionHistory=False)[0]
                path=engine.mesh_path(node)
                source=om.MFnMesh(path)
                for axis,count in zip("XYZ",(x,y,z)):
                    plane=engine.plane_for(node,axis=axis)
                    candidate=seam.resolve(path,plane,.05)
                    assert candidate.state==("found" if count%2==0 else "none"),(x,y,z,axis,candidate)
                    aligned=seam.projected(path,plane,candidate.vertices)
                    assert not aligned,(x,y,z,axis)
                    data=engine.build(path,plane,aligned=aligned,validate_seam=bool(candidate.vertices))[0]
                    output=om.MFnMesh(data)
                    # An odd count adds a seam; an even count keeps existing topology.
                    assert output.numPolygons>=source.numPolygons,(x,y,z,axis)
                    if count%2==0:
                        assert output.numVertices==source.numVertices and output.numPolygons==source.numPolygons,(x,y,z,axis)
                    report["cube_axis_checks"]+=1
                cmds.delete(node)
        save("RUNNING")
    save("PASS")
except Exception:
    report["traceback"]=traceback.format_exc()
    save("FAIL")
    raise
finally:
    standalone.uninitialize()
