"""
GhostTab Utility Functions
"""

from datetime import datetime, timezone


def epoch_ms() -> int:
    """Current time as Unix epoch milliseconds"""
    return int(datetime.now(timezone.utc).timestamp() * 1000)


def ms_to_human(ms: int) -> str:
    """Convert milliseconds to human-readable duration"""
    seconds = ms // 1000
    if seconds < 60:
        return f"{seconds}s"
    if seconds < 3600:
        return f"{seconds // 60}m {seconds % 60}s"
    hours = seconds // 3600
    mins  = (seconds % 3600) // 60
    return f"{hours}h {mins}m"


def safe_divide(a: float, b: float, default: float = 0.0) -> float:
    return a / b if b != 0 else default
