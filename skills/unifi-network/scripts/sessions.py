#!/usr/bin/env python3
"""Merge client sessions, list outage gaps and compute uptime over the observed span.

Input (JSON on stdin):
  {"sessions": [{"start": epoch seconds, "duration": seconds >= 0}],
   "gap_threshold_s": number >= 0,
   "exclusions": [{"start": epoch seconds, "end": epoch seconds}] (optional)}
Touching or overlapping sessions merge. Gaps count only when longer than gap_threshold_s.
The observed span runs from the first start to the last end.

Output (JSON on stdout):
  {"schema_version": 1, "span_s": number, "gaps": [{"start": number, "end": number, "seconds": number}],
   "gap_s": number, "longest_gap_s": number, "uptime_pct": number|null, "sufficient": bool}
When exclusions are supplied, device_only contains the same metrics (without
schema_version). Exclusions have finite endpoints with end >= start. Their union
is removed from the observed span and from already-qualified raw gaps. Each
remaining gap fragment retains its original epoch timestamps.
uptime_pct = 100 * (1 - gap_s / span_s). With no sessions or a zero span, sufficient is false and
uptime_pct is null. Exit 0 on success; exit 2 with a message on stderr for invalid input.
"""
import json
import math
import sys
from bisect import bisect_right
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
    merged = merge(spans)
    observed = (merged[0][0], merged[-1][1]) if merged else (0, 0)
    gaps = [(a[1], b[0]) for a, b in pairwise(merged) if b[0] - a[1] > threshold]
    result = {"schema_version": 1, **metrics(observed[1] - observed[0], gaps)}

    if "exclusions" in data:
        exclusions = parse_exclusions(data["exclusions"])
        span = sum(end - start for start, end in subtract(*observed, exclusions))
        device_gaps = [piece for gap in gaps for piece in subtract(*gap, exclusions)]
        result["device_only"] = metrics(span, device_gaps)
    return result


def merge(intervals):
    merged = []
    for start, end in sorted(intervals):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return merged


def parse_exclusions(items):
    if not isinstance(items, list):
        raise TypeError("exclusions must be a list")
    intervals = []
    for item in items:
        if not isinstance(item, dict):
            raise TypeError("each exclusion needs start and end")
        start = number(item.get("start"), "exclusion start")
        end = number(item.get("end"), "exclusion end")
        if end < start:
            raise ValueError("exclusion end must be at or after start")
        if end > start:
            intervals.append((start, end))
    return merge(intervals)


def subtract(start, end, exclusions):
    first = bisect_right(exclusions, start, key=lambda interval: interval[1])
    for index in range(first, len(exclusions)):
        excluded_start, excluded_end = exclusions[index]
        if excluded_start >= end:
            break
        if start < excluded_start:
            yield start, excluded_start
        start = excluded_end
    if start < end:
        yield start, end


def metrics(span, intervals):
    gaps = [{"start": start, "end": end, "seconds": end - start} for start, end in intervals]
    gap_s = sum(gap["seconds"] for gap in gaps)
    return {"span_s": span, "gaps": gaps, "gap_s": gap_s,
            "longest_gap_s": max((gap["seconds"] for gap in gaps), default=0),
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
