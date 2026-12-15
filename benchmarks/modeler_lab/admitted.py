"""Integration points for the future GO. No CLI, no launcher and no implicit approval.
Only the owner-controlled launcher may supply a permit and the private channel key.
"""
import time
from pathlib import Path
from . import plan
from .plan import require, save, pin, BUDGET
from .channel import Dispatcher,Remote
from .host import Host
from .capture import assert_disposable


def check(root,arm,permit):
    require(arm in ('A','B') and permit['arm']==arm and permit['plan_sha256']==pin(root/'plan.json')
            and permit['manual_once'] is True and permit['scope']=='DISPOSABLE_MODELER_LAB'
            and time.monotonic()<permit['deadline'],'NOT_ADMITTED')
    plan.verify(root)
    other=root/('A' if arm=='B' else 'B')
    if arm=='B' or (other/'started.json').exists():
        require((other/'closed.json').is_file(),'PARALLEL_OR_UNCLOSED')
    require(not (root/arm/'started.json').exists(),'NO_REPEAT')


def open_copy(c,folder):
    """Called once by host_side in an empty profile. The source contains two script nodes."""
    from first_assembly_hold.guard import empty_allowlist
    profile=folder/'profile'
    scene=folder/'Tron.ma'
    require(folder.parent.parent==plan.LAB and folder.name in ('A','B')
            and profile.is_dir() and profile.resolve()==profile
            and Path(c.internalVar(userAppDir=True)).resolve()==profile
            and c.about(apiVersion=True)==20260300 and not c.file(q=True,sceneName=True)
            and not c.file(q=True,modified=True) and not c.ls(type='mesh')
            and scene.resolve()==scene and scene.stat().st_nlink==1
            and pin(scene)==plan.PINS['source_sha256']['Tron_baseline.ma'],'NONEMPTY_OR_FOREIGN')
    empty_allowlist(c)
    c.file(scene.as_posix(),open=True,executeScriptNodes=False,loadReferenceDepth='none',prompt=False)
    assert_disposable(c,scene,profile)
    empty_allowlist(c)


def host_side(c,root,arm,permit,key):
    """One fresh profile and manually approved plug-in per arm. Run on the Maya main thread."""
    from first_assembly_hold.guard import empty_allowlist
    check(root,arm,permit)
    folder=root/arm
    save(folder/'host-reserved.json',dict(arm=arm,plan=permit['plan_sha256']))
    open_copy(c,folder)
    empty_allowlist(c)
    if arm=='A':
        from .direct import PLUGIN
    else:
        from modeler_mesh.transaction import PLUGIN
    require(PLUGIN.stem not in (c.pluginInfo(q=True,listPlugins=True) or []),'ALREADY_LOADED')
    expected=pin(PLUGIN)
    require(expected==permit['plugin_sha256'],'PLUGIN_PIN')
    # The isolated Maya security prompt belongs to the owner. No settings changes.
    c.loadPlugin(str(PLUGIN),quiet=True)
    empty_allowlist(c)
    require(pin(PLUGIN)==expected and c.pluginInfo(PLUGIN.stem,q=True,loaded=True)
            and Path(c.pluginInfo(PLUGIN.stem,q=True,path=True)).resolve()==PLUGIN,'PLUGIN_DRIFT')
    host=Host(c,root,arm)
    (folder/'channel').mkdir()
    return Dispatcher(host,folder=folder/'channel',arm=arm,key=key,deadline=permit['deadline'])


def controller_side(server,workspace,root,arm,permit,key,proof):
    """For an externally admitted session. Launcher must stop the dispatcher, revoke and close on any exit."""
    from .astra import bind
    from .cycle import Trial
    check(root,arm,permit)
    require(proof['dialog_count']==1 and proof['trusted_paths']==0 and proof['ik_ready'] is True
            and proof['equal_samples']>=3 and proof['stable_seconds']>=3
            and proof['peers_preserved'] is True and proof['profile_owned'] is True,'HOST_PROOF')
    folder=root/arm
    save(folder/'admission.json',proof)
    channel=Remote(folder=folder/'channel',arm=arm,key=key,deadline=permit['deadline'])
    session={}
    try:
        ask=bind(server,arm,workspace,session)
        save(folder/'session.json',session)
        return Trial(arm,folder,channel,ask).run()
    finally:
        channel.closed=True


def verify_exit(root,arm,closure):
    from first_assembly_hold.guard import require_closed_profile
    folder=root/arm
    require(all(closure[k] is True for k in ('child_gone','peers_preserved','peer_listeners_preserved',
            'pins_preserved','grant_absent','client_closed')),'CLOSE_HOLD')
    require_closed_profile(folder/'profile')
    plan.verify(root)
    save(folder/'closed.json',dict(status='CLOSED',plan_sha256=pin(root/'plan.json'),
                                   trial_sha256=pin(folder/'trial.json'),closure=closure))
