#!/usr/bin/env python3
"""Check a replacement against the PoE budget.

Read a JSON object with budget_w, retained_loads_w (a list), and replacement_peak_w.
All wattages must be finite nonnegative numbers. Print available_w after retained
loads, remaining_w after the replacement, and fits. Exit 2 with a diagnostic on
stderr for invalid input.
"""
import json
import math
import sys
from fractions import Fraction


def watts(value, field):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{field} must contain numeric wattages")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError(f"{field} must contain finite wattages")
    if value < 0:
        raise ValueError(f"{field} must contain nonnegative wattages")
    # Preserve decimal wattages when comparing a replacement at the budget boundary.
    return Fraction(str(value))


def json_number(value):
    return value.numerator if value.denominator == 1 else float(value)


def compute(data):
    loads = data.get("retained_loads_w")
    if not isinstance(loads, list):
        raise TypeError("retained_loads_w must be a list")
    budget = watts(data.get("budget_w"), "budget_w")
    replacement = watts(data.get("replacement_peak_w"), "replacement_peak_w")
    available = budget - sum(watts(load, "retained_loads_w") for load in loads)
    remaining = available - replacement
    return {"available_w": json_number(available), "remaining_w": json_number(remaining),
            "fits": remaining >= 0}


def main():
    try:
        data = json.load(sys.stdin)
        if not isinstance(data, dict):
            raise TypeError("input must be a JSON object")
        print(json.dumps(compute(data), allow_nan=False))
    except (ValueError, TypeError, ArithmeticError) as error:
        print(f"poe.py: {error}. Supply a JSON object with finite nonnegative wattages.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
