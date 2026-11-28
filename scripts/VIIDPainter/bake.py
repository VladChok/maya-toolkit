"""Rasterize flat RGB IDs directly into one UV tile."""

from collections import Counter
from dataclasses import dataclass
from itertools import product
import math
from pathlib import Path
import re
import shutil
import struct
import uuid
import zlib

import numpy as np

from . import surface
from .protocol import Conflict, MANIFEST_NAME, PADDINGS, PNG_NAME, RESOLUTIONS, SURFACE_NAME
from .protocol import label, make_manifest, write_json


UV_EPS = 1e-9
AREA_EPS = 1e-14


@dataclass(frozen=True)
class Triangle:
    face: str
    uv: tuple
    color_id: str


def cross(a, b, point):
    return (b[0] - a[0]) * (point[1] - a[1]) - (b[1] - a[1]) * (point[0] - a[0])


def edges(polygon):
    return zip(polygon, polygon[1:] + polygon[:1])


def prepare(triangle):
    uv = triangle.uv
    if any(not math.isfinite(value) or value < -UV_EPS or value > 1 + UV_EPS
           for point in uv for value in point):
        raise Conflict(f"{triangle.face}: the bake requires UVs inside tile 1001 (0 to 1).", [triangle.face])
    uv = tuple(tuple(min(max(value, 0.0), 1.0) for value in point) for point in uv)
    area = cross(*uv)
    if abs(area) < AREA_EPS:
        raise Conflict(f"{triangle.face}: a triangle has zero UV area.", [triangle.face])
    if area < 0:
        uv = uv[::-1]
    u, v = zip(*uv)
    return min(u), max(u), min(v), max(v), uv, triangle


def overlaps(first, second):
    polygon = first
    for a, b in edges(second):
        clipped = []
        for p, q in edges(polygon):
            start, end = cross(a, b, p), cross(a, b, q)
            if (start >= 0) != (end >= 0):
                fraction = start / (start - end)
                clipped.append((p[0] + fraction * (q[0] - p[0]), p[1] + fraction * (q[1] - p[1])))
            if end >= 0:
                clipped.append(q)
        if len(clipped) < 3:
            return False
        polygon = tuple(clipped)
    return sum(cross(polygon[0], p, q) for p, q in edges(polygon)) > AREA_EPS


def check_overlaps(triangles, names):
    # The analytical check also catches intersections smaller than a texel.
    active = []
    conflicts = set()
    example = ""
    for u0, u1, v0, v1, uv, triangle in sorted(triangles, key=lambda item: item[0]):
        active = [item for item in active if item[1] > u0]
        for _, _, other_v0, other_v1, other_uv, other in active:
            if (other.color_id != triangle.color_id and other_v0 < v1 and v0 < other_v1
                    and (triangle.face not in conflicts or other.face not in conflicts)
                    and overlaps(uv, other_uv)):
                conflicts.update((triangle.face, other.face))
                if not example:
                    example = (f"{triangle.face} ({names[triangle.color_id]}) and "
                               f"{other.face} ({names[other.color_id]})")
        active.append((u0, u1, v0, v1, uv, triangle))
    if conflicts:
        raise Conflict(f"UV overlap affects {len(conflicts):,} faces with different IDs. Example: {example}.",
                       sorted(conflicts))


def rasterize(triangles, labels, size):
    grid = np.zeros((size, size), dtype=np.uint32)
    covered_faces = set()
    for u0, u1, v0, v1, uv, triangle in triangles:
        color = labels[triangle.color_id]
        # Sample texel centers. Maya v grows upwards, PNG rows grow downwards.
        x0 = max(0, math.ceil(u0 * size - 0.5 - UV_EPS))
        x1 = min(size, math.floor(u1 * size - 0.5 + UV_EPS) + 1)
        y0 = max(0, math.ceil((1 - v1) * size - 0.5 - UV_EPS))
        y1 = min(size, math.floor((1 - v0) * size - 0.5 + UV_EPS) + 1)
        u = (np.arange(x0, x1) + 0.5) / size
        for start in range(y0, y1, 128):
            stop = min(start + 128, y1)
            v = 1 - (np.arange(start, stop)[:, None] + 0.5) / size
            inside = np.ones((stop - start, x1 - x0), dtype=bool)
            for a, b in edges(uv):
                inside &= cross(a, b, (u, v)) >= -AREA_EPS
            if inside.any():
                covered_faces.add(triangle.face)
                region = grid[start:stop, x0:x1]
                # Two polygons may share a boundary at a texel center.
                np.copyto(region, color, where=inside & ((region == 0) | (color < region)))
    return grid, covered_faces


