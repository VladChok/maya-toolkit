from ..p033.ui import schedule
from ..p036.ui import RegisteredHost


class ComplexHost(RegisteredHost):
    def setup_plugin(self, cmds):
        super().setup_plugin(cmds)
        shape = cmds.listRelatives('P032_cube', shapes=True, fullPath=True)[0]
        # Split the material assignment on the original instance, then create
        # another transform referencing that same shape at a different position.
        cmds.sets(shape+'.f[0:1]', edit=True, forceElement='initialShadingGroup')
        copy = cmds.instance('P032_cube', name='P038_instance')[0]
        cmds.setAttr(copy+'.translateZ', 8)
        driver = cmds.createNode('multiplyDivide',name='P038_evaluation')
        cmds.connectAttr('P032_cube.translateX', driver+'.input1X')
        cmds.setAttr(driver+'.input2X', 3)
        cmds.connectAttr(driver+'.outputX', copy+'.translateY')
        self.driver = driver

    def oracle(self):
        import maya.cmds as cmds
        import maya.api.OpenMaya as om
        snapshot = super().oracle()
        instances = {}
        # ls(type=mesh) reports one representative for an instanced shape.
        for path in snapshot['meshes']:
            selected = om.MSelectionList()
            selected.add(path)
            node = selected.getDependNode(0)
            for dag in om.MDagPath.getAllPathsTo(node):
                fn = om.MFnMesh(dag)
                groups, indices = fn.getConnectedShaders(dag.instanceNumber())
                instances[dag.fullPathName()] = dict(shape=om.MFnDependencyNode(node).uuid().asString(),
                    source_path=path, instance=dag.instanceNumber(), matrix=list(dag.inclusiveMatrix()),
                    groups=[om.MFnDependencyNode(g).name() for g in groups], faces=list(indices))
        driver = self.driver
        snapshot['instances'] = instances
        snapshot['evaluation'] = dict(mode=cmds.evaluationManager(query=True, mode=True),
            time=cmds.currentTime(query=True), source=cmds.getAttr('P032_cube.translateX'),
            factor=cmds.getAttr(driver+'.input2X'), product=cmds.getAttr(driver+'.outputX'),
            target=cmds.getAttr('P038_instance.translateY'),
            input_edge=cmds.connectionInfo(driver+'.input1X', sourceFromDestination=True),
            output_edge=cmds.connectionInfo('P038_instance.translateY', sourceFromDestination=True))
        return snapshot

    def client_work(self):
        client = self.clients[0]
        self.checks = {cap:client.read(cap) for cap in
                       ('geometry.inspect','uv.inspect','material.inspect','scene.inspect','diagnostics.snapshot')}

    def verify_work(self):
        from .verify import verify_fixture
        self.result['fixture_counts'] = verify_fixture(self.initial,self.checks)
        if len(self.native_calls) != 5:
            raise RuntimeError('NATIVE_COUNT')


def start(request):
    schedule(request, ComplexHost)
