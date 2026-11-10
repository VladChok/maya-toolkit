"""Disposable QA process only. This module NEVER attaches to an existing Maya."""
import sys


def main():
    # Parent must establish a Windows Job Object before Maya initialization.
    if sys.stdin.buffer.readline(32) != b'P01_GO\n':
        raise RuntimeError('CONTAINMENT_HANDSHAKE_REQUIRED')
    import hashlib
    import json
    import os
    from pathlib import Path
    request = json.loads(Path(sys.argv[1]).read_text(encoding='utf8'))
    scene, out = Path(request['scene']), Path(request['out'])
    wire_output = None
    if request.get('wire_benchmark'):
        wire_output = os.fdopen(os.dup(1), 'wb', buffering=0)
        # Native Maya stdout becomes technical log; reserved duplicate carries MCP only.
        native_log = (out/'native-process.log').open('xb')
        os.dup2(native_log.fileno(), 1)
    import maya.standalone
    maya.standalone.initialize(name='python')
    import maya.cmds as cmds
    import maya.api.OpenMaya as om
    from .benchmark import run
    from .core import OPS, encoded
    from .maya_adapter import MayaBridge
    from .mcp_server import Audit

    if request.get('fixture_tests'):
        from .fixture_qa import run as fixture_qa
        fixture_report = fixture_qa(cmds, Path(request['asset_root']))
        (out/'fixture-receipt.json').write_bytes(encoded(fixture_report))
    before_file = hashlib.sha256(scene.read_bytes()).hexdigest()
    cmds.file(str(scene), open=True, force=True, executeScriptNodes=False,
              loadReferenceDepth='none', ignoreVersion=False, prompt=False)
    bridge = MayaBridge(request['asset_root'])

    def proof():
        state = dict(nodes=sorted(cmds.ls(long=True) or []),
                     selection=cmds.ls(selection=True, long=True) or [],
                     modified=cmds.file(query=True, modified=True), time=cmds.currentTime(query=True), meshes=[])
        for shape in sorted(cmds.ls(type='mesh', long=True, noIntermediate=True, allPaths=True) or []):
            select = om.MSelectionList(); select.add(shape)
            dag = select.getDagPath(0); fn = om.MFnMesh(dag)
            state['meshes'].append(dict(path=shape,
                points=[list(p) for p in fn.getPoints()],
                vertices=[list(v) for v in fn.getVertices()],
                uv={name: [list(x) for x in fn.getUVs(name)] +
                    [list(x) for x in fn.getAssignedUVs(name)] for name in fn.getUVSetNames()},
                matrix=list(dag.inclusiveMatrix()),
                groups=list(fn.getConnectedShaders(dag.instanceNumber())[1])))
        state['p01'] = {op: bridge(op, {}) for op in OPS}
        return hashlib.sha256(encoded(state)).hexdigest()

    audit = Audit(out/'audit.jsonl')
    try:
        baseline = proof()
        report = run(bridge, audit, repeats=request['repeats'], label='REAL_SCENE_COPY')
        operations = {op: bridge(op, {}) for op in OPS}
        final = proof()
        report['read_only_proof'] = dict(before=baseline, after=final, same=baseline == final,
            scene_file_sha256_before=before_file,
            scene_file_sha256_after=hashlib.sha256(scene.read_bytes()).hexdigest(),
            references='NOT_LOADED', script_nodes='DISABLED', runtime=cmds.about(version=True),
            scope='nodes, evaluated mesh points/topology/UV/assignments/matrix, P01 results, time, selection, modified')
        if baseline != final:
            raise RuntimeError('SCENE_CHANGED')
        (out/'operations.json').write_bytes(encoded(operations))
        (out/'benchmark.json').write_bytes(encoded(report))
        if wire_output is not None:
            from .core import Executor
            from .mcp_server import Gateway
            gateway = Gateway(Executor(bridge, audit), source='DISPOSABLE_MAYA_COPY_QA')
            while True:
                line = sys.stdin.buffer.readline(16386)
                if not line:
                    break
                if len(line) > 16384:
                    raise RuntimeError('REQUEST_LIMIT')
                reply = gateway.handle(json.loads(line))
                if reply is not None:
                    wire_output.write(encoded(reply)+b'\n')
            after_wire = proof()
            (out/'wire-scene-proof.json').write_bytes(encoded(dict(before=baseline, after=after_wire,
                                                                  same=baseline == after_wire)))
            if after_wire != baseline:
                raise RuntimeError('WIRE_SCENE_CHANGED')
    finally:
        audit.close()
        maya.standalone.uninitialize()


if __name__ == '__main__':
    main()
