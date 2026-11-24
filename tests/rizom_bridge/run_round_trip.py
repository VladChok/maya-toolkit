import os, sys, argparse, tempfile
from pathlib import Path
from types import SimpleNamespace
parser = argparse.ArgumentParser(description="Run with mayapy in a disposable Maya profile.")
parser.add_argument("--rizom", required=True, type=Path)
args = parser.parse_args()
artifacts = tempfile.TemporaryDirectory(prefix="rizom-regression-")
root = Path(artifacts.name)
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import maya.standalone
maya.standalone.initialize()
import maya.cmds as c
from maya.api import OpenMaya as om
import maya.mel as mel
from RizomBridge.RizomUVBridge import RizomUVBridgeWindow as W
from RizomBridge.link_worker import LinkWorker
class Harness:
    conf = SimpleNamespace(upaxis="y", exportFile=(root / "qa.fbx").as_posix())
    indexed_mesh = staticmethod(W.indexed_mesh)
    selected_mesh_transforms = staticmethod(W.selected_mesh_transforms)
    build_export_index = W.build_export_index
    export_staged_meshes = W.export_staged_meshes
    fbx_export = W.fbx_export
    stage_fbx = W.stage_fbx
    resolve_target = staticmethod(W.resolve_target)
    transfer_fbx = W.transfer_fbx
    scene_identity = W.scene_identity
    commit_exchange = W.commit_exchange
    restore_exchange = W.restore_exchange
    exchange_digest = staticmethod(W.exchange_digest)
    _link_busy = False
    btn_import = SimpleNamespace(setEnabled=lambda value: None)
    def exchange_status(self, *args):
        print(*args, flush=True)

h=Harness()
print('MAYA', c.about(version=True), c.about(apiVersion=True), flush=True)
c.undoInfo(state=True)
group=c.group(empty=True, name="batch")
for n, offset in (("A", 1), ("B", 7)):
    c.namespace(add=n)
    node=c.polyCube(name=n+":mesh", sx=1 if n=="A" else 2)[0]
    shape=c.listRelatives(node, shapes=True, fullPath=True)[0]
    c.rename(shape, n+":sameShape")
    c.parent(node, group)
    c.setAttr(node+".translateX",offset)
    c.polyColorSet(node, create=True, colorSet="sample")
    c.polyColorPerVertex(node+".vtx[*]", rgb=(0.7,0.2,0.3))
    mat=c.shadingNode("lambert", asShader=True, name=n+":sampleMaterial")
    sg=c.sets(renderable=True, noSurfaceShader=True, empty=True, name=n+":sampleSG")
    c.connectAttr(mat+".outColor",sg+".surfaceShader")
    c.sets(node+".f[0]",forceElement=sg)
    c.polyNormalPerVertex(node+".vtx[0]", xyz=(1,0,0))
c.select("A:mesh", "B:mesh")
c.select("A:mesh")
assert list(h.build_export_index()) == ["RIZ_000001"]
root_collision=c.polyCube(name="RIZ_000001")[0]
c.select("A:mesh")
collision_path=(root/"single.fbx").as_posix()
h.export_staged_meshes(collision_path,h.build_export_index())
assert c.objExists(root_collision)
c.delete(root_collision)
c.select("A:mesh.f[0]")
assert h.selected_mesh_transforms() == ["|batch|A:mesh"]
c.select(group, "A:mesh", "B:mesh.f[1]")
index=h.build_export_index()
assert len(index)==2
c.file(rename=(root/"isolated.ma").as_posix())
c.file(save=True, type="mayaAscii", force=True)
selection=c.ls(selection=True,long=True)
before=set(c.ls(long=True))
gen=root/"sessions"/"qa"
gen.mkdir(parents=True,exist_ok=True)
fbx=(gen/"qa.fbx").as_posix()
h.export_staged_meshes(fbx,index)
assert set(c.ls(long=True))-before <= {"fbxmaya"}, set(c.ls(long=True))-before
assert c.ls(selection=True,long=True)==selection
with h.stage_fbx(fbx, inspect_only=True) as (meshes, _, __):
    print("FBX", meshes, flush=True)
    names={key.rsplit("|",1)[-1].rsplit(":",1)[-1] for key in meshes}
    assert names==index.keys(), names

