"""B1 admission under a separate registry version, so B1 and B1.1 clients can never be mixed."""
from maya_toolkit.code_mode.v1.b1 import EDITION as B1
from maya_toolkit.code_mode.v1.b1.contract import Registry
from maya_toolkit.code_mode.v1.b1.host import ControlB1, ExecutorB1
from maya_toolkit.code_mode.v1.contract import require
from . import EDITION


class RegistryB11(Registry):
    def validate(self, operation, arguments, version):
        require(version == EDITION, 'UNSUPPORTED_CAPABILITY_OR_SCHEMA')
        return super().validate(operation, arguments, B1)


class ExecutorB11(ExecutorB1):
    def __init__(self, journal, baseline, native):
        super().__init__(journal, baseline, native)
        self.registry = RegistryB11()


class ControlB11(ControlB1):
    def handle(self, name, envelope):
        reply = super().handle(name, envelope)
        if name == 'context':
            reply['registry_version'] = EDITION
        return reply
