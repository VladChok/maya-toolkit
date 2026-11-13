"""Closed versioned capabilities; source confirmation never grants live admission."""
import copy

VERSION = 'forge-native-capabilities/0.1'
OPERATIONS = {
    'scene.inspect': 'Scene inspection',
    'geometry.inspect': 'Geometry inspection',
    'uv.inspect': 'UV inspection',
    'material.inspect': 'Material inspection',
    'diagnostics.snapshot': 'Diagnostics',
}


def describe():
    return {'schema': VERSION, 'production': 'HOLD', 'default': 'DENY',
            'operations': [dict(id=k, category=v, version=1, read_only=True,
                                installed_rpc='UNAVAILABLE', production_admitted=False,
                                isolated_fixture_only=True, arguments={}, max_result_bytes=131072)
                           for k, v in OPERATIONS.items()]}


class Denied(ValueError):
    pass


class Registry:
    def __init__(self, *, isolated=False):
        self.isolated = isolated

    def validate(self, operation, arguments, version):
        if (type(operation) is not str or type(version) is not str or version != VERSION
                or operation not in OPERATIONS or type(arguments) is not dict
                or arguments != {}):
            raise Denied('UNSUPPORTED_CAPABILITY_OR_SCHEMA')
        if not self.isolated:
            raise Denied('PRODUCTION_CAPABILITY_DENIED')
        return copy.deepcopy(arguments)
