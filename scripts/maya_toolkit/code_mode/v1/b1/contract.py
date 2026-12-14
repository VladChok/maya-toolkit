"""Closed B1 schema: every B0 argument rule, plus one bounded assembly kind."""
from ...p031.reconciliation import digest
from .. import contract as b0
from ..contract import API, NAME, OPERATIONS, fields, require, vector
from . import EDITION

ASSEMBLY = 'assembly.create'
MAX_ITEMS = 4
# A capability, not an operation. It names both the kind and the admitted size.
ASSEMBLY_GRANT = ASSEMBLY+'/'+str(MAX_ITEMS)
CAPABILITIES = (*OPERATIONS, ASSEMBLY_GRANT)


def reserved_names(name):
    """The transform and both spellings Maya can give its automatic Shape (Box1 -> Box1Shape or BoxShape1)."""
    stem = name.rstrip('0123456789')
    return {name, name+'Shape', stem+'Shape'+name[len(stem):]}


def assembly(value):
    fields(value, ('kind','items'))
    require(type(value['items']) is list and 1 <= len(value['items']) <= MAX_ITEMS, 'ASSEMBLY_SIZE')
    taken = set()
    for item in value['items']:
        fields(item, ('shape','name','xyz'))
        require(type(item['shape']) is str and item['shape'] in ('cube','plane'), 'PRIMITIVE')
        require(type(item['name']) is str and NAME.fullmatch(item['name']), 'FIXTURE_NAME')
        vector(item['xyz'], 3, -1000, 1000)
        names = reserved_names(item['name'])
        require(not names & taken, 'ASSEMBLY_NAME_COLLISION')
        taken |= names


def normalized(value):
    """One spelling for equal plans: 2 and 2.0 match, and negative zero disappears."""
    return dict(kind=ASSEMBLY, items=[dict(shape=i['shape'], name=i['name'], xyz=[float(n)+0.0 for n in i['xyz']])
                                      for i in value['items']])


def plan_digest(value):
    return digest(dict(edition=EDITION, plan=normalized(value)))


def is_assembly(value):
    return type(value) is dict and value.get('kind') == ASSEMBLY


class Registry(b0.Registry):
    def validate(self, operation, arguments, version):
        require(version == EDITION, 'UNSUPPORTED_CAPABILITY_OR_SCHEMA')
        if operation == 'model.preview' and is_assembly(arguments):
            return assembly(arguments)
        return super().validate(operation, arguments, API)
