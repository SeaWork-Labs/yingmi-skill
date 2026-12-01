#!/usr/bin/env python3
"""Validate a fund basket and derive weights plus concentration statistics.

Reads one JSON object from stdin and writes one JSON object to stdout.
Input holdings must use either amount for every row or weight for every row.
"""

from __future__ import annotations

import json
import math
import sys
from collections import OrderedDict
from typing import Any


def _finite_number(value: Any, field: str) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{field} must be a number")
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be a number") from exc
    if not math.isfinite(result):
        raise ValueError(f"{field} must be finite")
    return result


def prepare(payload: dict[str, Any]) -> dict[str, Any]:
    raw = payload.get("holdings")
    if not isinstance(raw, list) or not raw:
        raise ValueError("holdings must be a non-empty array")

    has_amount = [row.get("amount") is not None for row in raw if isinstance(row, dict)]
    has_weight = [row.get("weight") is not None for row in raw if isinstance(row, dict)]
    if len(has_amount) != len(raw) or len(has_weight) != len(raw):
        raise ValueError("every holding must be an object")
    if all(has_amount) and not any(has_weight):
        mode = "amount"
        value_key = "amount"
    elif all(has_weight) and not any(has_amount):
        mode = "weight"
        value_key = "weight"
    else:
        raise ValueError("use either amount for every holding or weight for every holding, not a mixture")

    aggregate: OrderedDict[str, float] = OrderedDict()
    duplicate_codes: list[str] = []
    dropped_zero_codes: list[str] = []
    for index, row in enumerate(raw):
        code = row.get("fundCode")
        if not isinstance(code, str) or not code.strip():
            raise ValueError(f"holdings[{index}].fundCode must be a non-empty string; preserve leading zeros")
        code = code.strip()
        value = _finite_number(row.get(value_key), f"holdings[{index}].{value_key}")
        if value < 0:
            raise ValueError(f"holdings[{index}].{value_key} must be non-negative")
        if value == 0:
            dropped_zero_codes.append(code)
            continue
        if code in aggregate:
            duplicate_codes.append(code)
            aggregate[code] += value
        else:
            aggregate[code] = value

    if not aggregate:
        raise ValueError("holdings contain no positive values")

    total = sum(aggregate.values())
    warnings: list[str] = []
    normalization_applied = False

    if mode == "amount":
        weights = {code: value / total for code, value in aggregate.items()}
        tool_amounts = dict(aggregate)
        total_amount = total
        amounts_are_notional = False
    else:
        if 0.995 <= total <= 1.005:
            divisor = total
            if abs(total - 1) > 1e-12:
                normalization_applied = True
                warnings.append("fractional weights were normalized within the 0.5% tolerance")
        elif 99.5 <= total <= 100.5:
            divisor = total
            normalization_applied = True
            warnings.append("percentage weights were converted and normalized")
        elif payload.get("normalize_weights") is True:
            divisor = total
            normalization_applied = True
            warnings.append("weights did not sum to 1 or 100 and were explicitly normalized")
        else:
            raise ValueError(
                f"weights sum to {total:.8g}; confirm missing holdings or set normalize_weights=true"
            )
        weights = {code: value / divisor for code, value in aggregate.items()}
        notional_total = _finite_number(payload.get("notional_total", 100000), "notional_total")
        if notional_total <= 0:
            raise ValueError("notional_total must be positive")
        tool_amounts = {code: weight * notional_total for code, weight in weights.items()}
        total_amount = None
        amounts_are_notional = True

    if duplicate_codes:
        warnings.append("duplicate fund codes were aggregated")
    if dropped_zero_codes:
        warnings.append("zero-value holdings were dropped")

    ordered = sorted(weights.items(), key=lambda item: item[1], reverse=True)
    hhi = sum(weight * weight for _, weight in ordered)
    effective_count = 1 / hhi
    top1 = ordered[0][1]
    top3 = sum(weight for _, weight in ordered[:3])

    return {
        "ok": True,
        "input_mode": mode,
        "holding_count": len(ordered),
        "source_total": total,
        "total_amount": total_amount,
        "normalization_applied": normalization_applied,
        "amounts_are_notional": amounts_are_notional,
        "warnings": warnings,
        "duplicates_aggregated": sorted(set(duplicate_codes)),
        "zero_value_codes_dropped": dropped_zero_codes,
        "normalized_holdings": [
            {"fundCode": code, "weight": round(weight, 10)} for code, weight in ordered
        ],
        "fund_list_for_amount_tools": [
            {"fundCode": code, "amount": round(tool_amounts[code], 6)} for code, _ in ordered
        ],
        "holdings_for_risk_tool": [
            {"fundCode": code, "weight": round(weight, 10)} for code, weight in ordered
        ],
        "concentration": {
            "top1_weight": round(top1, 10),
            "top3_weight": round(top3, 10),
            "hhi": round(hhi, 10),
            "effective_fund_count": round(effective_count, 6),
        },
    }


def main() -> None:
    try:
        payload = json.load(sys.stdin)
        if not isinstance(payload, dict):
            raise ValueError("input must be one JSON object")
        result = prepare(payload)
    except Exception as exc:  # Keep CLI output machine-readable.
        result = {"ok": False, "error": str(exc)}
    json.dump(result, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
