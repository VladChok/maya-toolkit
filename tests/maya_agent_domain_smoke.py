"""Run with mayapy in an isolated profile. Synthetic defects exercise Maya reads."""
from pathlib import Path
import sys
import json
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from maya_toolkit.agent_inspector.inspection import scan_scene


def main():
    import maya.standalone
    maya.standalone.initialize(name="python")
    try:
        import maya.cmds as cmds
        import maya.api.OpenMaya as om
        from maya_toolkit.mirror_texture_transfer import maya as host
        cube = cmds.polyCube(name="pCube100", constructionHistory=False)[0]
        cmds.xform(cube,ws=True,pivots=(17,3,2))
        other = cmds.polyCube(name="missingSurface", constructionHistory=False)[0]
        cmds.sets(other, edit=True, remove="initialShadingGroup")
        flat = cmds.polyCube(name="collapsed", constructionHistory=False)[0]
        # Maya can clamp a literal zero scale. An ill-conditioned matrix and
        # collapsed triangle in local space independently exercise both checks.
        cmds.setAttr(flat+".scale", 1e-7, 1e-7, 1.0, type="double3")
        cmds.polyTriangulate(flat, constructionHistory=False)
        fn = om.MFnMesh(host._shape(flat))
        positions = fn.getPoints()
        for i in range(len(positions)):
            point = positions[i]
            point.x = 0
            positions[i] = point
        fn.setPoints(positions)
        fn.updateSurface()
        bad_uv = cmds.polyCube(name="badUV", constructionHistory=False)[0]
        fn = om.MFnMesh(host._shape(bad_uv))
        u,v=fn.getUVs()
        fn.setUVs([0.]*len(u), [0.]*len(v))
        fn.updateSurface()
        tex = cmds.shadingNode("file",asTexture=True)
        cmds.setAttr(tex+".fileTextureName","agent_fixture_missing_001.png",type="string")
        with tempfile.TemporaryDirectory() as tmp:
            scan = scan_scene(Path(tmp))
        codes = {i["code"] for i in scan["issues"]}
        expected = {"DEGENERATE_GEOMETRY","DEGENERATE_UV","MISSING_MATERIAL","MISSING_TEXTURE_FILE",
                    "DEFAULT_OBJECT_NAME","EXTERNAL_PIVOT","SINGULAR_TRANSFORM"}
        if not expected.issubset(codes):
            raise AssertionError(str((expected-codes, codes)))
        print(json.dumps(dict(maya_api=cmds.about(apiVersion=True),detected=sorted(codes),
                              domains=scan["domains"],meshes=scan["meshes"],status="VERIFIED_THIS_RUN")))
    finally:
        maya.standalone.uninitialize()


if __name__ == "__main__":
    main()
