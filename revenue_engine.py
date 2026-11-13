#!/usr/bin/env python3
"""Revenue Analyzer engine — pure logic, stdlib only.

Inputs (all from the user; nothing invented):
  months:      [{month: "YYYY-MM", revenue: number}]  (chronological)
  by_product:  [{product, revenue}]  (optional)
  by_channel:  [{channel, revenue}]  (optional)
  by_customer: [{customer, revenue}] (optional)

Outputs: totals, MoM growth, YoY growth (month vs same month last year),
3-month moving average, linear trend slope, concentration (top shares +
Herfindahl-Hirschman Index on product shares — HHI > 2500 flagged as
"highly concentrated", a commonly used rule of thumb, labelled as such),
seasonality (average revenue by calendar month), best/worst month.
"""
import math

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _num(v, name):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ValueError("%s must be a number" % name)
    if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
        raise ValueError("%s must be finite" % name)
    return float(v)


def _str(v, name, maxlen=200):
    if not isinstance(v, str) or not v.strip():
        raise ValueError("%s must be a non-empty string" % name)
    return v.strip()[:maxlen]


def _ym(v):
    if not isinstance(v, str):
        raise ValueError("month must be 'YYYY-MM'")
    p = v.strip().split("-")
    if len(p) != 2 or len(p[0]) != 4 or len(p[1]) != 2:
        raise ValueError("month must be 'YYYY-MM', got %r" % v)
    try:
        y, m = int(p[0]), int(p[1])
    except ValueError:
        raise ValueError("month must be 'YYYY-MM', got %r" % v)
    if not (1 <= m <= 12):
        raise ValueError("month must be 'YYYY-MM', got %r" % v)
    return y, m


def parse_inputs(payload):
    if not isinstance(payload, dict):
        raise ValueError("input must be a JSON object")
    months = payload.get("months")
    if not isinstance(months, list) or not months:
        raise ValueError("months must be a non-empty list")
    if len(months) > 120:
        raise ValueError("months: at most 120 rows")
    seen = set()
    parsed_months = []
    for i, row in enumerate(months):
        if not isinstance(row, dict):
            raise ValueError("months[%d] must be an object" % i)
        y, m = _ym(row.get("month"))
        key = (y, m)
        if key in seen:
            raise ValueError("duplicate month %s" % row.get("month"))
        seen.add(key)
        rev = _num(row.get("revenue"), "months[%d].revenue" % i)
        if rev < 0:
            raise ValueError("months[%d].revenue must be >= 0" % i)
        parsed_months.append({"month": "%04d-%02d" % (y, m),
                              "year": y, "cal_month": m, "revenue": rev})
    parsed_months.sort(key=lambda r: (r["year"], r["cal_month"]))
    for a, b in zip(parsed_months, parsed_months[1:]):
        gap = (b["year"] - a["year"]) * 12 + (b["cal_month"] - a["cal_month"])
        if gap != 1:
            raise ValueError("months must be consecutive (gap after %s)" % a["month"])

    def _breakdown(key, label_key):
        rows = payload.get(key) or []
        if not isinstance(rows, list):
            raise ValueError("%s must be a list" % key)
        if len(rows) > 200:
            raise ValueError("%s: at most 200 rows" % key)
        out = []
        for i, row in enumerate(rows):
            if not isinstance(row, dict):
                raise ValueError("%s[%d] must be an object" % (key, i))
            label = _str(row.get(label_key), "%s[%d].%s" % (key, i, label_key))
            rev = _num(row.get("revenue"), "%s[%d].revenue" % (key, i))
            if rev < 0:
                raise ValueError("%s[%d].revenue must be >= 0" % (key, i))
            out.append({"label": label, "revenue": rev})
        return out

    return {
        "months": parsed_months,
        "by_product": _breakdown("by_product", "product"),
        "by_channel": _breakdown("by_channel", "channel"),
        "by_customer": _breakdown("by_customer", "customer"),
    }


def _pct(new, old):
    if old == 0:
        return None
    return (new - old) / old * 100.0


def _hhi(shares):
    return sum(s * s for s in shares)


def _concentration(rows, total):
    if not rows or total <= 0:
        return {"rows": [], "top_share_pct": None, "top_label": None,
                "hhi": None, "hhi_flag": None}
    ranked = sorted(
        ({"label": r["label"], "revenue": r["revenue"],
          "share_pct": r["revenue"] / total * 100.0} for r in rows),
        key=lambda r: -r["revenue"])
    hhi = _hhi([r["share_pct"] for r in ranked])
    flag = ("highly concentrated (rule of thumb: HHI above 2500)"
            if hhi > 2500 else
            "moderately concentrated (rule of thumb: HHI 1500-2500)"
            if hhi >= 1500 else
            "not concentrated (rule of thumb: HHI below 1500)")
    return {"rows": ranked, "top_share_pct": ranked[0]["share_pct"],
            "top_label": ranked[0]["label"], "hhi": round(hhi, 1),
            "hhi_flag": flag}


