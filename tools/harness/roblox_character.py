"""Read-only geometry preflight for a disposable Maya character scene. Run with mayapy."""
import argparse
from collections import Counter
from html import escape
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile


BODY_GROUPS = {
    "Head": (4000, ("Head",)),
    "Torso": (1750, ("UpperTorso", "LowerTorso")),
}
for side in ("Left", "Right"):
    BODY_GROUPS[side + "Arm"] = (1248, tuple(side + part for part in ("UpperArm", "LowerArm", "Hand")))
    BODY_GROUPS[side + "Leg"] = (1248, tuple(side + part for part in ("UpperLeg", "LowerLeg", "Foot")))
BODY_NAMES = {n + "_Geo" for _, names in BODY_GROUPS.values() for n in names}


def mesh_report(path, om):
    mesh = om.MFnMesh(path)
    issues = []

    def flag(severity, code, count, advice):
        if count:
            issues.append(dict(severity=severity, code=code, count=count, advice=advice))

    uv_sets = list(mesh.getUVSetNames())
    primary_uv = mesh.currentUVSetName() if uv_sets else None
    sizes = Counter()
    degenerate = 0
    polygons = om.MItMeshPolygon(path)
    while not polygons.isDone():
        sizes[polygons.polygonVertexCount()] += 1
        if polygons.zeroArea() or not polygons.hasValidTriangulation():
            degenerate += 1
        polygons.next()

    edges = om.MItMeshEdge(path)
    nonmanifold = 0
    border_edges = 0
    while not edges.isDone():
        connected = edges.numConnectedFaces()
        nonmanifold += connected > 2
        border_edges += connected == 1
        edges.next()

    face_sizes = mesh.getVertices()[0]
    uv_info = {}
    for uv in uv_sets:
        assigned = mesh.getAssignedUVs(uv)[0]
        missing = sum(i >= len(assigned) or assigned[i] != corners for i, corners in enumerate(face_sizes))
        coords = mesh.getUVs(uv)
        invalid = sum(not math.isfinite(u) or not math.isfinite(v) for u, v in zip(*coords))
        uv_info[uv] = dict(coordinates=mesh.numUVs(uv), unmapped_faces=missing, nonfinite=invalid)
    groups, assignment = mesh.getConnectedShaders(path.instanceNumber())
    usage = Counter(assignment)
    materials = []
    unshaded = mesh.numPolygons - len(assignment) + sum(n for idx, n in usage.items() if not 0 <= idx < len(groups))
    for index, obj in enumerate(groups):
        group = om.MFnDependencyNode(obj)
        inputs = group.findPlug("surfaceShader", False).connectedTo(True, False)
        names = sorted(om.MFnDependencyNode(p.node()).name() for p in inputs)
        if not names:
            unshaded += usage[index]
        if usage[index]:
            materials.append(dict(group=group.name(), shaders=names, faces=usage[index]))

    matrix = path.inclusiveMatrix()
    # Linear basis vectors include inherited scale, shear and reflection.
    axes = [axis * matrix for axis in (om.MVector.kXaxisVector, om.MVector.kYaxisVector, om.MVector.kZaxisVector)]
    lengths = [a.length() for a in axes]
    determinant = matrix.det3x3()
    flag("error", "NO_FACES", int(not mesh.numPolygons), "Добавьте полигональную геометрию или исключите пустой меш.")
    flag("error", "INVALID_FACE", degenerate, "Проверьте площадь и триангуляцию граней.")
    flag("error", "NONMANIFOLD_EDGE", nonmanifold, "Найдите рёбра, общие для трёх и более граней.")
    flag("error", "MISSING_UV", uv_info[primary_uv]["unmapped_faces"] if primary_uv else mesh.numPolygons,
         "Разверните грани в активном UV-наборе.")
    flag("error", "INVALID_UV", uv_info[primary_uv]["nonfinite"] if primary_uv else 0, "Проверьте координаты активной UV-развёртки.")
    flag("error", "MISSING_MATERIAL", unshaded, "Назначьте граням материал с подключённым surface shader.")
    flag("error", "SINGULAR_TRANSFORM", int(abs(determinant) < 1e-12), "Проверьте нулевой масштаб в иерархии.")
    flag("warning", "NGON", sum(n for size, n in sizes.items() if size > 4), "Проверьте триангуляцию перед экспортом.")
    flag("warning", "MIRRORED_TRANSFORM", int(determinant < -1e-12), "Проверьте ориентацию при экспорте.")
    flag("warning", "NONUNIFORM_SCALE", int(not math.isclose(max(lengths), min(lengths), rel_tol=1e-5, abs_tol=1e-8)),
         "Проверьте масштаб объекта и его родителей.")
    triangles = sum(mesh.getTriangles()[0])
    part = om.MDagPath(path)
    part.pop()
    return dict(path=path.fullPathName(), part=part.fullPathName(), vertices=mesh.numVertices, faces=mesh.numPolygons,
                triangles=triangles, face_sizes=dict(sorted(sizes.items())), active_uv=primary_uv,
                uv_sets=uv_info, border_edges=border_edges, local_matrix=list(om.MFnTransform(part).transformation().asMatrix()),
                materials=sorted(materials, key=lambda m: m["group"]), world_axis_lengths=lengths,
                world_determinant=determinant, issues=issues)


