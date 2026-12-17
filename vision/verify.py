"""Audit the source of each annotation. --video recomputes candidates on the original clip."""

import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np

from . import pose, tracking
from .replay import check_video

BASE = Path(__file__).resolve().parent
DATA = BASE / "data"


def get(path):
    return {int(i): p for i, p in json.loads(path.read_text(encoding="utf-8")).items()}


def native(xy):
    return np.round(np.asarray(xy) / 2 + [152, 446], 3).tolist()


def load_data():
    return [
        get(DATA / (x + ".json"))
        for x in ("firstball", "secondball", "shoes", "candidates1", "candidates2")
    ]


def records(d):
    first, second, feet, a, b = d
    for i in [*range(126), *range(190, 255)]:
        ball = (first if i < 126 else second).get(i)
        opts = (a if i < 126 else b)[i]
        rank = next((k for k, p in enumerate(opts, 1) if p[:2] == ball), None)
        if ball is None:
            method = "unmarked"
        elif i == 111:
            method = "fixed_manual"
        elif 10 <= i <= 14 or 112 <= i <= 125:
            method = "local_centroid_in_manual_roi"
        elif i < 126:
            method = "ranked_with_manual_roi"
        else:
            method = "manually_selected_candidate"
        row = {
            "frame": i,
            "t_s": round(i / 30, 6),
            "point": 1 if i < 126 else 2,
            "ball_xy": ball,
            "ball_source": method,
            "candidate_rank": rank,
        }
        if i in feet:
            row.update(
                shoe_centers=feet[i],
                shoe_source="manual_estimate_or_hold",
                horizontal_gap_px=abs(feet[i][0] - feet[i][2]),
            )
        if 60 <= i <= 120 or 226 <= i <= 248:
            joints = native(pose.pose(i))
            row.update(
                joints=joints,
                joint_source="manual_key" if i in pose.data else "linear_interp",
            )
            if i in (105, 114):
                row["tilt_deg_2d"] = round(
                    tracking.projected_tilt(joints[:2], joints[2:4]), 2
                )
        if i in pose.wrist:
            row["manual_wrist"] = native(pose.wrist[i])
        if i in pose.racket:
            row["manual_racket"] = native(pose.racket[i])
        yield row


def insist(cond, msg):
    if not cond:
        raise ValueError(msg)


def verify_data(data, rows):
    insist(len(rows) == 191, "frame windows")
    for k, expected in [(1, [123, 103, 96]), (2, [55, 55, 38])]:
        part = [a for a in rows if a["point"] == k]
        counts = [
            sum(p["ball_xy"] is not None for p in part),
            sum(p["candidate_rank"] is not None for p in part),
            sum(p["candidate_rank"] == 1 for p in part),
        ]
        print("Point", k, "[marked, from main candidates, top 1]", counts)
        insist(counts == expected, "point totals")
    print("By source:", dict(Counter(r["ball_source"] for r in rows)))
    insist(len(data[2]) == 65 and len(pose.data) == 37, "shoes or joints")
    insist(
        [round(r["tilt_deg_2d"]) for r in rows if "tilt_deg_2d" in r] == [21, 15],
        "angles",
    )
    insist(
        [r["horizontal_gap_px"] for r in rows if r["frame"] in (236, 242)] == [45, 88],
        "shoe gap",
    )
    image = np.zeros((20, 40, 3), np.uint8)
    tracking.draw_trail(image, {1: (1, 10), 3: (35, 10)}, 3)
    insist(image[:, 15:21].sum() == 0, "trail crosses an unmarked frame")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--video", type=Path)
    ap.add_argument("--export", type=Path)
    args = ap.parse_args()
    d = load_data()
    rows = list(records(d))
    verify_data(d, rows)
    if args.video:
        check_video(args.video, d)
    if args.export:
        if args.export.exists():
            raise FileExistsError("Choose a new export path")
        args.export.write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
            encoding="utf-8",
        )
    else:
        insist(
            [json.loads(s) for s in (DATA / "frames.jsonl").read_text().splitlines()]
            == rows,
            "export differs",
        )
    print("PASS: provenance and arithmetic, not tracker accuracy.")


if __name__ == "__main__":
    main()
