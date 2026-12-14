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


def run(items, threshold=60):
    return sessions.compute({"sessions": [{"start": s, "duration": d} for s, d in items],
                             "gap_threshold_s": threshold})


class SessionTests(unittest.TestCase):
    def test_merges_touching_and_overlapping_then_lists_gaps(self):
        result = run([(500, 100), (0, 100), (100, 50), (120, 10), (200, 100)], threshold=100)
        self.assertEqual(set(result), {"schema_version", "span_s", "gaps", "gap_s", "longest_gap_s",
                                       "uptime_pct", "sufficient"})
        self.assertEqual(result["gaps"], [{"start": 300, "end": 500, "seconds": 200}])
        self.assertEqual((result["span_s"], result["gap_s"], result["longest_gap_s"]), (600, 200, 200))
        self.assertEqual(result["uptime_pct"], round(100 * (1 - 200 / 600), 4))

    def test_only_gaps_strictly_above_threshold_count_as_downtime(self):
        result = run([(0, 100), (159, 41), (260, 40), (361, 39)], threshold=60)
        self.assertEqual(result["gaps"], [{"start": 300, "end": 361, "seconds": 61}])
        self.assertEqual(result["gap_s"], 61)

    def test_insufficient_data(self):
        for items in ([], [(10, 0)]):
            with self.subTest(items=items):
                result = run(items)
                self.assertEqual((result["sufficient"], result["uptime_pct"], result["gaps"]), (False, None, []))

    def test_exclusion_covers_a_whole_gap(self):
        raw = run([(0, 100), (200, 100)])
        result = sessions.compute({"sessions": [{"start": 0, "duration": 100}, {"start": 200, "duration": 100}],
                                   "gap_threshold_s": 60, "exclusions": [{"start": 100, "end": 200}]})
        adjusted = result.pop("device_only")
        self.assertEqual(result, raw)
        self.assertEqual(adjusted, {"span_s": 200, "gaps": [], "gap_s": 0, "longest_gap_s": 0,
                                    "uptime_pct": 100, "sufficient": True})

    def test_overlapping_exclusions_split_a_gap(self):
        data = {"sessions": [{"start": 0, "duration": 100}, {"start": 300, "duration": 100}],
                "gap_threshold_s": 60,
                "exclusions": [{"start": 180, "end": 250}, {"start": 150, "end": 200}]}
        adjusted = sessions.compute(data)["device_only"]
        self.assertEqual(adjusted, {"span_s": 300, "gap_s": 100, "longest_gap_s": 50,
                                    "uptime_pct": 66.6667, "sufficient": True,
                                    "gaps": [{"start": 100, "end": 150, "seconds": 50},
                                             {"start": 250, "end": 300, "seconds": 50}]})

    def test_exclusion_outside_observed_span(self):
        data = {"sessions": [{"start": 0, "duration": 80}], "gap_threshold_s": 60,
                "exclusions": [{"start": -80, "end": 0}]}
        self.assertEqual(sessions.compute(data)["device_only"]["span_s"], 80)

    def test_exclusion_covers_the_entire_observed_span(self):
        data = {"sessions": [{"start": 0, "duration": 80}], "gap_threshold_s": 60,
                "exclusions": [{"start": -10, "end": 90}]}
        self.assertEqual(sessions.compute(data)["device_only"],
                         {"span_s": 0, "gaps": [], "gap_s": 0, "longest_gap_s": 0,
                          "uptime_pct": None, "sufficient": False})

    def test_invalid_exclusions_exit_2_with_stderr(self):
        for exclusions in ("null", "[null]", '[{"start": 1}]', '[{"start": true, "end": 2}]',
                           '[{"start": 2, "end": 1}]', '[{"start": 0, "end": 1e999}]'):
            with self.subTest(exclusions=exclusions):
                data = '{"sessions": [], "gap_threshold_s": 0, "exclusions": ' + exclusions + '}'
                done = subprocess.run([sys.executable, str(SCRIPT)], input=data, capture_output=True,
                                      text=True, check=False)
                self.assertEqual((done.returncode, done.stdout), (2, ""))
                self.assertIn("exclusion", done.stderr)

    def test_invalid_input_exits_2_with_stderr(self):
        for bad in ('{"sessions": [], "gap_threshold_s": -1}', '{"sessions": [{"start": 1}], "gap_threshold_s": 1}',
                    '{"sessions": {}, "gap_threshold_s": 1}', "[]", "not json"):
            with self.subTest(bad=bad):
                done = subprocess.run([sys.executable, str(SCRIPT)], input=bad, capture_output=True, text=True, check=False)
                self.assertEqual(done.returncode, 2)
                self.assertEqual(done.stdout, "")
                self.assertIn("sessions.py:", done.stderr)

    def test_nonfinite_input_exits_2_with_stderr(self):
        for literal in ("NaN", "Infinity", "-Infinity", "1e999"):
            with self.subTest(literal=literal):
                data = '{"sessions": [], "gap_threshold_s": ' + literal + '}'
                done = subprocess.run([sys.executable, str(SCRIPT)], input=data, capture_output=True, text=True, check=False)
                self.assertEqual((done.returncode, done.stdout), (2, ""))
                self.assertIn("finite", done.stderr)

    def test_cli_prints_json(self):
        data = json.dumps({"sessions": [{"start": 0, "duration": 10}], "gap_threshold_s": 5})
        done = subprocess.run([sys.executable, str(SCRIPT)], input=data, capture_output=True, text=True, check=False)
        self.assertEqual((done.returncode, json.loads(done.stdout)["schema_version"]), (0, 1))


if __name__ == "__main__":
    unittest.main()
