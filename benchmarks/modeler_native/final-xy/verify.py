"""Read-only delivery check. Default checks published bytes. --local also requires the private bench."""
from pathlib import Path
import hashlib
import json
import sys
import zipfile

HERE = Path(__file__).resolve().parent
ARCHIVE = "6fce847169fb5b35e0260e92e51116d86a9656ab43c37f5975dca55e1f3ae7e6"


def check(ok, label):
    if not ok:
        raise ValueError(label)


def read(path):
    return json.loads(path.read_bytes())


def sha(data):
    return hashlib.sha256(data).hexdigest()


def published():
    archive = HERE / "FlameCrest-XY.zip"
    check(sha(archive.read_bytes()) == ARCHIVE, "ARCHIVE_PIN")
    index = read(HERE / "pixels.json")
    files = HERE / "views"
    check({p.relative_to(files).as_posix(): sha(p.read_bytes())
           for p in files.rglob("*") if p.is_file()} == index, "VIEWS")
    with zipfile.ZipFile(archive) as z:
        check(len(z.namelist()) == len(index) == 35 and z.testzip() is None, "ZIP")
        check({n: sha(z.read(n)) for n in z.namelist()} == index, "ZIP_CONTENT")
    print("PASS published archive and 35 files")


def local():
    sys.path.insert(0, str(HERE.parents[1]))
    from PIL import Image, ImageChops
    from modeler_native.audit_pair import audit, roots
    from modeler_lab.plan import LAB, pin
    from modeler_mesh import validate

    check(audit() == read(HERE.parent / "results.json"), "AUDIT")
    blind = LAB / "run-04/blind"
    key = read(blind / "private-key.json")
    check(set(key) == {"X", "Y"} and {s["arm"] for s in key.values()} == {"A", "B"}, "LABELS")
    models = read(HERE / "verified-models.json")
    check(models == read(blind / "verified-models.json"), "SDK")
    for label, proof in key.items():
        arm = proof["arm"]
        f = roots[arm] / arm
        check(pin(f / "trial.json") == proof["trial_sha256"], "TRIAL")
        scene = blind / "models" / ("Crest-" + label + ".ma")
        check(models[label]["reopened"] and pin(scene) == models[label]["sha256"], "SCENE")
        view = f / "view-3"
        for src in view.glob("*.png"):
            with Image.open(src) as a, Image.open(HERE / "views" / label / src.name) as b:
                check(a.size == b.size and not ImageChops.difference(
                    a.convert("RGB"), b.convert("RGB")).getbbox(), "PIXELS")
        details = read(view / "measurements.json")
        mesh = validate(read(f / "proposal-2.json")["mesh"])
        expected = {k: mesh[k] for k in ("counts", "soft_edges", "hard_edges", "uv_coverage", "uv_set")}
        expected.update({k: details[k] for k in ("dimensions_cm", "max_gap_cm", "min_gap_cm",
                         "relief_range_cm", "penetration_pixels", "contact_xy_cm", "views")})
        expected["triangle_min_gap_cm"] = details["clearance"]["min_gap_cm"]
        check(expected == read(HERE / "measurements.json")[label], "MEASUREMENTS")
    old = read(LAB / "run-02/B/trial.json")
    new = read(LAB / "run-04/B/trial.json")
    check(sum(c["ms"] for r in (old, new) for c in r["captures"]) == 5805, "B_CAPTURE")
    check(new["turns"][0]["restore_ms"] == 1719, "RESTORE")
    print("PASS local audit, both reopened file hashes, measurements and native pixels")


if __name__ == "__main__":
    published()
    if "--local" in sys.argv:
        local()
