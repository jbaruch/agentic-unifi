#!/usr/bin/env python3
"""Merge client sessions, list outage gaps and compute uptime over the observed span.

Input (JSON on stdin):
  {"sessions": [{"start": epoch seconds, "duration": seconds >= 0}],
   "window": {"start": epoch seconds, "end": epoch seconds} (optional; sessions are clipped to it),
   "gap_threshold_s": number >= 0}
Touching or overlapping sessions merge. Gaps are only those between merged sessions that last
at least gap_threshold_s. The observed span runs from the first start to the last end.

Output (JSON on stdout):
  {"schema_version": 1, "merged_sessions": int, "observed_start": number|null, "observed_end": number|null,
   "span_s": number, "gaps": [{"start": number, "end": number, "seconds": number}],
   "gap_s": number, "longest_gap_s": number, "uptime_pct": number|null, "sufficient": bool}
uptime_pct = 100 * (1 - gap_s / span_s). With no sessions or a zero span, sufficient is false and
uptime_pct is null. Exit 0 on success; exit 2 with a message on stderr for invalid input.
"""
import json
import sys
from itertools import pairwise


def number(value, what):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{what} must be a number")
    return value


def compute(data):
    sessions, window = data.get("sessions"), data.get("window")
    threshold = number(data.get("gap_threshold_s"), "gap_threshold_s")
    if not isinstance(sessions, list) or threshold < 0:
        raise ValueError("sessions must be a list and gap_threshold_s must not be negative")
    low = high = None
    if window is not None:
        if not isinstance(window, dict):
            raise TypeError("window must be an object")
        low, high = number(window.get("start"), "window.start"), number(window.get("end"), "window.end")
    spans = []
    for item in sessions:
        if not isinstance(item, dict):
            raise TypeError("each session needs start and duration")
        start = number(item.get("start"), "start")
        duration = number(item.get("duration"), "duration")
        if duration < 0:
            raise ValueError("duration must not be negative")
        end = start + duration
        start, end = (max(start, low), min(end, high)) if window is not None else (start, end)
        if end >= start and (window is None or end > low and start < high):
            spans.append((start, end))
    merged = []
    for start, end in sorted(spans):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    gaps = [{"start": a[1], "end": b[0], "seconds": b[0] - a[1]} for a, b in pairwise(merged)
            if b[0] - a[1] >= threshold]
    span = merged[-1][1] - merged[0][0] if merged else 0
    gap_s = sum(gap["seconds"] for gap in gaps)
    return {"schema_version": 1, "merged_sessions": len(merged),
            "observed_start": merged[0][0] if merged else None, "observed_end": merged[-1][1] if merged else None,
            "span_s": span, "gaps": gaps, "gap_s": gap_s, "longest_gap_s": max((g["seconds"] for g in gaps), default=0),
            "uptime_pct": round(100 * (1 - gap_s / span), 4) if span > 0 else None, "sufficient": span > 0}


def main():
    try:
        data = json.load(sys.stdin)
        if not isinstance(data, dict):
            raise TypeError("input must be a JSON object")
        print(json.dumps(compute(data)))
    except (ValueError, TypeError) as error:
        print(f"sessions.py: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
