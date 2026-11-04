"""Canonical orthographic framing. Coordinates and clip distances are in cm."""
import math
import numpy as np

VIEWS = {"Front": (0, 0), "Back": (180, 0), "Left": (-90, 0), "Right": (90, 0),
         "Front_3Q": (35, 12), "Back_3Q": (215, 12)}
MODES = ("shaded", "textured", "wireframe", "normal", "material_id")
AXES = {sign + axis: np.eye(3)[idx] * value for idx, axis in enumerate("XYZ")
        for sign, value in (("+", 1), ("-", -1))}


def profile(raw):
    if not isinstance(raw, dict) or set(raw) - {"front_axis", "symmetry_intent", "pairs", "asset_type"}:
        raise ValueError("Unsupported asset profile")
    front = raw.get("front_axis")
    intent = raw.get("symmetry_intent", "unknown")
    pairs = raw.get("pairs", [])
    kind = raw.get("asset_type", "unspecified")
    if front is not None and front not in AXES:
        raise ValueError("Expected signed front axis")
    if intent not in ("unknown", "expected_match", "intentional_asymmetry"):
        raise ValueError("Unknown symmetry intent")
    if not isinstance(kind, str) or len(kind) > 100:
        raise ValueError("Invalid asset type")
    if (not isinstance(pairs, list) or len(pairs) > 8 or
            any(not isinstance(p, list) or len(p) != 2 or not all(isinstance(s, str) and s and len(s) <= 512 for s in p)
                or p[0] == p[1] for p in pairs)):
        raise ValueError("Expected up to eight pairs of distinct mesh names")
    return dict(front_axis=front, symmetry_intent=intent, pairs=pairs, asset_type=kind)


def cameras(bounds, up_axis, front_axis=None):
    box = np.asarray(bounds, dtype=float).reshape(2, 3)
    if not np.isfinite(box).all() or np.any(box[0] > box[1]) or np.array_equal(box[0], box[1]):
        raise ValueError("Cannot frame these bounds")
    up = AXES["+" + up_axis.upper()]
    front = AXES[front_axis or ("+Z" if up_axis.lower() == "y" else "-Y")]
    if up @ front:
        raise ValueError("Front axis must be perpendicular to scene up")
    lateral = np.cross(up, front)
    target = box.mean(0)
    radius = np.linalg.norm(box[1] - box[0]) / 2
    distance = max(3 * radius, 1.)
    presets = {}
    for name, angles in VIEWS.items():
        yaw, pitch = map(math.radians, angles)
        view = (front * math.cos(yaw) + lateral * math.sin(yaw)) * math.cos(pitch) + up * math.sin(pitch)
        right = np.cross(up, view)
        right /= np.linalg.norm(right)
        vertical = np.cross(view, right)
        eye = target + distance * view
        width = max(abs(right) @ (box[1]-box[0]), abs(vertical) @ (box[1]-box[0])) * 1.12
        matrix = np.eye(4)
        matrix[:3, :3] = [right, vertical, view]
        matrix[3, :3] = eye
        presets[name] = dict(matrix=matrix.ravel().tolist(), target=target.tolist(), width=max(float(width), 1e-6),
                             near=max(distance-1.1*radius, 1e-6), far=distance+1.1*radius,
                             yaw=angles[0], pitch=angles[1])
    return presets
