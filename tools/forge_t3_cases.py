"""Owner requests and independent expected scene states. The MCP server never reads these cases."""

PROMPTS = {
    'A':'Создай куб Forge_ABox, перемести его в [2,0,0] и проверь его положение. Материал оставь исходным.',
    'B':'Создай куб Forge_BFirst и плоскость Forge_BSecond. Переименуй куб в Forge_BBlock и плоскость в Forge_BFloor. Поставь Forge_BBlock в [3,0,0], Forge_BFloor в [-2,0,1]. Проверь оба объекта.',
    'C':'Создай куб Forge_CBox, назначь тестовый материал и проверь, что он назначен всем шести граням.',
    'D':'Создай плоскость Forge_DPlane. Сдвинь все UV набора map1 на [0.25,-0.125] и проверь UV после изменения. Материал оставь исходным.',
    'E':'Создай куб Forge_EBox и плоскость Forge_EPlane. Поставь куб в [1,0,2] и назначь ему тестовый материал. Сдвинь UV плоскости на [-0.125,0.25]. Проверь оба объекта. После проверки оператор выполнит Undo.',
}

# These expectations are consumed after T3 returns. They are never sent to the model.
# Initial name, final name, type, position, assigned material, relative UV shift.
DEFAULT = 'initialShadingGroup'
MATERIAL = 'P032_SG'
EXPECTED = {
    'A':[('Forge_ABox','Forge_ABox','cube',[2,0,0],DEFAULT,[0,0])],
    'B':[('Forge_BFirst','Forge_BBlock','cube',[3,0,0],DEFAULT,[0,0]),
         ('Forge_BSecond','Forge_BFloor','plane',[-2,0,1],DEFAULT,[0,0])],
    'C':[('Forge_CBox','Forge_CBox','cube',[0,0,0],MATERIAL,[0,0])],
    'D':[('Forge_DPlane','Forge_DPlane','plane',[0,0,0],DEFAULT,[.25,-.125])],
    'E':[('Forge_EBox','Forge_EBox','cube',[1,0,2],MATERIAL,[0,0]),
         ('Forge_EPlane','Forge_EPlane','plane',[0,0,0],DEFAULT,[-.125,.25])],
}
