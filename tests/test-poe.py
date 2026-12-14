#!/usr/bin/env python3
"""Offline tests for the PoE calculator."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/unifi-network-upgrade/scripts/poe.py"


def run(data):
    return subprocess.run([sys.executable, str(SCRIPT)], input=data, capture_output=True, text=True, check=False)


class PoeTests(unittest.TestCase):
    def test_fit_shortfall_and_exact_decimal_boundary(self):
        for budget, loads, peak, available, remaining, fits in (
            (60, [10, 15], 20, 35, 15, True),
            (10, [], 11, 10, -1, False),
            (0.3, [0.1], 0.2, 0.2, 0, True),
        ):
            with self.subTest(budget=budget, loads=loads, peak=peak):
                result = run(json.dumps({"budget_w": budget, "retained_loads_w": loads,
                                         "replacement_peak_w": peak}))
                self.assertEqual((result.returncode, result.stderr), (0, ""))
                self.assertEqual(json.loads(result.stdout),
                                 {"available_w": available, "remaining_w": remaining, "fits": fits})

    def test_invalid_input_exits_2_with_stderr(self):
        for data in (
            "not json",
            "[]",
            '{"budget_w": 20, "retained_loads_w": {}, "replacement_peak_w": 0}',
            '{"budget_w": 20, "retained_loads_w": [-1], "replacement_peak_w": 0}',
            '{"budget_w": true, "retained_loads_w": [], "replacement_peak_w": 0}',
            '{"budget_w": 20, "retained_loads_w": [], "replacement_peak_w": NaN}',
            '{"budget_w": 1e999, "retained_loads_w": [], "replacement_peak_w": 0}',
            '{"budget_w": 20, "retained_loads_w": []}',
        ):
            with self.subTest(data=data):
                result = run(data)
                self.assertEqual((result.returncode, result.stdout), (2, ""))
                self.assertIn("poe.py:", result.stderr)


if __name__ == "__main__":
    unittest.main()
