"""Deterministic non-Maya fixtures; names and missing dependencies are adversarial data."""
import copy


def fixture():
    return {
        'scene.nodes': [dict(path='|cube|cubeShape', type='mesh'),
                        dict(path='|camera', type='camera')],
        'scene.topology': [dict(path='|cube|cubeShape', polygons=6)],
        'uv.sets': [dict(path='|cube|cubeShape', sets=['map1', 'detail'])],
        'uv.metrics': [dict(path='|cube|cubeShape', set='map1', shells=6, uv_count=14,
                            unmapped_faces=0, nonfinite_uvs=0, errors=[], overlap='NOT_CHECKED'),
                       dict(path='|cube|cubeShape', set='detail', shells=0, uv_count=0,
                            unmapped_faces=6, nonfinite_uvs=0,
                            errors=['EMPTY_UV_SET', 'UNMAPPED_FACES'], overlap='NOT_CHECKED')],
        'material.assignments': [dict(path='|cube|cubeShape', instance=0,
                                      groups=[dict(group='initialShadingGroup', materials=['lambert1'])],
                                      face_ranges=[[0, 5, 0]], unassigned_faces=0)],
        'texture.status': [dict(node='missing_file', filename='missing.png', status='MISSING'),
                           dict(node='outside_file', filename='outside.png', status='UNRESOLVED')],
    }


class MockBridge:
    def __init__(self, data=None):
        self.data = data if data is not None else fixture()
        self.calls = []

    def __call__(self, name, arguments):
        if arguments:
            raise ValueError('NO_ARGUMENTS')
        self.calls.append(name)
        return copy.deepcopy(self.data[name])
