"""vtrack: webcam face, body and hand tracking for VRM avatars."""

from .config import FilterParams, TrackerConfig
from .frame import Frame
from .pipeline import Tracker
from .profiles import Profile

__all__ = ["FilterParams", "Frame", "Profile", "Tracker", "TrackerConfig"]
__version__ = "0.1.0"
