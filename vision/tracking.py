"""Small portable functions extracted for reuse. No frame IDs or PITT coordinates."""

import math

import cv2
import numpy as np


def motion_candidates(
    gray_frames,
    i,
    roi=None,
    radius=4,
    threshold=22,
    min_gray=92,
    max_w=12,
    max_h=11,
    min_area=2,
    limit=4,
):
    """One frame of ranked blobs, not a track. Pass a short stack of gray uint8 frames.
    Index i is relative to that stack. roi is (x0,y0,x1,y1) in original pixels.
    Positive radius uses future frames when available, as in V2's second point.
    Defaults reflect the sample's ball size, NOT calibrated to new footage.
    """
    if not 0 <= i < len(gray_frames) or radius < 1:
        raise ValueError("Invalid index/window")
    h, w = gray_frames[i].shape
    x0, y0, x1, y1 = roi if roi is not None else (0, 0, w, h)
    if not (0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h):
        raise ValueError("Invalid ROI")
    a = gray_frames[i][y0:y1, x0:x1]
    window = gray_frames[max(i - radius, 0) : min(i + radius + 1, len(gray_frames))]
    background = np.median([v[y0:y1, x0:x1] for v in window], axis=0)
    diff = a.astype(np.float64) - background
    mask = ((diff > threshold) & (a > min_gray)).astype("uint8")
    n, lab, stats, centers = cv2.connectedComponentsWithStats(mask, connectivity=8)
    ranked = []
    for j in range(1, n):
        x, y, bw, bh, area = stats[j]
        if bw > max_w or bh > max_h or area < min_area:
            continue
        patch = np.s_[y : y + bh, x : x + bw]
        within = lab[patch] == j
        score = diff[patch][within].max()
        xy = np.round(centers[j] + [x0, y0], 1).tolist()
        ranked.append(
            (score, [*xy, int(score), int(a[patch][within].max()), int(area)])
        )
    return [row for score, row in sorted(ranked, reverse=True)[:limit]]


def projected_tilt(shoulders, hips):
    """Unsigned angle in image coordinates (y down); not a 3D body angle."""
    dx, dy = np.mean(shoulders, 0) - np.mean(hips, 0)
    if math.hypot(dx, dy) < 1e-6:
        return None
    return abs(math.degrees(math.atan2(dx, -dy)))


def draw_trail(image, by_frame, frame, history=12, color=(81, 221, 255), radius=6):
    """Draw in-place on BGR image. Keys are integer frame IDs. Gap means pen up."""
    last = None
    for i in range(frame - history, frame + 1):
        p = by_frame.get(i)
        if p is None:
            last = None
            continue
        p = tuple(round(float(z)) for z in p)
        if last is not None:
            cv2.line(image, last, p, color, 1, cv2.LINE_AA)
        if i == frame:
            cv2.circle(image, p, radius, color, 1, cv2.LINE_AA)
        last = p
    return image
