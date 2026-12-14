"""QA hook for the owned V1 Maya fixture. Only the A lane calls native batch tools."""
import json
from pathlib import Path
import re
import time
from uuid import UUID

import maya.cmds as cmds
from maya.api import OpenMaya as om
from maya_toolkit.code_mode.v1.ui import FixtureHost

NAME = re.compile(r"Forge_[A-Za-z][A-Za-z0-9_]{0,39}")


def write(path, value):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, sort_keys=True), encoding="utf8")
    temporary.replace(path)


def inspect():
    rows = []
    for path in sorted(cmds.ls(type="mesh", long=True, noIntermediate=True) or []):
        parents = cmds.listRelatives(path, parent=True, fullPath=True)
        if len(parents) != 1:
            raise RuntimeError("AMBIGUOUS_PARENT")
        parent = parents[0]
        sel = om.MSelectionList()
        sel.add(path)
        mesh = om.MFnMesh(sel.getDagPath(0))
        rows.append(dict(shape=path, transform=parent,
                         referenced=bool(cmds.referenceQuery(path, isNodeReferenced=True)),
                         name=parent.rsplit("|", 1)[-1],
                         xyz=list(cmds.xform(parent, q=True, worldSpace=True, translation=True)),
                         faces=mesh.numPolygons, vertices=mesh.numVertices))
    return rows


def observation(host):
    return dict(meshes=inspect(), full=host.oracle(),
                linear_unit=cmds.currentUnit(q=True, linear=True),
                undo_depth=cmds.undoInfo(q=True),
                undo_name=cmds.undoInfo(q=True, undoName=True),
                redo_empty=cmds.undoInfo(q=True, redoQueueEmpty=True))


def batch(host, operations, rid):
    if not isinstance(operations, list) or not 1 <= len(operations) <= 4:
        raise ValueError("BATCH_SIZE")
    names = set()
    for op in operations:
        if set(op) != {"shape", "name", "xyz"}:
            raise ValueError("FIELDS")
        xyz = op["xyz"]
        if (op["shape"] not in ("cube", "plane") or not NAME.fullmatch(op["name"])
                or not isinstance(xyz, list) or len(xyz) != 3
                or not all(type(x) in (float, int) and -1000 <= x <= 1000 for x in xyz)):
            raise ValueError("INVALID_PRIMITIVE")
        if cmds.objExists(op["name"]) or op["name"] in names:
            raise ValueError("NAME_ALREADY_PRESENT")
        names.add(op["name"])
    selected = cmds.ls(sl=True, long=True) or []
    dirty = cmds.file(q=True, modified=True)
    chunk = "ForgeBenchA_" + rid
    cmds.undoInfo(openChunk=True, chunkName=chunk)
    try:
        for op in operations:
            if op["shape"] == "cube":
                obj = cmds.polyCube(name=op["name"], subdivisionsX=1, subdivisionsY=1,
                                    subdivisionsZ=1, constructionHistory=False)[0]
            else:
                obj = cmds.polyPlane(name=op["name"], subdivisionsX=1, subdivisionsY=1,
                                     constructionHistory=False)[0]
            cmds.setAttr(obj + ".translate", *op["xyz"], type="double3")
        if selected:
            cmds.select(selected, replace=True)
        else:
            cmds.select(clear=True)
    finally:
        cmds.undoInfo(closeChunk=True)
        if cmds.undoInfo(q=True, undoName=True) == chunk:
            host.native_fixture.undo_names.append(chunk)
    return [row for row in inspect() if row["name"] in names]


def process(host, queue, request):
    rid = request["id"]
    if str(UUID(rid)) != rid:
        raise ValueError("REQUEST_ID")
    key = request["tool"]
    if key == "direct_inspect":
        return dict(state="COMPLETED", meshes=inspect())
    args = request["args"]
    if key == "direct_status":
        status_id = args["request_id"]
        if str(UUID(status_id)) != status_id:
            raise ValueError("STATUS_ID")
        receipt = queue / ("committed-" + status_id + ".json")
        return json.loads(receipt.read_bytes())["result"] if receipt.exists() else {"state": "UNKNOWN"}
    if key != "direct_batch":
        raise ValueError("TOOL_DENIED")
    receipt = queue / ("committed-" + rid + ".json")
    if receipt.exists():
        previous = json.loads(receipt.read_bytes())
        if previous["args"] != args:
            raise ValueError("REQUEST_ID_COLLISION")
        return previous["result"]
    objects = batch(host, args["operations"], rid)
    result = dict(state="COMPLETED", request_id=rid, objects=objects)
    write(receipt, dict(args=args, result=result))
    return result


def install(out, arm):
    original = FixtureHost.poll
    verify = FixtureHost.verify_work
    queue = Path(out) / "bench-control"
    queue.mkdir(exist_ok=False)

    def poll(self):
        if self.phase == "WIRE" and self.worker.is_alive():
            ready = queue / "ready.json"
            if not ready.exists():
                write(ready, observation(self))
            request_path = queue / "request.json"
            if arm == "A" and request_path.exists():
                req = json.loads(request_path.read_bytes())
                request_path.unlink()
                started = time.perf_counter_ns()
                try:
                    result = process(self, queue, req)
                except Exception as exc:
                    result = dict(state="REJECTED", reason=str(exc)[:300])
                write(queue / ("reply-" + req["exchange"] + ".json"),
                      dict(value=result, native_ms=(time.perf_counter_ns()-started)/1e6))
        return original(self)

    def verify_work(self):
        write(queue / "final.json", observation(self))
        verify(self)
        write(queue / "after-undo.json", observation(self))

    FixtureHost.poll = poll
    FixtureHost.verify_work = verify_work