def check_body(meshes, issues):
    groups = {}
    for group, (limit, names) in BODY_GROUPS.items():
        triangles = 0
        for name in names:
            obj = name + "_Geo"
            matches = [m for m in meshes if m["part"].rsplit("|", 1)[-1] == obj]
            if len(matches) != 1:
                issues.append(dict(severity="error", code="BODY_PART_COUNT", part=obj, actual=len(matches),
                                   advice="Нужен один полигональный меш с этим именем трансформации."))
            for mesh in matches:
                triangles += mesh["triangles"]
                if mesh["border_edges"]:
                    mesh["issues"].append(dict(severity="error", code="OPEN_BODY", count=mesh["border_edges"], advice="Закройте открытые края части тела."))
                for finding in mesh["issues"]:
                    if finding["code"] == "NGON":
                        finding["severity"] = "error"
        groups[group] = dict(triangles=triangles, limit=limit)
        if triangles > limit:
            issues.append(dict(severity="error", code="BODY_TRIANGLE_BUDGET", group=group, actual=triangles,
                               limit=limit, advice="Уменьшите суммарное число треугольников в этой группе."))
    return groups


def inspect_scene(profile):
    import maya.cmds as cmds
    from maya.api import OpenMaya as om

    if not cmds.about(batch=True):
        raise RuntimeError("Запускайте валидатор в отдельном mayapy.")
    scripts = Path(__file__).resolve().parents[2] / "scripts"
    sys.path.insert(0, str(scripts))
    try:
        from VIIDPainter.maya_scene import dag_path
    finally:
        sys.path.remove(str(scripts))
    meshes = []
    skipped = []
    for name in sorted(cmds.ls(dag=True, allPaths=True, long=True, type="mesh", noIntermediate=True) or []):
        if profile == "r15-body" and name.rsplit("|", 2)[-2] not in BODY_NAMES:
            skipped.append(name)
        else:
            meshes.append(mesh_report(dag_path(name), om))
    issues = []
    if not meshes:
        issues.append(dict(severity="error", code="NO_MESHES", advice="Проверьте, что копия сцены содержит меши."))
    references = cmds.file(query=True, reference=True) or []
    if references:
        issues.append(dict(severity="warning", code="REFERENCES_SKIPPED", count=len(references),
                           advice="Вложенные сцены пропущены. Для полной проверки подготовьте самодостаточную копию."))
    budgets = check_body(meshes, issues) if profile == "r15-body" else {}
    totals = Counter(i["severity"] for i in issues)
    for mesh in meshes:
        totals.update(i["severity"] for i in mesh["issues"])
    return dict(schema="forge.roblox-character-preflight/1", profile=profile, scene=Path(cmds.file(q=True, sceneName=True)).name,
                maya_api=cmds.about(apiVersion=True), status="FAIL" if totals["error"] else "WARN" if totals["warning"] else "PASS",
                mesh_instances=len(meshes), parts=len({m["part"] for m in meshes}), triangles=sum(m["triangles"] for m in meshes),
                body_budgets=budgets, skipped_meshes=skipped, issues=issues, meshes=meshes)


def inspect_copy(scene, profile, rules):
    import maya.standalone
    maya.standalone.initialize(name="python")
    try:
        import maya.cmds as cmds
        if Path(cmds.internalVar(userAppDir=True)).resolve() != profile:
            raise RuntimeError("Private profile required.")
        cmds.file(str(scene), open=True, prompt=False, executeScriptNodes=False, loadReferenceDepth="none")
        return inspect_scene(rules)
    finally:
        maya.standalone.uninitialize()


