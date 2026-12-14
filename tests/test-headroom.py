#!/usr/bin/env python3
"""Offline tests for the upgrade headroom calculator."""
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/unifi-network-upgrade/scripts/headroom.py"
SPEC = importlib.util.spec_from_file_location("headroom", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
headroom = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(headroom)

PATH = {"hops": [
    {"name": "client", "rate_mbps": 866, "wireless": True, "proposed_mbps": 1201},
    {"name": "switch port", "rate_mbps": 1000, "wireless": False},
    {"name": "mesh", "rate_mbps": 400, "wireless": True},
]}


class HeadroomTests(unittest.TestCase):
    def test_fixed_factors_and_limiting_hop(self):
        response = headroom.compute(PATH)
        self.assertIs(response["ceiling_rises"], False)
        low, high = response["results"]
        self.assertEqual(low["factor"], 0.5)
        self.assertEqual(low["current"], {"limiting_hops": ["mesh"], "ceiling_mbps": 200})
        self.assertEqual(low["proposed"], low["current"])
        self.assertEqual((low["headroom_pct"], high["factor"], high["current"]["ceiling_mbps"]), (0, 0.65, 260))

    def test_wired_cap_and_headroom(self):
        data = {"hops": [{"name": "ap", "rate_mbps": 600, "wireless": True, "proposed_mbps": 1200},
                         {"name": "uplink", "rate_mbps": 1000, "wireless": False}]}
        result = headroom.compute(data)["results"][0]
        self.assertEqual(result["current"], {"limiting_hops": ["ap"], "ceiling_mbps": 300})
        self.assertEqual(result["proposed"], {"limiting_hops": ["ap"], "ceiling_mbps": 600})
        self.assertEqual(result["headroom_pct"], 100)
        data["hops"][0]["proposed_mbps"] = 4000
        result = headroom.compute(data)["results"][0]
        self.assertEqual(result["proposed"], {"limiting_hops": ["uplink"], "ceiling_mbps": 1000})

    def test_tied_hops_can_both_improve(self):
        data = {"hops": [{"name": name, "rate_mbps": 100, "wireless": False, "proposed_mbps": 200}
                         for name in ("a", "b")]}
        for result in headroom.compute(data)["results"]:
            self.assertEqual(result["current"], {"limiting_hops": ["a", "b"], "ceiling_mbps": 100})
            self.assertEqual(result["proposed"], {"limiting_hops": ["a", "b"], "ceiling_mbps": 200})
            self.assertEqual(result["headroom_pct"], 100)

    def test_ceiling_that_displays_as_zero(self):
        data = {"hops": [{"name": "a", "rate_mbps": 0.04, "wireless": False}]}
        result = headroom.compute(data)["results"][0]
        self.assertEqual((result["current"]["ceiling_mbps"], result["headroom_pct"]), (0, 0))

    def test_headroom_uses_unrounded_ceilings(self):
        data = {"hops": [{"name": "a", "rate_mbps": 0.11, "wireless": False, "proposed_mbps": 0.14}]}
        response = headroom.compute(data)
        self.assertIs(response["ceiling_rises"], True)
        result = response["results"][0]
        self.assertEqual((result["current"]["ceiling_mbps"], result["proposed"]["ceiling_mbps"]), (0.1, 0.1))
        self.assertEqual(result["headroom_pct"], 27.3)

    def test_ceiling_rises_when_headroom_rounds_to_zero(self):
        data = {"hops": [{"name": "uplink", "rate_mbps": 10000, "proposed_mbps": 10001, "wireless": False}]}
        response = headroom.compute(data)
        self.assertIs(response["ceiling_rises"], True)
        self.assertEqual([result["headroom_pct"] for result in response["results"]], [0, 0])

    def test_ceiling_rises_under_one_assumption(self):
        data = {"hops": [{"name": "ap", "rate_mbps": 100, "proposed_mbps": 120, "wireless": True},
                         {"name": "uplink", "rate_mbps": 60, "wireless": False}]}
        response = headroom.compute(data)
        self.assertIs(response["ceiling_rises"], True)
        self.assertEqual([result["headroom_pct"] for result in response["results"]], [20, 0])

    def test_invalid_input_exits_2_with_stderr(self):
        for bad in ('{"hops": []}', '{"hops": [{"name": "a", "rate_mbps": 0, "wireless": false}]}',
                    "[]", "not json"):
            with self.subTest(bad=bad):
                run = subprocess.run([sys.executable, str(SCRIPT)], input=bad, capture_output=True, text=True, check=False)
                self.assertEqual(run.returncode, 2)
                self.assertEqual(run.stdout, "")
                self.assertIn("headroom.py:", run.stderr)

    def test_nonfinite_input_exits_2_with_stderr(self):
        for literal in ("NaN", "Infinity", "-Infinity", "1e999"):
            with self.subTest(literal=literal):
                data = '{"hops": [{"name": "a", "wireless": false, "rate_mbps": ' + literal + '}]}'
                done = subprocess.run([sys.executable, str(SCRIPT)], input=data, capture_output=True, text=True, check=False)
                self.assertEqual((done.returncode, done.stdout), (2, ""))
                self.assertIn("finite", done.stderr)

    def test_cli_prints_json(self):
        run = subprocess.run([sys.executable, str(SCRIPT)], input=json.dumps(PATH), capture_output=True, text=True, check=False)
        self.assertEqual((run.returncode, json.loads(run.stdout)["schema_version"]), (0, 1))


if __name__ == "__main__":
    unittest.main()
