"""FORGE Modeler Lab: transactional creation of one arbitrary polygon mesh, Forge_FlameCrest, with UVs and normals.

    from modeler_mesh import validate, create, verify

`validate` needs no Maya. `create` and `verify` run on Maya's main thread in an admitted disposable host where
`modeler_mesh_plugin.py` was loaded by hand. See README.md.
"""
from .geometry import MeshError, validate
from .host import create, hold, verify

EDITION = 'forge-modeler-mesh/1'
__all__ = ['EDITION', 'MeshError', 'create', 'hold', 'validate', 'verify']