def snapshot():
    out={}
    for _, identity, _ in index.values():
        target=h.resolve_target(identity, identity)
        shape,=c.listRelatives(target, shapes=True, noIntermediate=True, type="mesh", fullPath=True)
        dag=om.MSelectionList().add(shape).getDagPath(0)
        fn=om.MFnMesh(dag)
        materials, assignments=fn.getConnectedShaders(0)
        properties=(target, shape, h.indexed_mesh(target),
                    tuple(om.MFnDependencyNode(m).uuid().asString() for m in materials),
                    tuple(assignments), tuple(tuple(v) for v in fn.getNormals()),
                    tuple(fn.getColorSetNames()), tuple(tuple(v) for v in fn.getColors("sample")))
        uv=tuple((tuple(map(tuple,fn.getUVs(name))), tuple(map(tuple,fn.getAssignedUVs(name))))
                 for name in fn.getUVSetNames())
        out[identity]=(properties,uv)
    return out

def properties(snap):
    return {key: row[0] for key,row in snap.items()}

os.environ["RIZOM_P11_ISOLATED"]="1"
worker=LinkWorker(args.rizom.resolve())
try:
    print("LINK", worker.ensure(), flush=True)
    c.select("A:mesh")
    single=h.build_export_index()
    worker.load(collision_path, list(single["RIZ_000001"][2][0]))
    worker.client.Deform({"WorkingSet":"Visible","PrimType":"Island","Transform":[1,0,0.37,0,1,0.21,0,0,1]})
    worker.client.Save({"File.Path":collision_path,"File.XYZUVW":True,"File.UVWProps":True})
    assert h.transfer_fbx(collision_path,single)
    c.undo()
    print("SINGLE MESH ROUND TRIP PASSED", flush=True)
    for run in range(2):
        gen=root/"sessions"/("qa-"+str(run))
        gen.mkdir(parents=True,exist_ok=True)
        fbx=(gen/"qa.fbx").as_posix()
        c.select(group)
        index=h.build_export_index()
        if run:
            for node, _, _ in index.values():
                c.polyEditUV(node+".map[*]", uValue=0.25, vValue=0.125)
        initial=snapshot()
        h.export_staged_meshes(fbx,index)
        assert snapshot()==initial
        print("READBACK",worker.load(fbx, sorted(size for _,_,mesh in index.values() for size in mesh[0])), flush=True)
        h.commit_exchange(fbx,h.exchange_digest(fbx),index)
        recovered=Harness()
        recovered.restore_exchange()
        assert recovered.export_index==index
        assert not W.riz_import(recovered)
        worker.client.Unfold({})
        worker.client.Pack({"Translate":True})
        if run:
            print("DEFORM", worker.client.Deform({"WorkingSet":"Visible","PrimType":"Island","Transform":[1,0,0.37,0,1,0.21,0,0,1]}), flush=True)
        worker.client.Save({"File.Path":fbx,"File.XYZUVW":True,"File.UVWProps":True})
        assert h.exchange_digest(fbx)!=h.export_digest
        assert W.riz_import(recovered)
        after=snapshot()
        print("UV CHANGED", [after[k][1] != initial[k][1] for k in after], flush=True)
        assert all(after[k][1] != initial[k][1] for k in after)
        assert properties(after)==properties(initial)
        c.undo()
        assert snapshot()==initial
        c.redo()
        assert snapshot()==after
        c.undo()
        with h.stage_fbx(fbx, inspect_only=True) as (meshes, _, __):
            explicit={source:index[source.rsplit("|",1)[-1]] for source in meshes}
        assert h.transfer_fbx(fbx,explicit,explicit=True,confirm=lambda:True)
        assert snapshot()==after
        print("ROUND TRIP, RECOVERY, UV-ONLY, UNDO/REDO, EXPLICIT FBX PASSED", run+1, flush=True)

    identity=index["RIZ_000001"][1]
    node=h.resolve_target(identity, identity)
    c.rename(node, ":renamedAfterExport")
    h.restore_exchange()
    assert h.export_index["RIZ_000001"][0].endswith("|renamedAfterExport")
    print("UUID recovery after rename passed", flush=True)
finally:
    if worker.process is not None and worker.process.poll() is None:
        worker.process.terminate()
maya.standalone.uninitialize()
artifacts.cleanup()
