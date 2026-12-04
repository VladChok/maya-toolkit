"""VI Mesh Stamp for Maya 2026.3. Import has no Maya side effects."""

from .library import LIBRARY, presets, tri_count

__all__ = ["LIBRARY", "presets", "show", "tri_count"]


def show():
    """Open the artist palette with the twelve original P01 presets."""
    from .panel import open_panel

    return open_panel(presets())
