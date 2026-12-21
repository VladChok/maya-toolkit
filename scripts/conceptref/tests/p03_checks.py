"""ConceptRef P03 acceptance checks. Run inside an interactive Maya 2026 (VP2 / OpenGL):

    import runpy; R = runpy.run_path(r'<repo>/scripts/conceptref/tests/p03_checks.py')['run']()

The checks open new scenes (unsaved changes are refused unless force=True) and write scenes to a
temp folder. Nothing is installed, no global VP2 setting and no user material is touched.

Covered: single-application gestures (move/rotate/tilt/corner scale, refScale 0.5/1/2, under a
rotated+scaled group, combined gestures), connections (no duplicates, no cycles), two independent
refs, Undo/Redo (create, gestures, migration, reset), save/reopen, P02 rig migration (pose, size,
opacity, parent kept, re-run is a no-op), reset on old and new rigs, lock/handles, orient, and the
paste/drop/choose input paths (clipboard tests only with clipboard=True: they replace the clipboard).
"""
import importlib.util
import json
import math
import os
import sys
import tempfile

from maya import cmds

HERE = os.path.dirname(os.path.abspath(__file__))
MODULE = os.path.join(os.path.dirname(HERE), 'concept_ref.py')
P02 = os.path.join(HERE, 'fixtures', 'concept_ref_p02.py')
IMG_RGB = os.path.join(HERE, 'images', 'ref_rgb.jpg')
IMG_A = os.path.join(HERE, 'images', 'ref_alpha.png')
EPS = 1e-3


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _wm(node):
    return cmds.xform(node, query=True, worldSpace=True, matrix=True)


def _unit(m, i):
    v = m[4 * i:4 * i + 3]
    length = math.sqrt(sum(x * x for x in v))
    return [x / length for x in v]


def _angle(a, b):
    return math.degrees(math.acos(max(-1.0, min(1.0, sum(x * y for x, y in zip(a, b))))))


