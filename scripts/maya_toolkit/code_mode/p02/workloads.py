"""Reproducible 20/50-step chains: no padding/no-op pseudo-reads."""


def program(count, tool='mesh.geometry'):
    if count not in (20, 50): raise ValueError('CASE_REQUIRED')
    steps = [dict(id='source', op='read', tool=tool)]
    previous = 'source'
    for i in range(1, count-2):
        name = 'filtered'+str(i)
        steps.append(dict(id=name, op='filter', inputs=[previous],
                          spec=dict(field='polygons', predicate='ge', value=i*20)))
        previous = name
    steps.append(dict(id='selected', op='select', inputs=[previous], spec=dict(fields=['path', 'polygons'])))
    steps.append(dict(id='summary', op='aggregate', inputs=['selected'], spec=dict(field='polygons')))
    return dict(version=2, steps=steps, returns=['summary'])


def geometry_fixture(count=128, points=48):
    """Synthetic geometry with exact integers, explicit UV gaps and filtered-away error."""
    return [dict(path='|fixture|mesh'+str(i), polygons=100+i*20,
                 points=[[j/8, (i+j)/16, (j%7)/32] for j in range(points)],
                 errors=['UNMAPPED_FACES'] if i == 0 else [],
                 unmapped_faces=3 if i == 0 else 0, overlap='NOT_CHECKED') for i in range(count)]
