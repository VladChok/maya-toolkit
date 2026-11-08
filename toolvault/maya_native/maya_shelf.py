"""Only Maya-facing module; importing this does not launch Maya or a server."""
from toolvault.maya_native.launcher import LauncherConfig, LaunchResult, LaunchStatus, NativeLauncherAdapter, MESSAGES

_adapter = None
_quit_job = None


def _get_adapter():
    global _adapter
    if _adapter is None:
        _adapter = NativeLauncherAdapter(LauncherConfig.from_env())
    return _adapter


def _show(result):
    import maya.cmds as cmds
    if result.status in {LaunchStatus.READY, LaunchStatus.FOCUSED}:
        cmds.inViewMessage(amg=result.message, pos="topCenter", fade=True)
    elif result.status != LaunchStatus.BUSY:
        cmds.warning(result.message)
        if result.status == LaunchStatus.BROWSER_FAILED and result.url:
            print(result.url)
    return result


def open_catalog():
    global _quit_job
    import maya.cmds as cmds
    adapter = _get_adapter()
    if _quit_job is None:
        _quit_job = cmds.scriptJob(event=["quitApplication", close_catalog], runOnce=True)
    return _show(adapter.open_catalog())


def focus_catalog():
    return open_catalog()


def close_catalog():
    global _quit_job
    import maya.cmds as cmds
    result = _get_adapter().close_catalog()
    if _quit_job is not None:
        if cmds.scriptJob(exists=_quit_job):
            cmds.scriptJob(kill=_quit_job, force=True)
        _quit_job = None
    return result


def close_owned_catalog(instance_id):
    """Close one acquired instance without touching a replacement or its hook."""
    global _quit_job
    if not isinstance(instance_id, str) or not instance_id or _adapter is None:
        return LaunchResult(LaunchStatus.NOT_OWNED, None, MESSAGES[LaunchStatus.NOT_OWNED], None)
    result = _adapter.close_catalog(expected_instance_id=instance_id)
    if result.status == LaunchStatus.CLOSED and _quit_job is not None:
        import maya.cmds as cmds
        if cmds.scriptJob(exists=_quit_job):
            cmds.scriptJob(kill=_quit_job, force=True)
        _quit_job = None
    return result