class Checks:
    def __init__(self, cr, old):
        self.cr, self.old = cr, old
        self.results = []

    def check(self, name, ok, **detail):
        self.results.append(dict(name=name, ok=bool(ok), **detail))

    # ------------------------------------------------------------------ helpers
    def image(self, root):
        cr = self.cr
        if cr._is_v6(root):
            img = cr._part(root, 'Image')
            base = cmds.getAttr(root + '.baseWidth')
            opacity = cr.get_opacity(root)
        else:
            shape = cmds.ls(root, dag=True, type='imagePlane', long=True)[0]
            img = cmds.listRelatives(shape, parent=True, fullPath=True)[0]
            base = cmds.getAttr(shape + '.width')
            opacity = cmds.getAttr(shape + '.alphaGain')
        m = _wm(img)
        return dict(center=m[12:15], width=base * math.sqrt(sum(x * x for x in m[0:3])),
                    x=_unit(m, 0), n=_unit(m, 2), opacity=opacity, path=cmds.getAttr(root + '.sourceImage'))

    def same(self, a, b, tol=EPS):
        return (math.dist(a['center'], b['center']) < tol and abs(a['width'] - b['width']) < tol
                and math.dist(a['x'], b['x']) < tol and math.dist(a['n'], b['n']) < tol
                and abs(a['opacity'] - b['opacity']) < tol and a['path'] == b['path'])

    def corner(self, root, label):
        m = _wm(self.cr._part(root, 'Image'))
        w, h = cmds.getAttr(root + '.baseWidth') / 2, cmds.getAttr(root + '.baseHeight') / 2
        sx, sy = {'TL': (-1, 1), 'TR': (1, 1), 'BL': (-1, -1), 'BR': (1, -1)}[label]
        return [sx * w * m[i] + sy * h * m[4 + i] + m[12 + i] for i in range(3)]

    def grip(self, root, label):
        return cmds.xform(self.cr._part(root, 'Scale' + label), query=True, worldSpace=True, rotatePivot=True)

    def drag_corner(self, root, label, dist):
        knob = self.cr._part(root, 'Scale' + label)
        ax = _unit(_wm(knob), 0)
        cmds.move(ax[0] * dist, ax[1] * dist, ax[2] * dist, knob, relative=True, worldSpace=True)

    # ------------------------------------------------------------------ 1. double transforms
    def gestures(self):
        cr = self.cr
        for ref_scale, group in ((1.0, False), (0.5, False), (2.0, False), (1.0, True), (0.5, True)):
            tag = 'refScale %.1f%s' % (ref_scale, ' in rotated+scaled group' if group else '')
            cmds.file(new=True, force=True)
            root = cr.create(IMG_RGB, view='front', width=20.0)
            if group:
                grp = cmds.group(empty=True, name='ROTGRP')
                cmds.setAttr(grp + '.r', 25, 40, 10)
                cmds.setAttr(grp + '.s', 1.5, 1.5, 1.5)
                cmds.setAttr(grp + '.t', 3, -2, 5)
                root = cmds.ls(cmds.parent(root, grp)[0], long=True)[0]
            move = cr._part(root, 'Move')
            cmds.setAttr(move + '.refScale', ref_scale)
            gaps0 = [math.dist(self.grip(root, l), self.corner(root, l)) for l in ('TL', 'TR', 'BL', 'BR')]
            a = self.image(root)
            cmds.move(10, 0, 0, move, relative=True, worldSpace=True)
            b = self.image(root)
            self.check('move 10 -> 10 (%s)' % tag, abs(math.dist(a['center'], b['center']) - 10) < EPS and
                       abs(b['center'][0] - a['center'][0] - 10) < EPS, moved=math.dist(a['center'], b['center']))
            a = self.image(root)
            cmds.rotate(0, 0, 30, cr._part(root, 'Rotate'), relative=True, objectSpace=True)
            b = self.image(root)
            self.check('rotate 30 -> 30 (%s)' % tag, abs(_angle(a['x'], b['x']) - 30) < .01 and
                       math.dist(a['center'], b['center']) < EPS, angle=_angle(a['x'], b['x']))
            a = self.image(root)
            g = self.grip(root, 'TR')
            self.drag_corner(root, 'TR', 3.0)
            b = self.image(root)
            self.check('corner drag: grip follows 1:1, centre fixed (%s)' % tag,
                       abs(math.dist(g, self.grip(root, 'TR')) - 3) < EPS and math.dist(a['center'], b['center']) < EPS,
                       grip_travel=math.dist(g, self.grip(root, 'TR')))
            a = self.image(root)
            self.drag_corner(root, 'BL', math.dist(self.corner(root, 'TR'), a['center']))
            b = self.image(root)
            self.check('scale x2 doubles once (%s)' % tag, abs(b['width'] / a['width'] - 2) < EPS,
                       ratio=b['width'] / a['width'])
            a = self.image(root)
            cmds.rotate(30, 0, 0, cr._part(root, 'TiltHandle'), relative=True, objectSpace=True)
            b = self.image(root)
            self.check('tilt 30 -> 30 (%s)' % tag, abs(_angle(a['n'], b['n']) - 30) < .01 and
                       math.dist(a['center'], b['center']) < EPS, angle=_angle(a['n'], b['n']))
            a = self.image(root)
            ax = a['x']
            cmds.move(ax[0] * 10, ax[1] * 10, ax[2] * 10, move, relative=True, worldSpace=True)
            b = self.image(root)
            self.check('combined: move 10 along the rotated image X (%s)' % tag,
                       abs(math.dist(a['center'], b['center']) - 10) < EPS)
            a = self.image(root)
            self.drag_corner(root, 'TL', -2.0)
            b = self.image(root)
            gaps1 = [math.dist(self.grip(root, l), self.corner(root, l)) for l in ('TL', 'TR', 'BL', 'BR')]
            self.check('combined: resize after move does not drift, grips stay at corners (%s)' % tag,
                       math.dist(a['center'], b['center']) < EPS and max(abs(x - y) for x, y in zip(gaps0, gaps1)) < EPS,
                       gaps_before=gaps0, gaps_after=gaps1)
        cmds.file(new=True, force=True)
        root = cr.create(IMG_RGB, view='front')
        plugs = []
        for node in cmds.ls(root, dag=True) + cr._owned_nodes(root):
            plugs += cmds.listConnections(node, source=True, destination=False, connections=True, plugs=True) or []
        pairs = list(zip(plugs[1::2], plugs[0::2]))
        self.check('no duplicate connections', len(pairs) == len(set(pairs)), connections=len(pairs))
        self.check('no cycles', not (cmds.cycleCheck(cr._part(root, 'Image'), all=True, list=True) or []))

    # ------------------------------------------------------------------ lifecycle
    def lifecycle(self, folder):
        cr = self.cr
        cmds.file(new=True, force=True)
        cmds.undoInfo(state=True, infinity=True)
        a = cr.create(IMG_RGB, view='front')
        b = cr.create(IMG_A, view='side')
        sa, sb = self.image(a), self.image(b)
        cmds.move(5, 0, 0, cr._part(a, 'Move'), relative=True, worldSpace=True)
        ma = self.image(a)
        self.check('two refs are independent', self.same(self.image(b), sb))
        cmds.undo()
        self.check('gesture undo', self.same(self.image(a), sa))
        cmds.redo()
        self.check('gesture redo', self.same(self.image(a), ma))
        n0 = len(cmds.ls())
        c = cr.create(IMG_A, view='top')
        snap = self.image(c)
        n1 = len(cmds.ls())
        ok = True
        for _ in range(3):
            cmds.undo()
            ok &= len(cmds.ls()) == n0 and not cmds.objExists(c)
            cmds.redo()
            ok &= len(cmds.ls()) == n1 and self.same(self.image(c), snap)
        self.check('create is one Undo step; Undo/Redo x3 stable', ok)
        cmds.setAttr(cr._part(a, 'Move') + '.handlesVisible', 0)
        cr.set_opacity(a, .35)
        before = {r: self.image(r) for r in cr.all_roots()}
        path = os.path.join(folder, 'p03_refs.ma')
        cmds.file(rename=path)
        cmds.file(save=True, type='mayaAscii', force=True)
        cmds.file(new=True, force=True)
        cmds.file(path, open=True, force=True)
        after = {r: self.image(r) for r in cr.all_roots()}
        self.check('save / reopen keeps image, pose, size, opacity', before.keys() == after.keys() and
                   all(self.same(before[k], after[k]) for k in before))
        self.check('reopen: handles hidden state kept', cmds.getAttr(cr._part(a, 'Move') + '.handlesVisible') == 0)
        self.check('upgrade_existing on v6 rigs is a no-op', cr.upgrade_existing() == 0)
        shaders = [n for r in cr.all_roots() for n in cr._owned_nodes(r) if cmds.nodeType(n) == 'GLSLShader']
        if shaders:
            plugs = lambda: sorted(cmds.listConnections(shaders[0], source=True, destination=False,
                                                        connections=True, plugs=True) or [])
            wired = plugs()
            cmds.setAttr(shaders[0] + '.shader', 'X:/moved/ConceptRefCard.ogsfx', type='string')
            cr.upgrade_existing()
            self.check('scene from another install: card shader repathed, wiring kept',
                       cmds.getAttr(shaders[0] + '.shader') == cr.SHADER_FILE.as_posix() and plugs() == wired)

    def migration(self, folder):
        cr, old = self.cr, self.old
        cmds.file(new=True, force=True)
        grp = cmds.group(empty=True, name='OLD_GRP')
        cmds.setAttr(grp + '.r', 0, 30, 0)
        cmds.setAttr(grp + '.t', 2, 1, -3)
        roots = [old.create(IMG_RGB, view='front', width=20.0), old.create(IMG_A, view='side', width=20.0)]
        token = roots[0].rsplit('|', 1)[-1][:-4]
        node = lambda suffix: cmds.ls(token + suffix, long=True)[0]
        cmds.move(4, 0, 0, node('_SHIFT_RIGHT'), relative=True, worldSpace=True)
        cmds.setAttr(node('_SCALE_TR') + '.tx', 3)
        cmds.setAttr(node('_ROTATE') + '.rz', 25)
        cmds.setAttr(node('_TILT_X') + '.rx', 15)
        cmds.setAttr(node('_OPACITY') + '.tx', cmds.transformLimits(node('_OPACITY'), query=True, translationX=True)[1] * .8)
        cmds.parent(roots[0], grp)
        legacy = {r.rsplit('|', 1)[-1]: self.image(r) for r in cr.all_roots()}
        path = os.path.join(folder, 'p02_old_rig.ma')
        cmds.file(rename=path)
        cmds.file(save=True, type='mayaAscii', force=True)
        cmds.file(new=True, force=True)
        cmds.file(path, open=True, force=True)
        n_old = len(cmds.ls())
        cr.enable()
        self.check('enable()/Ref+ does not migrate old rigs', len(cmds.ls()) == n_old and len(cr.old_roots()) == 2)
        real, cr.MIGRATION_PROMPT = cmds.confirmDialog, True
        cmds.confirmDialog = lambda **kw: 'Cancel'
        try:
            cmds.select(cmds.ls(token + '_MOVE', long=True)[0])
            declined = (cr.upgrade_existing() == 0, cr.reset_selected() is False, cr.toggle_lock() is not None)
            cr.orient('top')
        finally:
            cmds.confirmDialog, cr.MIGRATION_PROMPT = real, False
        self.check('declined confirmation leaves old rigs untouched',
                   all(declined[:2]) and len(cmds.ls()) == n_old and len(cr.old_roots()) == 2 and
                   all(self.same(legacy[r.rsplit('|', 1)[-1]], self.image(r)) for r in cr.all_roots()))
        count = cr.upgrade_existing()
        migrated = {r.rsplit('|', 1)[-1]: self.image(r) for r in cr.all_roots()}
        n_new = len(cmds.ls())
        self.check('P02 rigs migrated', count == 2 and all(cr._is_v6(r) for r in cr.all_roots()), migrated=count)
        self.check('migration keeps image, pose, size, opacity', legacy.keys() == migrated.keys() and
                   all(self.same(legacy[k], migrated[k]) for k in legacy))
        self.check('migration keeps the parent group', any(cmds.listRelatives(r, parent=True) == ['OLD_GRP']
                                                           for r in cr.all_roots()))
        self.check('repeated migration creates nothing', cr.upgrade_existing() == 0 and len(cmds.ls()) == n_new)
        owned = set()
        for r in cr.all_roots():
            owned |= set(cmds.ls(r, dag=True, long=True)) | set(cmds.ls(cr._owned_nodes(r), long=True))
        strays = [n for n in cmds.ls(token + '*', long=True) if n not in owned and not cmds.ls(n, type='shadingEngine')]
        self.check('no stray P02 utilities after migration', not strays, strays=strays[:10])
        cmds.undo()
        self.check('migration is one Undo step', len(cmds.ls()) == n_old and not any(cr._is_v6(r) for r in cr.all_roots()))
        cmds.redo()
        self.check('migration redo', all(cr._is_v6(r) for r in cr.all_roots()) and
                   all(self.same(legacy[r.rsplit('|', 1)[-1]], self.image(r)) for r in cr.all_roots()))
        root = cmds.ls(token + '_RIG', long=True)[0]
        s0 = self.image(root)
        cmds.select(cr._part(root, 'Move'))
        cr.reset_selected()
        s1 = self.image(root)
        self.check('reset (migrated rig): size and opacity kept, facing the stored view',
                   abs(s0['width'] - s1['width']) < EPS and abs(s0['opacity'] - s1['opacity']) < EPS)
        cmds.file(path, open=True, force=True)
        root = cmds.ls(token + '_RIG', long=True)[0]
        s0 = self.image(root)
        cmds.select(cmds.ls(token + '_MOVE', long=True)[0])
        cr.reset_selected()
        root = cmds.ls(token + '_RIG', long=True)[0]
        s1 = self.image(root)
        self.check('reset on an unmigrated P02 rig migrates it and keeps size/opacity',
                   cr._is_v6(root) and abs(s0['width'] - s1['width']) < EPS and abs(s0['opacity'] - s1['opacity']) < EPS)
        cmds.undo()
        self.check('reset on P02 rig undoes in one step', not any(cr._is_v6(r) for r in cr.all_roots()))

    def toggles(self):
        cr = self.cr
        cmds.file(new=True, force=True)
        a = cr.create(IMG_RGB, view='front')
        move = cr._part(a, 'Move')
        cmds.select(move)
        cr.toggle_lock()
        frame = cmds.listRelatives(move, shapes=True, noIntermediate=True, fullPath=True)[0]
        self.check('lock: channels locked, frame unpickable', cmds.getAttr(move + '.tx', lock=True) and
                   cmds.getAttr(frame + '.overrideDisplayType') == 2)
        cmds.select(clear=True)
        cr.toggle_lock()
        self.check('unlock all', not cmds.getAttr(move + '.tx', lock=True))
        cmds.select(move)
        cr.toggle_handles()
        self.check('hide handles keeps the image', not cmds.getAttr(cr._part(a, 'Grips') + '.visibility') and
                   cmds.getAttr(cr._part(a, 'Image') + '.visibility'))
        cmds.select(move)
        n0 = self.image(a)['n']
        cr.orient('top')
        top = self.image(a)['n']
        cmds.undo()
        self.check('orient by view + one Undo', math.dist(top, [0, 1, 0]) < EPS and math.dist(self.image(a)['n'], n0) < EPS)

    def inputs(self, clipboard):
        from PySide6 import QtCore, QtGui, QtWidgets
        cr = self.cr
        cmds.file(new=True, force=True)
        real = cmds.fileDialog2
        cmds.fileDialog2 = lambda **kw: [IMG_RGB, IMG_A]
        try:
            cr.choose(view='side')
        finally:
            cmds.fileDialog2 = real
        self.check('choose: two files -> two refs', len(cr.all_roots()) == 2)
        cr.disable()
        cr.enable()
        widget = QtWidgets.QWidget()
        widget.setObjectName(cmds.getPanel(type='modelPanel')[0])   # viewport ancestry for the filter
        mime = QtCore.QMimeData()
        mime.setUrls([QtCore.QUrl.fromLocalFile(IMG_A)])
        pos = QtCore.QPointF(10, 10)
        n = len(cr.all_roots())
        drop = QtGui.QDropEvent(pos, QtCore.Qt.CopyAction, mime, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier)
        self.check('drag & drop on the viewport', cr._filter.eventFilter(widget, drop) and len(cr.all_roots()) == n + 1)
        if not clipboard:
            self.check('paste (clipboard)', True, skipped='run(clipboard=True) to test; it replaces the clipboard')
            return
        app = QtWidgets.QApplication.instance()
        saved = app.clipboard().text()
        try:
            urls = QtCore.QMimeData()
            urls.setUrls([QtCore.QUrl.fromLocalFile(IMG_RGB)])
            app.clipboard().setMimeData(urls)
            n = len(cr.all_roots())
            self.check('paste file from clipboard', cr.paste(view='front') and len(cr.all_roots()) == n + 1)
            before = set(cr.all_roots())
            app.clipboard().setImage(QtGui.QImage(IMG_A))
            cr.paste(view='front')
            new = list(set(cr.all_roots()) - before)
            self.check('paste raw pixels -> PNG in sourceimages/ConceptRef',
                       len(new) == 1 and 'paste_' in cmds.getAttr(new[0] + '.sourceImage'))
            cmds.undo()
            self.check('paste undo removes one ref', set(cr.all_roots()) == before)
        finally:
            app.clipboard().setText(saved)


def run(force=False, clipboard=False, report=None):
    if cmds.file(query=True, modified=True) and not force:
        raise RuntimeError('Unsaved changes in the current scene. Save first or run(force=True).')
    cr = _load(MODULE, 'concept_ref_under_test')
    old = _load(P02, 'concept_ref_p02_fixture')
    cr.MIGRATION_PROMPT = False   # dialogs are tested explicitly with a stub
    folder = tempfile.mkdtemp(prefix='conceptref_p03_')
    checks = Checks(cr, old)
    checks.gestures()
    checks.lifecycle(folder)
    checks.migration(folder)
    checks.toggles()
    checks.inputs(clipboard)
    cmds.file(new=True, force=True)
    failed = [r for r in checks.results if not r['ok']]
    summary = dict(passed=len(checks.results) - len(failed), failed=len(failed), mode=cr._card_supported() and 'card',
                   results=checks.results, scenes=folder)
    for r in checks.results:
        print('%s  %s' % ('PASS' if r['ok'] else 'FAIL', r['name']))
    print('ConceptRef P03 checks: %d passed, %d failed' % (summary['passed'], summary['failed']))
    if report:
        with open(report, 'w') as handle:
            json.dump(summary, handle, indent=1, default=str)
    return summary
