"""VI Mesh Stamp. Importing the package has no Maya side effects."""


def show(presets=None):
    """Show the palette for a sequence of geometry.Preset records."""
    if presets is None:
        raise RuntimeError("P01 library unavailable. See FRIDAY_HANDOFF.md.")
    from .panel import open_panel

    return open_panel(tuple(presets))
