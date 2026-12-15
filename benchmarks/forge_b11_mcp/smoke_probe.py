"""Observations inside the disposable smoke only. Never change history or retain a command."""


def sample(host, cmds, phase):
    entries = host.ownership.entries
    entry = entries[0] if len(entries) == 1 else None
    work = entry.work() if entry else None
    host.log('smoke_queue', phase=phase, depth=cmds.undoInfo(q=True), entries=len(entries),
             unlimited=bool(cmds.undoInfo(q=True, infinity=True)),
             enabled=bool(cmds.undoInfo(q=True, state=True)),
             transaction=getattr(work, 'state', None), alive=work is not None)


def matches(rows, stop):
    if [r.get('phase') for r in rows] != ['initial', 'before_stop', 'after_stop']:
        return False
    if not all(r.get('main_thread') is True and r.get('unlimited') is True and
               r.get('enabled') is True and type(r.get('depth')) is int for r in rows):
        return False
    start, before, after = rows
    state = 'UNDONE' if stop == 'undo' else 'APPLIED'
    delta = {'redo': 1, 'undo': 0, 'foreign': 2}[stop]
    return (start['entries'] == 0 and before['entries'] == after['entries'] == 1
            and before['alive'] and before['transaction'] == state
            and before['depth'] == start['depth'] + delta
            and after['depth'] == start['depth'] + (2 if stop == 'foreign' else 0)
            and after['alive'] and after['transaction'] == ('APPLIED' if stop == 'foreign' else 'UNDONE'))


def attach():
    import maya.cmds as c
    from forge_b11_mcp.host import HostB11Mcp
    from maya_toolkit.code_mode.v1.contract import require
    configure, verify = HostB11Mcp.configure_host, HostB11Mcp.verify_work

    def begin(self, *args, **kwargs):
        sample(self, c, 'initial')
        require(c.undoInfo(q=True, state=True), 'UNDO_DISABLED')
        require(c.undoInfo(q=True, infinity=True), 'UNDO_QUEUE_BOUNDED')
        return configure(self, *args, **kwargs)

    def finish(self):
        sample(self, c, 'before_stop')
        try:
            return verify(self)
        finally:
            sample(self, c, 'after_stop')

    HostB11Mcp.configure_host, HostB11Mcp.verify_work = begin, finish
