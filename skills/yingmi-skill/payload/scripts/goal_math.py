#!/usr/bin/env python3
"""Deterministic single-goal calculations using an effective annual return.

Reads one JSON object from stdin and writes one JSON object to stdout.
No return-rate default is provided: annual_return must be explicit, including 0.
"""

from __future__ import annotations

import json
import math
import sys
from typing import Any


VALID_MODES = {
    "future_value",
    "required_monthly_contribution",
    "required_years",
}


def _number(data: dict[str, Any], key: str, *, required: bool = False) -> float | None:
    value = data.get(key)
    if value is None:
        if required:
            raise ValueError(f"missing required field: {key}")
        return None
    if isinstance(value, bool):
        raise ValueError(f"{key} must be a number")
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{key} must be a number") from exc
    if not math.isfinite(result):
        raise ValueError(f"{key} must be finite")
    return result


def monthly_rate(annual_return: float) -> float:
    if annual_return <= -1:
        raise ValueError("annual_return must be greater than -1")
    return (1 + annual_return) ** (1 / 12) - 1


def future_value(
    current: float,
    monthly: float,
    years: float,
    rate: float,
    timing: str,
) -> float:
    months = int(round(years * 12))
    if months < 0:
        raise ValueError("years must be non-negative")
    if months == 0:
        return current
    factor = (1 + rate) ** months
    if abs(rate) < 1e-15:
        contribution_fv = monthly * months
    else:
        contribution_fv = monthly * (factor - 1) / rate
    if timing == "begin":
        contribution_fv *= 1 + rate
    return current * factor + contribution_fv


def required_monthly(
    current: float,
    target: float,
    years: float,
    rate: float,
    timing: str,
) -> float:
    months = int(round(years * 12))
    if months <= 0:
        if current >= target:
            return 0.0
        raise ValueError("years must be positive when current_amount is below target")
    factor = (1 + rate) ** months
    remaining = target - current * factor
    if remaining <= 0:
        return 0.0
    if abs(rate) < 1e-15:
        annuity_factor = months
    else:
        annuity_factor = (factor - 1) / rate
    if timing == "begin":
        annuity_factor *= 1 + rate
    if annuity_factor <= 0:
        raise ValueError("target cannot be solved with the supplied return and horizon")
    return remaining / annuity_factor


def required_years(
    current: float,
    monthly: float,
    target: float,
    rate: float,
    timing: str,
    max_years: float,
) -> float | None:
    if current >= target:
        return 0.0
    max_months = int(round(max_years * 12))
    if max_months <= 0:
        raise ValueError("max_years must be positive")
    balance = current
    for month in range(1, max_months + 1):
        if timing == "begin":
            balance = (balance + monthly) * (1 + rate)
        else:
            balance = balance * (1 + rate) + monthly
        if balance >= target:
            return round(month / 12, 4)
    return None


def calculate(data: dict[str, Any]) -> dict[str, Any]:
    mode = data.get("mode")
    if mode not in VALID_MODES:
        raise ValueError(f"mode must be one of: {', '.join(sorted(VALID_MODES))}")

    timing = data.get("contribution_timing", "end")
    if timing not in {"begin", "end"}:
        raise ValueError("contribution_timing must be 'begin' or 'end'")

    current = _number(data, "current_amount", required=True)
    assert current is not None
    target = _number(data, "target_amount")
    monthly = _number(data, "monthly_contribution")
    years = _number(data, "years")
    annual_return = _number(data, "annual_return", required=True)
    assert annual_return is not None

    for key, value in {
        "current_amount": current,
        "target_amount": target,
        "monthly_contribution": monthly,
        "years": years,
    }.items():
        if value is not None and value < 0:
            raise ValueError(f"{key} must be non-negative")

    rate = monthly_rate(annual_return)
    assumptions = {
        "annual_return": annual_return,
        "monthly_rate": rate,
        "contribution_timing": timing,
        "target_amount_basis": "future nominal amount supplied by caller",
    }

    if mode == "future_value":
        if monthly is None or years is None:
            raise ValueError("future_value requires monthly_contribution and years")
        result = future_value(current, monthly, years, rate, timing)
        output = {"future_value": round(result, 2), "years": years, "monthly_contribution": monthly}
        if target is not None and target > 0:
            output.update(
                {
                    "target_amount": target,
                    "gap": round(max(target - result, 0), 2),
                    "coverage_ratio": round(result / target, 6),
                    "target_met_in_scenario": result >= target,
                }
            )
    elif mode == "required_monthly_contribution":
        if target is None or target <= 0 or years is None:
            raise ValueError("required_monthly_contribution requires positive target_amount and years")
        required = required_monthly(current, target, years, rate, timing)
        output = {
            "target_amount": target,
            "years": years,
            "required_monthly_contribution": round(required, 2),
        }
    else:
        if target is None or target <= 0 or monthly is None:
            raise ValueError("required_years requires positive target_amount and monthly_contribution")
        max_years_value = _number(data, "max_years")
        max_years = 100.0 if max_years_value is None else max_years_value
        solved_years = required_years(current, monthly, target, rate, timing, max_years)
        output = {
            "target_amount": target,
            "monthly_contribution": monthly,
            "required_years": solved_years,
            "reached_within_max_years": solved_years is not None,
            "max_years": max_years,
        }

    return {"ok": True, "mode": mode, "current_amount": current, "assumptions": assumptions, "result": output}


def main() -> None:
    try:
        payload = json.load(sys.stdin)
        if not isinstance(payload, dict):
            raise ValueError("input must be one JSON object")
        response = calculate(payload)
    except Exception as exc:  # Keep CLI output machine-readable.
        response = {"ok": False, "error": str(exc)}
    json.dump(response, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
