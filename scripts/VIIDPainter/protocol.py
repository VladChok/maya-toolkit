"""Shared palette, bake manifest and local Painter handoff."""

from dataclasses import asdict, dataclass
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import time
import uuid


SCHEMA = 2
RESOLUTIONS = (512, 1024, 2048, 4096)
PADDINGS = (4, 8, 16)
PNG_NAME = "VI_ColorID.png"
MANIFEST_NAME = "VI_ColorID.json"
SURFACE_NAME = "VI_Surface.jsonl.gz"
HEARTBEAT_SECONDS = 15


class Conflict(ValueError):
    """The source or target needs the artist's attention."""

    def __init__(self, message, faces=(), *, add_to_selection=False):
        super().__init__(message)
        self.faces = tuple(faces)
        self.add_to_selection = add_to_selection


def is_id(value):
    return isinstance(value, str) and len(value) == 32 and all(
        letter in "0123456789abcdef" for letter in value
    )


def rgb8(value):
    if (not isinstance(value, (list, tuple)) or len(value) != 3
            or any(type(channel) is not int or not 0 <= channel <= 255 for channel in value)):
        raise ValueError("Expected three RGB bytes")
    return tuple(value)


def label(value):
    if (not isinstance(value, str) or not value or value != value.strip() or len(value) > 96
            or any(ord(char) < 32 or ord(char) == 127 for char in value)):
        raise ValueError("Use a name of 1 to 96 characters without control characters.")
    return value


@dataclass(frozen=True)
class ColorID:
    id: str
    name: str
    rgb: tuple

    def __post_init__(self):
        if not is_id(self.id):
            raise ValueError("Invalid Color ID")
        label(self.name)
        object.__setattr__(self, "rgb", rgb8(self.rgb))

    @classmethod
    def new(cls, name, rgb):
        return cls(uuid.uuid4().hex, name.strip(), rgb)


def read_colors(data):
    if not isinstance(data, list):
        raise ValueError("Invalid palette")
    colors = tuple(ColorID(row["id"], row["name"], row["rgb"]) for row in data)
    if (len({color.id for color in colors}) != len(colors)
            or len({color.name.casefold() for color in colors}) != len(colors)
            or len({color.rgb for color in colors}) != len(colors)):
        raise Conflict("Every ID needs a unique name and RGB value.")
    return colors


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")


def read_json(path, max_size=2_000_000):
    with Path(path).open("rb") as stream:
        data = stream.read(max_size + 1)
    if len(data) > max_size:
        raise ValueError(f"JSON file is too large: {Path(path).name}")
    return json.loads(data.decode("utf-8"))


def write_json(path, data):
    path = Path(path)
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        temporary.write_bytes(json_bytes(data))
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def make_manifest(scene_id, material, texture_set, uv_set, resolution, padding,
                  colors, counts, background, image, surface, stats, subpixel):
    return {
        "schema": SCHEMA,
        "source": {"scene_id": scene_id, "material": material, "uv_set": uv_set},
        "texture_set": texture_set,
        "image": PNG_NAME,
        "sha256": digest(image),
        "surface": {"file": SURFACE_NAME, "sha256": digest(surface), "faces": stats["faces"]},
        "resolution": resolution,
        "padding": padding,
        "background": background,
        "colors": [dict(asdict(color), faces=counts[color.id]) for color in colors],
        "statistics": stats,
        "subpixel_components": subpixel,
    }


def load_bundle(directory):
    directory = Path(directory)
    manifest = read_json(directory / MANIFEST_NAME)
    if manifest.get("schema") != SCHEMA or manifest.get("image") != PNG_NAME:
        raise Conflict("Rebake in Maya with P04.1 to include a surface snapshot.")
    source = manifest["source"]
    if not is_id(source["scene_id"]):
        raise ValueError("Invalid source scene identifier")
    for name in (source["material"], source["uv_set"], manifest["texture_set"]):
        label(name)
    size = manifest["resolution"]
    if size not in RESOLUTIONS or manifest["padding"] not in PADDINGS:
        raise ValueError("Unsupported bake resolution or padding")
    colors = read_colors(manifest["colors"])
    if (not colors or rgb8(manifest["background"]) in {color.rgb for color in colors}
            or any(type(row.get("faces")) is not int or row["faces"] < 1 for row in manifest["colors"])):
        raise ValueError("Invalid used ID list or background")
    image = directory / PNG_NAME
    with image.open("rb") as stream:
        header = stream.read(29)
    expected_header = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
        + struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    )
    if header != expected_header or image.stat().st_size > 64 * 1024 * 1024:
        raise ValueError("Expected a non-interlaced RGB8 PNG at the declared resolution")
    if manifest["sha256"] != digest(image):
        raise Conflict("The ID map differs from the exported manifest. Bake again.")
    surface = manifest.get("surface", {})
    stats = manifest["statistics"]
    face_count = sum(row["faces"] for row in manifest["colors"])
    if (surface.get("file") != SURFACE_NAME or surface.get("faces") != face_count
            or stats["faces"] != face_count or not 0 <= stats["subpixel_faces"] <= face_count
            or len(manifest["subpixel_components"]) != stats["subpixel_faces"]):
        raise Conflict("The manifest surface or subpixel count is inconsistent. Bake again.")
    if surface["sha256"] != digest(directory / SURFACE_NAME):
        raise Conflict("The surface snapshot differs from the exported manifest. Bake again.")
    return manifest, colors


def subpixel_warning(manifest):
    count = manifest["statistics"]["subpixel_faces"]
    return f"Subpixel faces at {manifest['resolution']} px ({count:,} without a covered texel center)." if count else ""


def bridge_root():
    explicit = os.environ.get("VI_ID_PAINTER_BRIDGE")
    if explicit:
        return Path(explicit).resolve()
    return Path(os.environ["LOCALAPPDATA"]) / "VI_ID_Painter" / "bridge"


def connection(root):
    try:
        target = read_json(root / "connection.json", max_size=8192)
        age = time.time() - target["heartbeat"]
        if (target["schema"] == SCHEMA and is_id(target["token"]) and 0 <= age <= HEARTBEAT_SECONDS
                and isinstance(target["texture_sets"], list)
                and not (root / target["token"] / "closed.json").exists()):
            return target
    except (OSError, ValueError, TypeError, KeyError):
        pass
    raise Conflict("In Painter, open the target project and choose Edit > Connect VI ID Painter.")


def submit(root, bundle, target):
    manifest, _ = load_bundle(bundle)
    current = connection(root)
    if current["token"] != target["token"]:
        raise Conflict("The Painter connection changed. Check the target project and send again.")
    if manifest["texture_set"] not in current["texture_sets"]:
        raise Conflict(f"Painter has no Texture Set named {manifest['texture_set']!r}.")
    session = root / current["token"]
    request_id = uuid.uuid4().hex
    staging = session / f".{request_id}"
    staging.mkdir()
    try:
        for name in (PNG_NAME, MANIFEST_NAME, SURFACE_NAME):
            shutil.copyfile(Path(bundle) / name, staging / name)
        load_bundle(staging)
        write_json(staging / "request.json", {
            "schema": SCHEMA, "token": target["token"], "project_id": target["project_id"],
            "submitted_at": time.time(),
        })
        request = session / request_id
        staging.rename(request)
        return request
    finally:
        if staging.exists():
            shutil.rmtree(staging)