def html_report(data):
    def findings(issues):
        items = []
        for item in issues:
            where = item.get("part") or item.get("group") or ""
            detail = str(item["count"]) if "count" in item else ""
            if "actual" in item:
                detail = str(item["actual"])
            if "limit" in item:
                detail += " / " + str(item["limit"])
            title = " · ".join(filter(None, (where, item["code"], detail)))
            level = "Ошибка" if item["severity"] == "error" else "Проверить"
            items.append(f"<li><b>{level}</b> · {escape(title)}<br>{escape(item['advice'])}</li>")
        return "<ul>" + "".join(items) + "</ul>" if items else ""

    body = ["<!doctype html><html lang='ru'><meta charset='utf-8'><title>FORGE · Roblox Character Validator</title>",
            "<meta name='viewport' content='width=device-width,initial-scale=1'><style>body{font:16px/1.55 system-ui;background:#f7f8fa;color:#19232d;max-width:58rem;margin:3rem auto;padding:0 1.2rem}h1{line-height:1.2}details,section{background:white;padding:.8rem 1rem;border:1px solid #ccd4da;margin:.6rem 0;border-radius:6px}summary{cursor:pointer;overflow-wrap:anywhere}li{margin:.45rem 0}dt{font-weight:600}dd{margin:0 0 .6rem}</style>",
            f"<h1>{escape(data['scene'])}</h1><p>FORGE · Roblox Character Validator · {escape(data['profile'])}</p>",
            f"<section><strong>{escape(data['status'])}</strong> · Частей {data['parts']} · Мешей {data['mesh_instances']} · Треугольников {data['triangles']}",
            findings(data["issues"]), "</section>"]
    if data["body_budgets"]:
        body.append("<h2>Треугольники по группам</h2><ul>")
        for group, values in data["body_budgets"].items():
            body.append(f"<li>{escape(group)} · {values['triangles']} из {values['limit']}</li>")
        body.append("</ul>")
    body.append("<h2>Меши</h2>")
    for mesh in data["meshes"]:
        mats = ", ".join(f"{', '.join(m['shaders'])} ({m['faces']})" for m in mesh["materials"])
        uvs = ", ".join(f"{name} ({v['coordinates']} UV)" for name, v in mesh["uv_sets"].items())
        body.append("<details" + (" open" if mesh["issues"] else "") + f"><summary>{escape(mesh['path'])}</summary>" +
                    f"<p>Граней {mesh['faces']} · Треугольников {mesh['triangles']} · Открытых рёбер {mesh['border_edges']}</p>" +
                    f"<dl><dt>UV</dt><dd>{escape(uvs) or '—'}</dd><dt>Материалы и число граней</dt><dd>{escape(mats) or '—'}</dd></dl>" +
                    findings(mesh["issues"]) + "</details>")
    if data["skipped_meshes"]:
        body.append("<h2>Вне проверки тела</h2><ul>" + "".join(f"<li>{escape(n)}</li>" for n in data["skipped_meshes"]) + "</ul>")
    body.append("<p>Область проверки — геометрия, UV, назначения материалов и трансформации. Риг, skin weights, клетки и импорт в Studio требуют отдельных проверок.</p></html>")
    return "\n".join(body)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", type=Path, help="Trusted disposable .ma/.mb copy")
    parser.add_argument("--report", type=Path, required=True, help="New HTML or JSON file")
    parser.add_argument("--profile", choices=("r15-body", "geometry"), default="r15-body")
    parser.add_argument("--private-worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    scene = args.scene.resolve(strict=True)
    report = args.report.resolve()
    if scene.suffix.lower() not in (".ma", ".mb") or report.suffix.lower() not in (".json", ".html") or report.exists():
        parser.error("Use a Maya scene and a new .html or .json output path.")
    if Path(sys.executable).stem.lower() != "mayapy" or "maya.cmds" in sys.modules:
        parser.error("Start a fresh mayapy interpreter.")
    if not args.private_worker:
        # Windows Maya keeps mayaLog open until the worker process exits.
        with tempfile.TemporaryDirectory(prefix="FORGE-character-") as temp:
            profile = Path(temp) / "profile"
            profile.mkdir()
            env = {k:v for k,v in os.environ.items() if not k.upper().startswith(("MAYA", "PYTHON", "MTOA", "ARNOLD", "OCIO", "QT_"))}
            env.update(MAYA_APP_DIR=str(profile), MAYA_SKIP_USERSETUP_PY="1", MAYA_DISABLE_CIP="1", MAYA_DISABLE_CER="1",
                       PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1")
            return subprocess.run([sys.executable, "-I", "-B", __file__, str(scene), "--report", str(report),
                                   "--profile", args.profile, "--private-worker"], cwd=temp, env=env).returncode
    profile = Path(os.environ["MAYA_APP_DIR"]).resolve(strict=True)
    if profile.name != "profile" or not profile.parent.name.startswith("FORGE-character-") or profile.parent.parent != Path(tempfile.gettempdir()).resolve():
        raise RuntimeError("Private profile required.")
    result = inspect_copy(scene, profile, args.profile)
    with report.open("x", encoding="utf-8") as out:
        if report.suffix.lower() == ".html":
            out.write(html_report(result))
        else:
            json.dump(result, out, indent=2, ensure_ascii=False, allow_nan=False)
        out.write("\n")
    print(f"{result['status']} | {result['mesh_instances']} meshes | {result['triangles']} triangles | {report}")
    return 1 if result["status"] == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
