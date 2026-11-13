"""Narrow require interface for the existing P04 process_tree module."""
def require(condition, message):
    if not condition:
        raise RuntimeError(message)