def pad_labels(grid, padding):
    """Copy the closest covered texel within a Euclidean pixel radius."""
    size = grid.shape[0]
    limit = padding * padding + 1
    horizontal_distance = np.empty_like(grid, dtype=np.uint16)
    horizontal_label = np.empty_like(grid)
    x = np.arange(size)
    for row in range(0, size, 128):
        block = grid[row:row + 128]
        left = np.maximum.accumulate(np.where(block, x, -size), axis=1)
        right = np.minimum.accumulate(np.where(block, x, 2 * size)[:, ::-1], axis=1)[:, ::-1]
        left_labels = np.take_along_axis(block, left.clip(0, size - 1), axis=1)
        right_labels = np.take_along_axis(block, right.clip(0, size - 1), axis=1)
        left_dist, right_dist = x - left, right - x
        use_left = (left_dist < right_dist) | ((left_dist == right_dist) & (left_labels < right_labels))
        distance = np.where(use_left, left_dist, right_dist)
        horizontal_distance[row:row + 128] = np.minimum(distance * distance, limit)
        horizontal_label[row:row + 128] = np.where(
            distance <= padding, np.where(use_left, left_labels, right_labels), 0
        )
    best = horizontal_distance.copy()
    result = horizontal_label.copy()
    for distance in range(1, padding + 1):
        for target, source in ((slice(distance, None), slice(None, -distance)),
                               (slice(None, -distance), slice(distance, None))):
            candidate_distance = horizontal_distance[source] + distance * distance
            candidate = horizontal_label[source]
            old_distance, old_label = best[target], result[target]
            replace = (candidate_distance < old_distance) | (
                (candidate_distance == old_distance) & (candidate < old_label)
            )
            np.copyto(old_distance, candidate_distance, where=replace)
            np.copyto(old_label, candidate, where=replace)
    return result


def png_chunk(stream, kind, data):
    stream.write(struct.pack(">I", len(data)))
    stream.write(kind)
    stream.write(data)
    stream.write(struct.pack(">I", zlib.crc32(data, zlib.crc32(kind))))


def write_png(path, grid, palette):
    size = grid.shape[0]
    encoder = zlib.compressobj()
    with Path(path).open("wb") as stream:
        stream.write(b"\x89PNG\r\n\x1a\n")
        png_chunk(stream, b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
        for row in grid:
            chunk = encoder.compress(b"\x00" + palette[row].tobytes())
            if chunk:
                png_chunk(stream, b"IDAT", chunk)
        png_chunk(stream, b"IDAT", encoder.flush())
        png_chunk(stream, b"IEND", b"")


def background_rgb(colors):
    used = {color.rgb for color in colors}
    candidates = [point for point in product((0, 127, 255), repeat=3) if point not in used]
    if candidates:
        return max(candidates, key=lambda point: min(
            sum((a - b) ** 2 for a, b in zip(point, color)) for color in used
        ))
    return next(point for point in product(range(256), repeat=3) if point not in used)


def export(triangles, colors, *, faces, scene_id, material, texture_set, uv_set, resolution, padding, output):
    if resolution not in RESOLUTIONS or padding not in PADDINGS:
        raise ValueError("Invalid resolution or padding")
    label(texture_set)
    prepared, invalid = [], {}
    for triangle in triangles:
        try:
            prepared.append(prepare(triangle))
        except Conflict as error:
            invalid.setdefault(triangle.face, str(error))
    if invalid:
        examples = " ".join(list(invalid.values())[:2])
        raise Conflict(f"{len(invalid):,} faces have invalid UVs. {examples}", invalid)
    if not prepared:
        raise Conflict("No polygon UVs to bake.")
    face_ids = {triangle.face: triangle.color_id for *_, triangle in prepared}
    if len(faces) != len(face_ids) or {face.component for face in faces} != face_ids.keys():
        raise Conflict("The ID map and geometry snapshot cover different Maya faces.")
    counts = Counter(face_ids.values())
    colors = tuple(sorted((color for color in colors if color.id in counts), key=lambda color: color.id))
    names = {color.id: color.name for color in colors}
    if set(counts) != names.keys():
        raise Conflict("Some polygons use RGB values outside the scene palette.")
    check_overlaps(prepared, names)
    labels = {color.id: index for index, color in enumerate(colors, 1)}
    grid, covered = rasterize(prepared, labels, resolution)
    histogram = np.bincount(grid.ravel(), minlength=len(colors) + 1)
    invisible = {color.id: color.name for color in colors if not histogram[labels[color.id]]}
    if invisible:
        raise Conflict(f"IDs without texel coverage at {resolution}: {', '.join(invisible.values())}.",
                       sorted(face for face, color_id in face_ids.items() if color_id in invisible))
    coverage = int(grid.size - histogram[0])
    padded = pad_labels(grid, padding)
    subpixel = sorted(face_ids.keys() - covered)
    statistics = {
        "faces": len(face_ids), "triangles": len(prepared), "subpixel_faces": len(subpixel),
        "covered_texels": coverage, "padding_texels": int(np.count_nonzero(padded)) - coverage,
    }
    background = background_rgb(colors)
    palette = np.array([background, *(color.rgb for color in colors)], dtype=np.uint8)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^A-Za-z0-9_-]", "_", texture_set)[:48]
    destination = output / f"VI_ID_{slug}_{uuid.uuid4().hex[:12]}"
    staging = destination.with_name("." + destination.name)
    staging.mkdir()
    try:
        image = staging / PNG_NAME
        snapshot = staging / SURFACE_NAME
        write_png(image, padded, palette)
        surface.write(snapshot, faces)
        manifest = make_manifest(scene_id, material, texture_set, uv_set, resolution, padding,
                                 colors, counts, background, image, snapshot, statistics, subpixel)
        write_json(staging / MANIFEST_NAME, manifest)
        staging.rename(destination)
        return destination, manifest
    finally:
        if staging.exists():
            shutil.rmtree(staging)
