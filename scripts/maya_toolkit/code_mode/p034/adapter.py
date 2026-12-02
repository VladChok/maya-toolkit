from ..core import Fault
from ..p02.engine import Engine
from ..p02.gateway import Gateway
from ..p031.reconciliation import digest

OPERATIONS = {"scene.nodes": "scene.inspect", "scene.topology": "geometry.inspect",
              "uv.sets": "uv.inspect", "uv.metrics": "uv.inspect",
              "material.assignments": "material.inspect", "texture.status": "material.inspect"}


class CodeSession:
    """Pin every source read and every detail lookup to the same host baseline."""
    def __init__(self, client, audit):
        baseline = client.context()
        binding = (client.principal.client_id, digest(baseline.wire()))

        def identity():
            current = client.context()
            return client.principal.client_id, digest(current.wire())

        def read(tool, arguments):
            if arguments or tool not in OPERATIONS:
                raise Fault("CAPABILITY_DENIED")
            result = client.read(OPERATIONS[tool], baseline)
            if type(result) is not dict or type(result.get(tool)) is not list:
                raise Fault("NATIVE_RESULT_SCHEMA")
            return result[tool]

        self.engine = Engine(read, audit, identity=identity, allowed=tuple(OPERATIONS), timeout=30)
        if self.engine.binding != binding:
            self.engine.close()
            raise Fault("STALE_NATIVE_CONTEXT")
        self.gateway = Gateway(self.engine, source="OWNED_MAYA_P04_RPC")

    def close(self):
        self.engine.close()
