"""CPU-only tests. No original video, network or model files required."""

import json
import unittest
from xml.etree import ElementTree

import numpy as np

from vision import pose, preview, tracking, verify


class DetectionTests(unittest.TestCase):
    def setUp(self):
        self.window = np.zeros((9, 30, 60), np.uint8)
        self.window[:, 10:13, 15:18] = 255  # static distractor

    def test_static_rejected(self):
        self.assertEqual(tracking.motion_candidates(self.window, 4), [])

    def test_centroid_coordinates_relative_to_source(self):
        self.window[4, 13:16, 29:32] = 180
        self.window[4, 1:3, 1:3] = 255  # brighter but outside the search area
        found = tracking.motion_candidates(self.window, 4, roi=(10, 8, 55, 28))
        self.assertEqual(found, [[30.0, 14.0, 180, 180, 9]])

    def test_small_peak_filter_and_top_k(self):
        self.window[4, 10:12, 20:22] = 195
        self.window[4, 15:18, 25:28] = 240
        self.window[4, 5, 6] = 255
        self.window[4, 20:24, 0:18] = 255
        self.assertEqual(
            tracking.motion_candidates(self.window, 4, limit=1),
            [[26.0, 16.0, 240, 240, 9]],
        )

    def test_invalid_crop(self):
        with self.assertRaises(ValueError):
            tracking.motion_candidates(self.window, 4, roi=(10, 5, 64, 23))


class AnnotationTests(unittest.TestCase):
    def test_interpolate_within_one_point(self):
        np.testing.assert_allclose(
            pose.pose(63), 0.4 * pose.pose(60) + 0.6 * pose.pose(65)
        )
        with self.assertRaises(ValueError):
            pose.pose(173)

    def test_missing_positions_break_trail(self):
        dst = np.zeros((40, 90, 3), np.uint8)
        tracking.draw_trail(dst, {1: (2, 20), 2: (25, 20), 3: None, 4: (77, 20)}, 4)
        self.assertTrue(dst[20, 15].any())
        self.assertFalse(dst[:, 35:60].any())

    def test_tilt(self):
        hips = [[0, 20], [10, 20]]
        self.assertAlmostEqual(tracking.projected_tilt([[10, 10], [20, 10]], hips), 45)
        self.assertIsNone(tracking.projected_tilt(hips, hips))

    def test_export_and_figure_in_sync(self):
        rows = list(verify.records(verify.load_data()))
        saved = (verify.DATA / "frames.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual(rows, list(map(json.loads, saved)))
        self.assertEqual(sum(row["ball_xy"] is None for row in rows), 13)
        by_frame = {row["frame"]: row for row in rows}
        self.assertEqual(by_frame[194]["candidate_rank"], 2)
        svg = preview.figure(by_frame)
        ElementTree.fromstring(svg)
        self.assertEqual(
            svg, (preview.ROOT / "preview.svg").read_text(encoding="utf-8")
        )


if __name__ == "__main__":
    unittest.main()
