"""Offline release check for independently captured MAYA-028 runs. Never writes to a run."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from maya_toolkit.visual_inspector.analysis import open_package


def verified_run(run):
    manifest, paths = open_package(run / "Visual")
    terminal = json.loads((run / "Agent_Report.json").read_text(encoding="utf-8"))
    if (terminal.get("status") != "INSPECTION_ONLY" or terminal.get("originals_unchanged") is not True
            or terminal.get("visual_package", {}).get("package_id") != manifest["package_id"]
            or terminal.get("inputs") != dict(manifest["inputs"], source=None, target=None)
            or any(manifest["checks"].get(k) is not True for k in ("all_views","images_readable","inputs_unchanged"))):
        raise ValueError("Capture and terminal report disagree")
    return manifest, paths


def state(manifest):
    # Includes camera matrices, input digests, assignments, UV summaries, scene and pass descriptors.
    return {**manifest, "package_id": None, "images": {
        k: {field: value for field, value in frame.items() if field != "sha256"}
        for k, frame in manifest["images"].items()}}


def decoded(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("Frame changed after package verification")
    with Image.open(io.BytesIO(data)) as im:
        if im.mode not in ("RGB", "RGBA"):
            raise ValueError("Uncalibrated PNG mode")
        pixels = np.asarray(im.convert("RGBA")).copy()
        return pixels.view("<u4").reshape(im.height, im.width), (im.mode, im.info.copy())


def compare(references, candidate, approved_ids):
    """Approve only complete RGBA tuples previously measured at exactly this pixel and view."""
    if not 3 <= len(references) <= 64 or len(references) != len(approved_ids):
        raise ValueError("Expected 3 to 64 locked reference runs")
    locations = [p.resolve() for p in [*references, candidate]]
    if len(set(locations)) != len(locations):
        raise ValueError("Candidate and references must be distinct run directories")
    refs = [verified_run(p) for p in references]
    if [m["package_id"] for m, _ in refs] != approved_ids:
        raise ValueError("Reference IDs differ from the independently pinned lock")
    manifest, paths = verified_run(candidate)
    context = state(manifest)
    if any(state(m) != context for m, _ in refs):
        raise ValueError("Input, scene or pass state differs from calibration")
    unseen = {}
    for key, frame in manifest["images"].items():
        current, encoding = decoded(paths[key], frame["sha256"])
        matched = np.zeros(current.shape, dtype=bool)
        structural = frame["mode"] in ("wireframe", "uv_layout", "material_id")
        first = None
        for m, ref_paths in refs:
            pixels, reference_encoding = decoded(ref_paths[key], m["images"][key]["sha256"])
            if encoding != reference_encoding:
                raise ValueError("PNG encoding context changed in " + key)
            if structural and first is not None and not np.array_equal(first, pixels):
                raise ValueError("Structural references disagree in " + key)
            first = pixels
            matched |= current == pixels
        unseen[key] = int(np.count_nonzero(~matched))
    return dict(status="REVIEW" if any(unseen.values()) else "WITHIN_REFERENCE_OBSERVATIONS",
                package_id=manifest["package_id"], unseen_pixels=unseen,
                identical_to_reference=manifest["package_id"] in approved_ids, visual_qa="NOT_VERIFIED")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--references", nargs="+", required=True, type=Path)
    p.add_argument("--candidate", required=True, type=Path)
    p.add_argument("--lock", required=True, type=Path, help="JSON array of ordered calibration package IDs")
    p.add_argument("--lock-sha256", required=True, help="Approved SHA-256 of lock file bytes")
    args = p.parse_args()
    try:
        lock = args.lock.read_bytes()
        if hashlib.sha256(lock).hexdigest() != args.lock_sha256:
            raise ValueError("Calibration lock changed")
        result = compare(args.references, args.candidate, json.loads(lock))
    except (ValueError, OSError, KeyError, TypeError, SyntaxError) as exc:
        result = dict(status="NOT_VERIFIED", reason=str(exc))
    print(json.dumps(result))
    return 0 if result["status"] == "WITHIN_REFERENCE_OBSERVATIONS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
