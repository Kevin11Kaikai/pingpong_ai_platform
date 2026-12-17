"""Optional reproduction of the original two points, including manual windows.

This module deliberately contains sample-specific choices. Do not import these
windows or saved tracks into a blind detector evaluation.
"""

from hashlib import file_digest

import cv2
import numpy as np

from .tracking import motion_candidates

ORIGINAL_SHA256 = "15052d7051113da0eb01a93c8430b7507460fcf4b77cee9482adf3cbd6109110"


def first_candidates(frames):
    """Return ranked (x, y, score) peaks on the original 126-frame first point."""
    x0, y0 = 180, 414
    gray = frames[:, y0:585, x0:440].min(axis=3).astype(np.float32)

    def smooth(sigma):
        return np.stack([cv2.GaussianBlur(img, (0, 0), sigma) for img in gray])

    small = smooth(0.68)
    spatial = small - smooth(3.0)
    # Circular indexing is preserved only for exact replay of the original detector.
    neighbors = [np.roll(small, k, axis=0) for k in (1, -1, 2, -2, 3, -3)]
    temporal = small - np.median(neighbors, axis=0)
    scores = 0.45 * spatial + 0.55 * temporal - 0.2 * np.abs(spatial - temporal)
    result = {}
    for frame, score in enumerate(scores):
        maxima = cv2.dilate(score, np.ones((7, 7), np.uint8))
        y, x = np.where((score > 6) & (score >= maxima))
        candidates = []
        for i in np.argsort(-score[y, x])[:40]:
            u, v = x[i], y[i]
            if not (4 < u < 254 and 4 < v < 164):
                continue
            weights = np.maximum(
                score[v - 2 : v + 3, u - 2 : u + 3] - score[v, u] * 0.15, 0
            )
            dv, du = ((np.indices((5, 5)) - 2) * weights).sum(
                axis=(1, 2)
            ) / weights.sum()
            candidates.append(
                [
                    round(float(u + x0 + du), 1),
                    round(float(v + y0 + dv), 1),
                    int(np.round(score[v, u])),
                ]
            )
        result[frame] = candidates
    return result


def first_track(frames, candidates):
    """Replay the manually constrained search and explicit corrections."""
    raw = frames.min(axis=3).astype(float)
    selected = {111: [318.8, 542.8]}
    overrides = {
        9: (250, 463, 265, 482),
        39: (354, 531, 359, 539),
        40: (359, 534, 363, 541),
        70: (374, 532, 380, 540),
        94: (304, 535, 312, 546),
        110: (322, 528, 330, 540),
    }

    def center(weights, x0, y0):
        if weights.sum() == 0:
            raise ValueError("No mass in annotated region")
        y, x = np.sum(np.indices(weights.shape) * weights, axis=(1, 2)) / weights.sum()
        return [round(float(x + x0), 1), round(float(y + y0), 1)]

    for i in range(126):
        if i in (24, 59, 60, 111):
            continue
        if 10 <= i <= 14:
            patch = raw[:, 470:475, 253:260]
            selected[i] = center(
                np.maximum(patch[i] - np.median(patch[3:8], axis=0) - 4, 0), 253, 470
            )
        elif i >= 112:
            selected[i] = center(
                np.maximum(raw[i, 541:549, 313:325] - 125, 0), 313, 541
            )
        else:
            if i < 24:
                bounds = (248, 455, 270, 550)
            elif i < 59:
                bounds = (254 if i <= 27 else 287, 505, 383, 555)
            else:
                bounds = (304, 510, 400, 553)
            x0, y0, x1, y1 = overrides.get(i, bounds)
            matches = [
                p[:2] for p in candidates[i] if x0 < p[0] < x1 and y0 < p[1] < y1
            ]
            if not matches:
                raise ValueError(f"No candidate in original ROI at frame {i}")
            selected[i] = matches[0]
    return selected


def second_candidates(frames):
    """F190–254. F255 supports background estimation only."""
    gray = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in frames]
    result = {}
    for i in range(190, 255):
        if i < 216:
            roi = (254, 439, 300, 560)
        elif i < 237:
            roi = (261, 504, 348, 560)
        elif i < 244:
            roi = (256, 501, 342, 560)
        else:
            roi = (137, 518, 267, 664)
        result[i] = motion_candidates(gray, i - 190, roi)
    return result


def check_video(path, data):
    with path.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != ORIGINAL_SHA256:
            raise ValueError(
                "Expected the original 512x910 recording, not an edited replay"
            )
    cap = cv2.VideoCapture(str(path))

    def read(i):
        ok, img = cap.read()
        if not ok:
            raise ValueError(f"Failed decoding frame {i}")
        return img

    try:
        frames = np.stack([read(i) for i in range(126)])
        a = first_candidates(frames)
        if a != data[3]:
            raise ValueError("First point candidate lists differ")
        if first_track(frames, a) != data[0]:
            raise ValueError("First point selections differ")
        cap.set(cv2.CAP_PROP_POS_FRAMES, 190)
        b = second_candidates([read(i) for i in range(190, 256)])
        if b != data[4]:
            raise ValueError("Second point candidate lists differ")
    finally:
        cap.release()
    print("Reproduced both candidate lists and the first point's assisted selections.")
