#!/usr/bin/env python3
"""Compute path ceilings and upgrade headroom from link rates.

Input (JSON on stdin):
  {"hops": [{"name": str, "rate_mbps": number > 0, "wireless": bool,
             "proposed_mbps": number > 0 (optional; omit when unchanged)}]}
A wireless hop's usable rate is its PHY rate times 0.5 or 0.65; a wired hop is unchanged.

Output (JSON on stdout):
  {"schema_version": 1,
   "ceiling_rises": bool,
   "results": [{"factor": number,
                "current": {"limiting_hops": [name], "ceiling_mbps": number},
                "proposed": {"limiting_hops": [name], "ceiling_mbps": number},
                "headroom_pct": number}]}
factor labels each wireless assumption. ceiling_rises is true if the unrounded
proposed ceiling exceeds the unrounded current ceiling under any assumption.
limiting_hops lists every hop tied at the minimum. headroom_pct = 100 * (proposed / current - 1).
Exit 0 on success; exit 2 with a message on stderr for invalid input.
"""
import json
import math
import sys

FACTORS = (0.5, 0.65)


def reject_constant(value):
    raise ValueError(f"{value} is not a finite number")


def number(value, what):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{what} must be a positive number")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError(f"{what} must be finite")
    if value <= 0:
        raise ValueError(f"{what} must be a positive number")
    return value


def limit(hops, key, factor):
    usable = [(hop["name"], (hop[key] * factor if hop["wireless"] else hop[key])) for hop in hops]
    ceiling = min(rate for _, rate in usable)
    return {"limiting_hops": [name for name, rate in usable if rate == ceiling], "ceiling_mbps": ceiling}


def compute(data):
    hops = data.get("hops")
    if not isinstance(hops, list) or not hops:
        raise TypeError("hops must be a non-empty list")
    parsed = []
    for hop in hops:
        if not isinstance(hop, dict) or not isinstance(hop.get("name"), str) or not isinstance(hop.get("wireless"), bool):
            raise TypeError("each hop needs a string name and a boolean wireless")
        rate = number(hop.get("rate_mbps"), "rate_mbps")
        proposed = number(hop["proposed_mbps"], "proposed_mbps") if "proposed_mbps" in hop else rate
        parsed.append({"name": hop["name"], "wireless": hop["wireless"], "rate": rate, "proposed": proposed})
    results = []
    ceiling_rises = False
    for factor in FACTORS:
        current, proposed = limit(parsed, "rate", factor), limit(parsed, "proposed", factor)
        ceiling_rises |= proposed["ceiling_mbps"] > current["ceiling_mbps"]
        headroom_pct = 100 * (proposed["ceiling_mbps"] / current["ceiling_mbps"] - 1)
        for path in (current, proposed):
            path["ceiling_mbps"] = round(path["ceiling_mbps"], 1)
        results.append({"factor": factor, "current": current, "proposed": proposed,
                        "headroom_pct": round(headroom_pct, 1)})
    return {"schema_version": 1, "ceiling_rises": ceiling_rises, "results": results}


def main():
    try:
        data = json.load(sys.stdin, parse_constant=reject_constant)
        if not isinstance(data, dict):
            raise TypeError("input must be a JSON object")
        print(json.dumps(compute(data), allow_nan=False))
    except (ValueError, TypeError, ArithmeticError) as error:
        print(f"headroom.py: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
