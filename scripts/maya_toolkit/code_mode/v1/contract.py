"""Closed schema consumed by admission, preview, commit and MCP discovery."""
import math
import re

from ..p031.reconciliation import identifier
from ..p031.registry import Denied

API = 'forge-control/1'
OPERATIONS = ('scene.inspect', 'object.validate', 'model.preview', 'model.apply')
SECTIONS = ('hierarchy', 'geometry', 'topology', 'uv', 'materials', 'textures',
            'transforms', 'selection', 'diagnostics')
KINDS = ('primitive.create', 'transform.set', 'object.rename', 'material.assign',
         'uv.translate', 'repair.material')
GROUPS = ('default', 'fixture')
NAME = re.compile(r'Forge_[A-Za-z][A-Za-z0-9_]{0,39}\Z')


def require(test, reason):
    if not test:
        raise Denied(reason)


def fields(value, keys):
    require(type(value) is dict and set(value) == set(keys), 'ARGUMENT_FIELDS')


def vector(value, length, lo, hi):
    require(type(value) is list and len(value) == length and all(
        type(n) in (int, float) and lo <= n <= hi and math.isfinite(n) for n in value), 'VECTOR_BOUNDS')


def edit(value):
    require(type(value) is dict and type(value.get('kind')) is str and value['kind'] in KINDS, 'MODEL_KIND')
    kind = value['kind']
    keys = {'primitive.create': ('name','shape'), 'transform.set': ('object','xyz'), 'object.rename': ('object','name'),
            'material.assign': ('object','group'), 'uv.translate': ('object','duv'), 'repair.material': ('object',)}
    fields(value, ('kind', *keys[kind]))
    if 'object' in value:
        identifier(value['object'])
    if 'name' in value:
        require(type(value['name']) is str and NAME.fullmatch(value['name']), 'FIXTURE_NAME')
    if kind == 'primitive.create':
        require(value['shape'] in ('cube','plane'), 'PRIMITIVE')
    elif kind == 'transform.set':
        vector(value['xyz'], 3, -1000, 1000)
    elif kind == 'material.assign':
        require(value['group'] in GROUPS, 'MATERIAL_ENUM')
    elif kind == 'uv.translate':
        vector(value['duv'], 2, -1, 1)


class Registry:
    def validate(self, operation, arguments, version):
        require(version == API and operation in OPERATIONS, 'UNSUPPORTED_CAPABILITY_OR_SCHEMA')
        if operation == 'scene.inspect':
            fields(arguments, ('section','offset','limit'))
            require(arguments['section'] in (*SECTIONS, 'summary')
                    and type(arguments['offset']) is int and 0 <= arguments['offset'] <= 4096
                    and type(arguments['limit']) is int and 1 <= arguments['limit'] <= 16, 'PAGE_BOUNDS')
            require(arguments['section'] != 'summary' or arguments['offset'] == 0, 'SUMMARY_OFFSET')
        elif operation == 'object.validate':
            fields(arguments, ('object',))
            identifier(arguments['object'])
        elif operation == 'model.preview':
            edit(arguments)
        else:
            fields(arguments, ('preview',))
            identifier(arguments['preview'])
