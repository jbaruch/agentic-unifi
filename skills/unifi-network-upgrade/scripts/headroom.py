#!/usr/bin/env python3
"""Compute path ceilings and upgrade headroom from link rates.

Input (JSON on stdin):
  {"hops": [{"name": str, "rate_mbps": number > 0, "wireless": bool,
             "proposed_mbps": number > 0 (optional; omit when unchanged)}],
   "factors": [number in (0, 1]] (optional, default [0.5, 0.65])}
A wireless hop's usable rate is its PHY rate times the factor; a wired hop is unchanged.

Output (JSON on stdout):
  {"schema_version": 1,
   "results": [{"factor": number,
                "current": {"limiting_hops": [name], "ceiling_mbps": number},
                "proposed": {"limiting_hops": [name], "ceiling_mbps": number},
                "headroom_pct": number}]}
limiting_hops lists every hop tied at the minimum. headroom_pct = 100 * (proposed / current - 1).
Exit 0 on success; exit 2 with a message on stderr for invalid input.
"""
import json
import sys

DEFAULT_FACTORS = [0.5, 0.65]


def number(value, what):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
        raise TypeError(f"{what} must be a positive number")
    return value


def limit(hops, key, factor):
    usable = [(hop["name"], (hop[key] * factor if hop["wireless"] else hop[key])) for hop in hops]
    ceiling = min(rate for _, rate in usable)
    return {"limiting_hops": [name for name, rate in usable if rate == ceiling], "ceiling_mbps": round(ceiling, 1)}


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
    factors = data.get("factors", DEFAULT_FACTORS)
    if not isinstance(factors, list) or not factors:
        raise TypeError("factors must be a non-empty list")
    results = []
    for factor in factors:
        if number(factor, "factor") > 1:
            raise ValueError("factor must be at most 1")
        current, proposed = limit(parsed, "rate", factor), limit(parsed, "proposed", factor)
        results.append({"factor": factor, "current": current, "proposed": proposed,
                        "headroom_pct": round(100 * (proposed["ceiling_mbps"] / current["ceiling_mbps"] - 1), 1)})
    return {"schema_version": 1, "results": results}


def main():
    try:
        data = json.load(sys.stdin)
        if not isinstance(data, dict):
            raise TypeError("input must be a JSON object")
        print(json.dumps(compute(data)))
    except (ValueError, TypeError) as error:
        print(f"headroom.py: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
