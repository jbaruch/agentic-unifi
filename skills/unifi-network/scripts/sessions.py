#!/usr/bin/env python3
"""Merge client sessions, list outage gaps and compute uptime over the observed span.

Input (JSON on stdin):
  {"sessions": [{"start": epoch seconds, "duration": seconds >= 0}],
   "gap_threshold_s": number >= 0}
Touching or overlapping sessions merge. Gaps count only when longer than gap_threshold_s.
The observed span runs from the first start to the last end.

Output (JSON on stdout):
  {"schema_version": 1, "span_s": number, "gaps": [{"start": number, "end": number, "seconds": number}],
   "gap_s": number, "longest_gap_s": number, "uptime_pct": number|null, "sufficient": bool}
uptime_pct = 100 * (1 - gap_s / span_s). With no sessions or a zero span, sufficient is false and
uptime_pct is null. Exit 0 on success; exit 2 with a message on stderr for invalid input.
"""
import json
import math
import sys
from itertools import pairwise


def reject_constant(value):
    raise ValueError(f"{value} is not a finite number")


def number(value, what):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{what} must be a number")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError(f"{what} must be finite")
    return value


def compute(data):
    sessions = data.get("sessions")
    threshold = number(data.get("gap_threshold_s"), "gap_threshold_s")
    if not isinstance(sessions, list) or threshold < 0:
        raise ValueError("sessions must be a list and gap_threshold_s must not be negative")
    spans = []
    for item in sessions:
        if not isinstance(item, dict):
            raise TypeError("each session needs start and duration")
        start = number(item.get("start"), "start")
        duration = number(item.get("duration"), "duration")
        if duration < 0:
            raise ValueError("duration must not be negative")
        spans.append((start, start + duration))
    merged = []
    for start, end in sorted(spans):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    gaps = [{"start": a[1], "end": b[0], "seconds": b[0] - a[1]} for a, b in pairwise(merged)
            if b[0] - a[1] > threshold]
    span = merged[-1][1] - merged[0][0] if merged else 0
    gap_s = sum(gap["seconds"] for gap in gaps)
    return {"schema_version": 1,
            "span_s": span, "gaps": gaps, "gap_s": gap_s, "longest_gap_s": max((g["seconds"] for g in gaps), default=0),
            "uptime_pct": round(100 * (1 - gap_s / span), 4) if span > 0 else None, "sufficient": span > 0}


def main():
    try:
        data = json.load(sys.stdin, parse_constant=reject_constant)
        if not isinstance(data, dict):
            raise TypeError("input must be a JSON object")
        print(json.dumps(compute(data), allow_nan=False))
    except (ValueError, TypeError, ArithmeticError) as error:
        print(f"sessions.py: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
