"""Rebuild the README figure with python -m vision.preview (standard library only)."""

import json
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent
BG, WHITE, MUTED = "#081527", "#F5FAFF", "#B3C7DE"
MINT, GOLD, RULE = "#55E9D1", "#FFD365", "#263D56"


def figure(rows):
    parts = [
        (
            '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="474" '
            'viewBox="0 0 1200 474" role="img" aria-labelledby="title desc">'
        ),
        '<title id="title">Two rallies from a fixed camera</title>',
        (
            '<desc id="desc">Image-plane ball centers, two annotated torso angles '
            "relative to vertical, and the horizontal distance between shoe centers "
            "in pixels. All are annotation examples.</desc>"
        ),
        f'<rect width="1200" height="474" rx="20" fill="{BG}"/>',
        (
            '<g font-family="Arial, Helvetica, sans-serif" stroke-linecap="round" '
            'stroke-linejoin="round">'
        ),
    ]

    def text(x, y, words, color=WHITE, size=20, anchor="start", bold=False):
        parts.append(
            f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" '
            f'font-weight="{700 if bold else 400}" fill="{color}">'
            f"{escape(str(words))}</text>"
        )

    def line(points, color=RULE, width=2, dashed=False, fill="none"):
        coords = " ".join(f"{x:.2f},{y:.2f}" for x, y in points)
        dashes = ' stroke-dasharray="5 6"' if dashed else ""
        parts.append(
            f'<polyline points="{coords}" fill="{fill}" stroke="{color}" '
            f'stroke-width="{width}"{dashes}/>'
        )

    def dot(pos, color, r=5, border=BG, width=2):
        x, y = pos
        parts.append(
            f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="{color}" '
            f'stroke="{border}" stroke-width="{width}"/>'
        )

    def label(x, y, s, color=WHITE, size=20):
        text(x, y, s, color, size, "middle", True)

    # Header and section labels
    line([(36, 48), (50, 30)], GOLD, 7)
    line([(50, 48), (64, 30)], GOLD, 7)
    dot((79, 30), MINT, 5)
    text(98, 49, "Pingpong AI", size=30, bold=True)
    text(1164, 47, f"2 rallies   /   {len(rows)} frames   /   30 fps", MUTED, 22, "end")
    line([(36, 77), (1164, 77)])
    for x in (406, 794):
        line([(x, 112), (x, 439)])
    for x, n, title, note in (
        (36, "01", "Ball path", "Semi-automatic selection"),
        (436, "02", "Torso tilt", "Manual keyframes"),
        (824, "03", "Shoe gap", "Manual estimates"),
    ):
        text(x, 134, n, MINT, 22, bold=True)
        text(x + 46, 134, title, size=28, bold=True)
        text(x, 167, note, MUTED)

    # Keep the same x/y scale. Do not project airborne samples onto the table.
    centers = {i: rows[i]["ball_xy"] for i in range(75, 106)}
    xs, ys = zip(*centers.values())
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    scale = min(302 / (max(xs) - min(xs)), 122 / (max(ys) - min(ys)))
    ball = {
        i: (208 + (x - cx) * scale, 284 + (y - cy) * scale)
        for i, (x, y) in centers.items()
    }
    for y in (226, 264, 302, 340):
        line([(48, y), (368, y)], RULE, 1)
    for start, end, color in [(75, 94, MINT), (94, 105, GOLD)]:
        line([ball[j] for j in range(start, end + 1)], color, 3)
        for j in range(start + 1, end):
            dot(ball[j], color, 3.8, BG, 1)
    for n, delta, c in [(75, -18, MINT), (94, 36, GOLD), (105, -18, GOLD)]:
        x, y = ball[n]
        dot((x, y), BG, 7, c, 4)
        label(x, round(y) + delta, f"F{n}", c)
    label(208, 432, "2D image coordinates", MUTED)

    # Both rigs share a scale and a common vertical origin.
    for frame, xmid, color in [(105, 512, GOLD), (114, 689, MINT)]:
        row = rows[frame]
        joints = row["joints"]
        center = (joints[6][0] + joints[7][0]) / 2
        pts = [(xmid + (x - center) * 1.44, 235 + (y - 528) * 1.44) for x, y in joints]

        def midpoint(i, j, pts=pts):
            return tuple((a + b) / 2 for a, b in zip(pts[i], pts[j]))

        shoulder, hip = midpoint(0, 1), midpoint(2, 3)
        line([pts[i] for i in [0, 1, 3, 2, 0]], color, 3, fill=RULE)
        line([pts[i] for i in [6, 4, 2, 3, 5, 7]], color, 4)
        for i in (0, 1):
            line([pts[i], pts[8 + i]], color, 3)
        for pt in pts:
            dot(pt, color)
        line([(hip[0], 227), hip], MUTED, 2, True)
        line([shoulder, hip], WHITE, 3)
        label(xmid, 215, f"{round(row['tilt_deg_2d'])}°", color, 30)
        label(xmid, 432, f"F{frame}", MUTED)

    # Horizontal separation in source pixels, starting from a true zero.
    def screen(f):
        return (865 + (f - 215) * 10.6, 378 - rows[f]["horizontal_gap_px"] * 1.60)

    for value in (0, 45, 90):
        y = 378 - value * 1.60
        text(852, round(y) + 7, value, MUTED, anchor="end")
        line([(865, y), (1155, y)], RULE, 1.5)
    line([screen(f) for f in range(215, 243)], MINT, 4)
    for f in (215, 236, 242):
        x, y = screen(f)
        c = GOLD if f == 236 else MINT
        line([(x, y), (x, 383)], c, 1.5, True)
        dot((x, y), c, 7)
        if f != 215:
            label(
                round(x) - 12, round(y) - 20, str(rows[f]["horizontal_gap_px"]), c, 24
            )
        label(round(x) - 10, 432, f"F{f}", MUTED)
    text(868, 212, "Horizontal pixels", MUTED)
    parts.append("</g></svg>")
    return "\n".join(parts) + "\n"


if __name__ == "__main__":
    data = (ROOT / "data/frames.jsonl").read_text(encoding="utf-8")
    by_frame = {row["frame"]: row for row in map(json.loads, data.splitlines())}
    (ROOT / "preview.svg").write_bytes(figure(by_frame).encode("utf-8"))
