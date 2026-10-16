"""Angles and simple body measurements in image (pixel) coordinates."""
import numpy as np

from .landmarks import idx


def joint_angle(a, b, c) -> float:
    """Angle at point b (degrees) between the arrows b->a and b->c."""
    ba = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    bc = np.asarray(c, dtype=float) - np.asarray(b, dtype=float)
    denom = np.linalg.norm(ba) * np.linalg.norm(bc)
    if denom < 1e-6:
        return float("nan")
    cos = np.dot(ba, bc) / denom
    return float(np.degrees(np.arccos(np.clip(cos, -1.0, 1.0))))


def tilt_from_vertical(bottom, top) -> float:
    """Angle (degrees) between the line bottom->top and straight up in the image. 0 = perfectly upright."""
    v = np.asarray(top, dtype=float) - np.asarray(bottom, dtype=float)
    norm = np.linalg.norm(v)
    if norm < 1e-6:
        return float("nan")
    cos = np.dot(v, (0.0, -1.0)) / norm  # image y grows downward, so "up" is (0, -1)
    return float(np.degrees(np.arccos(np.clip(cos, -1.0, 1.0))))


def trunk_tilt(xy, side: str) -> float:
    """How far the trunk (hip -> shoulder on the visible side) leans away from vertical, in degrees."""
    return tilt_from_vertical(xy[idx("hip", side)], xy[idx("shoulder", side)])
