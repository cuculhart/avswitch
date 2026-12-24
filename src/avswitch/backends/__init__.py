"""Display backend abstraction (X11 / xrandr)."""
from .base import DisplayBackend, Monitor, Mode  # noqa: F401
from .xrandr import XrandrBackend  # noqa: F401
