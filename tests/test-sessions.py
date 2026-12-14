#!/usr/bin/env python3
"""Offline tests for the session SLO helper."""
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/unifi-network/scripts/sessions.py"
SPEC = importlib.util.spec_from_file_location("sessions", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
sessions = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(sessions)


def run(items, threshold=60, **extra):
    return sessions.compute({"sessions": [{"start": s, "duration": d} for s, d in items],
                             "gap_threshold_s": threshold, **extra})


class SessionTests(unittest.TestCase):
    def test_merges_touching_and_overlapping_then_lists_gaps(self):
        result = run([(500, 100), (0, 100), (100, 50), (120, 10), (200, 100)], threshold=100)
        self.assertEqual(result["merged_sessions"], 3)
        self.assertEqual(result["gaps"], [{"start": 300, "end": 500, "seconds": 200}])
        self.assertEqual((result["span_s"], result["gap_s"], result["longest_gap_s"]), (600, 200, 200))
        self.assertEqual(result["uptime_pct"], round(100 * (1 - 200 / 600), 4))

    def test_threshold_is_inclusive_and_small_gaps_count_as_up(self):
        result = run([(0, 100), (150, 50), (260, 40)], threshold=60)
        self.assertEqual([gap["seconds"] for gap in result["gaps"]], [60])
        self.assertEqual(result["gap_s"], 60)

    def test_window_clips_sessions(self):
        result = run([(0, 100), (900, 200), (2000, 10)], window={"start": 50, "end": 1000})
        self.assertEqual((result["observed_start"], result["observed_end"], result["merged_sessions"]), (50, 1000, 2))
        self.assertEqual(result["gaps"], [{"start": 100, "end": 900, "seconds": 800}])

    def test_insufficient_data(self):
        for items in ([], [(10, 0)]):
            with self.subTest(items=items):
                result = run(items)
                self.assertEqual((result["sufficient"], result["uptime_pct"], result["gaps"]), (False, None, []))

    def test_invalid_input_exits_2_with_stderr(self):
        for bad in ('{"sessions": [], "gap_threshold_s": -1}', '{"sessions": [{"start": 1}], "gap_threshold_s": 1}',
                    '{"sessions": {}, "gap_threshold_s": 1}', "[]", "not json"):
            with self.subTest(bad=bad):
                done = subprocess.run([sys.executable, str(SCRIPT)], input=bad, capture_output=True, text=True, check=False)
                self.assertEqual(done.returncode, 2)
                self.assertEqual(done.stdout, "")
                self.assertIn("sessions.py:", done.stderr)

    def test_cli_prints_json(self):
        data = json.dumps({"sessions": [{"start": 0, "duration": 10}], "gap_threshold_s": 5})
        done = subprocess.run([sys.executable, str(SCRIPT)], input=data, capture_output=True, text=True, check=False)
        self.assertEqual((done.returncode, json.loads(done.stdout)["schema_version"]), (0, 1))


if __name__ == "__main__":
    unittest.main()
