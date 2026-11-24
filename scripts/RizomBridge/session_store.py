"""Versioned, session-local metadata for the RizomUV exchange."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import uuid


def scene_identity(path):
    return os.path.normcase(os.path.realpath(path)) if path else None


def fingerprint(mesh):
    payload = json.dumps(mesh, separators=(',', ':'), allow_nan=False)
    return hashlib.sha256(payload.encode('utf-8')).hexdigest()


def record(path, scene, baseline, targets):
    """Publish only after Link confirms the exchange. The FBX is never rewritten."""
    path = Path(path)
    row = dict(schema=1, status='SESSION READY', scene=scene_identity(scene),
               exported_at=datetime.now(timezone.utc).isoformat(), fbx=path.name,
               sha256=baseline, targets=targets)
    if row['scene'] is None:
        return
    final = path.with_name('session.v1.json')
    staging = final.with_name('.session-' + uuid.uuid4().hex + '.tmp')
    try:
        with staging.open('x', encoding='utf-8') as handle:
            json.dump(row, handle, indent=2, ensure_ascii=False, allow_nan=False)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(staging, final)
    finally:
        staging.unlink(missing_ok=True)


def latest(configured_fbx, scene):
    """Read the newest record for this named scene only."""
    scene = scene_identity(scene)
    if scene is None:
        return None, None
    sessions = Path(configured_fbx).parent / 'sessions'
    matches = []
    for manifest in sessions.glob('*/session.v1.json'):
        try:
            row = json.loads(manifest.read_text(encoding='utf-8'))
            if row['schema'] != 1 or row['status'] != 'SESSION READY' or row['scene'] != scene:
                continue
            if row['fbx'] != Path(configured_fbx).name or not row['targets']:
                continue
            when = datetime.fromisoformat(row['exported_at'])
            if when.tzinfo is None:
                continue
            matches.append((when, manifest, row))
        except (OSError, ValueError, TypeError, KeyError):
            continue
    if not matches:
        return None, None
    _, manifest, row = max(matches,key=lambda item:(item[0],item[1].as_posix()))
    fbx = manifest.with_name(row['fbx'])
    if fbx.resolve().parent != manifest.resolve().parent:
        return None, None
    return fbx, row
