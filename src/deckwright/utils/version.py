"""Which deckwright is running."""

from __future__ import annotations

from importlib import metadata


def installed_version() -> str:
    """The version of the installed distribution, or a marker for an uninstalled tree."""
    try:
        return metadata.version("deckwright")
    except metadata.PackageNotFoundError:
        return "0.0.0.dev0"