def build(inp):
    months = inp["months"]
    revs = [m["revenue"] for m in months]
    total = sum(revs)
    n = len(months)
    avg = total / n
    mom = []
    for prev, cur in zip(months, months[1:]):
        mom.append({"month": cur["month"],
                    "growth_pct": _pct(cur["revenue"], prev["revenue"])})
    yoy = []
    by_key = {(m["year"], m["cal_month"]): m["revenue"] for m in months}
    for m in months:
        old = by_key.get((m["year"] - 1, m["cal_month"]))
        if old is not None:
            yoy.append({"month": m["month"], "growth_pct": _pct(m["revenue"], old)})
    ma3 = []
    for i in range(2, n):
        ma3.append({"month": months[i]["month"],
                    "ma3": sum(revs[i - 2:i + 1]) / 3.0})
    # least-squares trend slope (revenue per month)
    xs = list(range(n))
    xbar = sum(xs) / n
    num = sum((x - xbar) * (r - avg) for x, r in zip(xs, revs))
    den = sum((x - xbar) ** 2 for x in xs)
    slope = num / den if den else 0.0
    trend = ("rising" if slope > 0.005 * avg else
             "falling" if slope < -0.005 * avg else "flat")
    best = max(months, key=lambda m: m["revenue"])
    worst = min(months, key=lambda m: m["revenue"])
    # seasonality: mean revenue per calendar month
    season = []
    for cm in range(1, 13):
        vals = [m["revenue"] for m in months if m["cal_month"] == cm]
        if vals:
            season.append({"month_name": MONTHS[cm - 1],
                           "avg_revenue": sum(vals) / len(vals),
                           "observations": len(vals)})
    peak = max(season, key=lambda s: s["avg_revenue"]) if season else None
    trough = min(season, key=lambda s: s["avg_revenue"]) if season else None
    conc_product = _concentration(inp["by_product"], total)
    conc_channel = _concentration(inp["by_channel"], total)
    conc_customer = _concentration(inp["by_customer"], total)
    return {
        "title": "Revenue Analyzer — %s to %s" % (months[0]["month"], months[-1]["month"]),
        "total_revenue": total,
        "months_count": n,
        "avg_monthly_revenue": avg,
        "best_month": {"month": best["month"], "revenue": best["revenue"]},
        "worst_month": {"month": worst["month"], "revenue": worst["revenue"]},
        "mom_growth": mom,
        "yoy_growth": yoy,
        "moving_avg_3m": ma3,
        "trend_slope_per_month": round(slope, 2),
        "trend": trend,
        "seasonality": season,
        "seasonal_peak": peak,
        "seasonal_trough": trough,
        "concentration_product": conc_product,
        "concentration_channel": conc_channel,
        "concentration_customer": conc_customer,
        "footnotes": [
            "All figures come only from the revenue you entered; nothing is estimated or pulled from elsewhere.",
            "HHI (Herfindahl-Hirschman Index) is the sum of squared percentage shares (0-10000). Flags use the common rule of thumb: below 1500 not concentrated, 1500-2500 moderate, above 2500 highly concentrated.",
            "Trend slope is a least-squares fit on your monthly revenue; 'rising'/'falling' means the slope exceeds 0.5% of average monthly revenue.",
        ],
    }


def _inr(v):
    return "Rs.%s" % format(round(v, 2), ",.2f")


def export_text(r, fmt):
    lines = [r["title"], "",
             "Total revenue: %s over %d months" % (_inr(r["total_revenue"]), r["months_count"]),
             "Average monthly revenue: %s" % _inr(r["avg_monthly_revenue"]),
             "Best month: %s (%s)" % (r["best_month"]["month"], _inr(r["best_month"]["revenue"])),
             "Worst month: %s (%s)" % (r["worst_month"]["month"], _inr(r["worst_month"]["revenue"])),
             "Trend: %s (slope %s per month)" % (r["trend"], _inr(r["trend_slope_per_month"]))]
    for g in r["mom_growth"]:
        lines.append("MoM %s: %s%%" % (g["month"], "n/a" if g["growth_pct"] is None else round(g["growth_pct"], 2)))
    for g in r["yoy_growth"]:
        lines.append("YoY %s: %s%%" % (g["month"], "n/a" if g["growth_pct"] is None else round(g["growth_pct"], 2)))
    for cname in ("concentration_product", "concentration_channel", "concentration_customer"):
        c = r[cname]
        if c["hhi"] is not None:
            lines.append("%s: top %s at %.1f%%, HHI %.1f (%s)" % (
                cname.replace("concentration_", ""), c["top_label"],
                c["top_share_pct"], c["hhi"], c["hhi_flag"]))
    if fmt == "md":
        return "# " + r["title"] + "\n\n" + "\n".join("- " + l for l in lines[1:]) + "\n"
    return "\n".join(lines) + "\n"
