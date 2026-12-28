#!/usr/bin/env python3
"""Local AI API Cost & Token Usage CSV Tracker (100% Stdlib, Exact Decimal Math)."""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

# Editable USD prices per 1M tokens: (input_per_1m, cached_input_per_1m, output_per_1m)
DEFAULT_PRICING: dict[str, tuple[str, str, str]] = {
    "gpt-4o": ("2.50", "1.25", "10.00"),
    "gpt-4o-mini": ("0.15", "0.075", "0.60"),
    "claude-3.5-sonnet": ("3.00", "0.30", "15.00"),
    "claude-3.5-haiku": ("0.80", "0.08", "4.00"),
    "deepseek-chat": ("0.27", "0.07", "1.10"),
    "deepseek-reasoner": ("0.55", "0.14", "2.19"),
    "gemini-2.5-pro": ("1.25", "0.31", "10.00"),
}

ONE_MILLION = Decimal("1000000")


def q4(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def q2(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def audit_usage_csv(csv_path: Path, budget_usd: Decimal = Decimal("50.00")) -> dict:
    by_model: dict[str, dict] = defaultdict(lambda: {"calls": 0, "input_tokens": 0, "cached_tokens": 0, "output_tokens": 0, "cost": Decimal("0"), "cache_saved": Decimal("0")})
    by_project: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    by_date: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))

    total_calls = 0
    total_in = 0
    total_cached = 0
    total_out = 0
    total_cost = Decimal("0")
    total_saved = Decimal("0")
    unknown_models: set[str] = set()

    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            model = (row.get("model") or "").strip().lower()
            project = (row.get("project") or "default").strip()
            date = (row.get("date") or "unknown").strip()
            in_tok = int(row.get("input_tokens") or 0)
            cached_tok = int(row.get("cached_tokens") or 0)
            out_tok = int(row.get("output_tokens") or 0)
            billable_in = max(0, in_tok - cached_tok)

            if model in DEFAULT_PRICING:
                p_in, p_cache, p_out = (Decimal(x) for x in DEFAULT_PRICING[model])
            else:
                unknown_models.add(model)
                p_in, p_cache, p_out = Decimal("0"), Decimal("0"), Decimal("0")

            cost = (
                (Decimal(billable_in) * p_in / ONE_MILLION)
                + (Decimal(cached_tok) * p_cache / ONE_MILLION)
                + (Decimal(out_tok) * p_out / ONE_MILLION)
            )
            saved = Decimal(cached_tok) * (p_in - p_cache) / ONE_MILLION

            total_calls += 1
            total_in += in_tok
            total_cached += cached_tok
            total_out += out_tok
            total_cost += cost
            total_saved += saved

            m = by_model[model]
            m["calls"] += 1
            m["input_tokens"] += in_tok
            m["cached_tokens"] += cached_tok
            m["output_tokens"] += out_tok
            m["cost"] += cost
            m["cache_saved"] += saved

            by_project[project] += cost
            by_date[date] += cost

    budget_pct = float(q2((total_cost / budget_usd) * Decimal("100"))) if budget_usd > 0 else 0.0
    model_rows = [
        {
            "model": name,
            "calls": d["calls"],
            "input_tokens": d["input_tokens"],
            "cached_tokens": d["cached_tokens"],
            "output_tokens": d["output_tokens"],
            "cost_usd": float(q4(d["cost"])),
            "cache_saved_usd": float(q4(d["cache_saved"])),
        }
        for name, d in sorted(by_model.items(), key=lambda kv: kv[1]["cost"], reverse=True)
    ]

    return {
        "file": str(csv_path),
        "total_calls": total_calls,
        "total_input_tokens": total_in,
        "total_cached_tokens": total_cached,
        "total_output_tokens": total_out,
        "total_cost_usd": float(q4(total_cost)),
        "total_cache_saved_usd": float(q4(total_saved)),
        "budget_usd": float(q2(budget_usd)),
        "budget_used_pct": budget_pct,
        "over_budget": total_cost > budget_usd,
        "unknown_models": sorted(unknown_models),
        "by_model": model_rows,
        "by_project": {k: float(q4(v)) for k, v in sorted(by_project.items(), key=lambda kv: kv[1], reverse=True)},
        "by_date": {k: float(q4(v)) for k, v in sorted(by_date.items())},
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Track local AI API token usage and exact USD spend by model, project, and day (supports cache savings and budget alerts)."
    )
    parser.add_argument("usage_csv", help="Path to token usage CSV (date,project,model,input_tokens,cached_tokens,output_tokens)")
    parser.add_argument("--budget", default="50.00", help="Monthly or sprint budget in USD (default: 50.00)")
    parser.add_argument("--out-csv", help="Optional path to export per-model spend CSV")
    parser.add_argument("--out-json", help="Optional path to export full JSON report")
    parser.add_argument("--json", action="store_true", help="Print JSON report to stdout")
    args = parser.parse_args(argv)

    res = audit_usage_csv(Path(args.usage_csv), budget_usd=Decimal(str(args.budget)))
    if args.out_csv:
        out_csv = Path(args.out_csv)
        out_csv.parent.mkdir(parents=True, exist_ok=True)
        cols = ["model", "calls", "input_tokens", "cached_tokens", "output_tokens", "cost_usd", "cache_saved_usd"]
        with out_csv.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            w.writerows(res["by_model"])
    if args.out_json:
        out_json = Path(args.out_json)
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(res, indent=2))
    else:
        flag = "OVER BUDGET" if res["over_budget"] else "WITHIN BUDGET"
        print(f"AI API Cost Audit [{flag}] — {res['total_calls']} calls")
        print(f"  Total Spend : ${res['total_cost_usd']:.4f} / ${res['budget_usd']:.2f} ({res['budget_used_pct']}%)")
        print(f"  Cache Saved : ${res['total_cache_saved_usd']:.4f}")
        for m in res["by_model"]:
            print(f"  - {m['model']:18} | calls={m['calls']:2} | cost=${m['cost_usd']:.4f} | saved=${m['cache_saved_usd']:.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
