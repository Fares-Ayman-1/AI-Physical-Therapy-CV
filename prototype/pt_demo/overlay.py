"""Everything drawn on the video: skeleton, angle, rep counter, progress bar, feedback banner."""
import cv2
import numpy as np

from .landmarks import SKELETON, idx

FONT = cv2.FONT_HERSHEY_SIMPLEX
WHITE = (255, 255, 255)
GREY = (190, 190, 190)
GREEN = (90, 200, 90)
RED = (70, 70, 235)
ORANGE = (40, 160, 245)
NAVY = (100, 56, 31)
BANNER = {"error": (40, 40, 200), "good": (60, 150, 60), "info": (100, 56, 31)}


def _pt(p):
    return int(round(p[0])), int(round(p[1]))


def put(img, text, org, scale=0.6, color=WHITE, thick=1):
    """Text with a dark drop shadow so it is readable on any background.
    (Same thickness for both layers: newer OpenCV versions draw thicker text with wider letters.)"""
    x, y = org
    cv2.putText(img, text, (x + 2, y + 2), FONT, scale, (0, 0, 0), thick, cv2.LINE_AA)
    cv2.putText(img, text, (x, y), FONT, scale, color, thick, cv2.LINE_AA)


def shade(img, x1, y1, x2, y2, color=(25, 25, 25), alpha=0.6):
    h, w = img.shape[:2]
    x1, x2 = max(0, x1), min(w, x2)
    y1, y2 = max(0, y1), min(h, y2)
    if x2 <= x1 or y2 <= y1:
        return
    roi = img[y1:y2, x1:x2]
    cv2.addWeighted(np.full_like(roi, color), alpha, roi, 1 - alpha, 0, roi)


def draw_skeleton(img, xy, vis, chain, ok):
    for a, b in SKELETON:
        if vis[a] > 0.5 and vis[b] > 0.5:
            cv2.line(img, _pt(xy[a]), _pt(xy[b]), GREY, 2, cv2.LINE_AA)
    color = GREEN if ok else RED
    for a, b in zip(chain, chain[1:]):
        cv2.line(img, _pt(xy[a]), _pt(xy[b]), color, 5, cv2.LINE_AA)
    for i in chain:
        cv2.circle(img, _pt(xy[i]), 8, color, -1, cv2.LINE_AA)
        cv2.circle(img, _pt(xy[i]), 8, WHITE, 1, cv2.LINE_AA)


def render(img, ex, res, session, feedback, fps, voice_on, mirror):
    """Draw the whole user interface on `img` (already mirrored if `mirror`)."""
    h, w = img.shape[:2]
    s = max(0.5, min(w, 1280) / 1280 * 1.0 + 0.15)  # text scale that suits 640px and 1280px wide video

    if res.xy is not None and res.visible:
        xy = res.xy.copy()
        if mirror:
            xy[:, 0] = w - 1 - xy[:, 0]
        chain = [idx(j, res.side) for j in ex.angle_points]
        draw_skeleton(img, xy, res.vis, chain, ok=not res.live_errors)
        if res.angle is not None:
            jx, jy = _pt(xy[chain[1]])
            put(img, f"{res.angle:.0f} deg", (jx + 14, jy - 14), 0.75 * s, WHITE, 2)

    # ---- top-left panel ----
    shade(img, 0, 0, int(330 * s), int(128 * s))
    y = int(28 * s)
    put(img, ex.name, (12, y), 0.75 * s, WHITE, 2)
    put(img, f"Reps: {res.count}    Correct: {session.correct_count}", (12, y + int(30 * s)), 0.65 * s, GREEN, 2)
    angle_txt = "--" if res.angle is None else f"{res.angle:.0f}"
    put(img, f"{ex.angle_label} angle: {angle_txt}   target: {ex.target_angle:.0f}",
        (12, y + int(58 * s)), 0.55 * s)
    if session.reps:
        last = session.reps[-1]
        note = "OK" if last.correct else ", ".join(e.replace("_", " ") for e in last.errors)
        put(img, f"Last rep: {last.score:.0f}/100  {note}", (12, y + int(86 * s)), 0.5 * s,
            GREEN if last.correct else ORANGE)

    # ---- top-right status ----
    status = f"{fps:4.1f} FPS | side: {res.side} | voice: {'on' if voice_on else 'off'}"
    (tw, _), _ = cv2.getTextSize(status, FONT, 0.5 * s, 1)
    put(img, status, (w - tw - 12, int(24 * s)), 0.5 * s, GREY)

    # ---- progress bar toward the target angle (right edge) ----
    bx1, bx2 = w - int(44 * s), w - int(20 * s)
    by1, by2 = int(60 * s), h - int(90 * s)
    shade(img, bx1, by1, bx2, by2, alpha=0.5)
    frac = 0.0 if res.angle is None else float(np.clip(ex.progress(res.angle), 0, 1.15))
    full = by2 - by1
    fill_top = by2 - int(full * frac / 1.15)
    cv2.rectangle(img, (bx1, fill_top), (bx2, by2), GREEN if frac >= 0.93 else ORANGE, -1)
    ty = by2 - int(full * 1.0 / 1.15)
    cv2.line(img, (bx1 - 6, ty), (bx2 + 6, ty), WHITE, 2)
    put(img, "target", (bx1 - int(62 * s), ty + 5), 0.45 * s)

    # ---- feedback banner (bottom) ----
    text, kind = feedback
    if text:
        bh = int(52 * s)
        shade(img, 0, h - bh, w, h, BANNER.get(kind, BANNER["info"]), alpha=0.85)
        (tw, th), _ = cv2.getTextSize(text, FONT, 0.85 * s, 2)
        put(img, text, ((w - tw) // 2, h - (bh - th) // 2), 0.85 * s, WHITE, 2)
    else:
        put(img, "q quit   r reset   v voice   space pause", (12, h - 14), 0.45 * s, GREY)
    return img
