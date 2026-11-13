#!/usr/bin/env python3
"""Sim tests for revenue-analyzer (no server). Run: python3 test_sim.py"""
import sys

import revenue_engine as E

PASSED = 0
FAILED = []


def check(name, cond, extra=""):
    global PASSED
    if cond:
        PASSED += 1
    else:
        FAILED.append("%s %s" % (name, extra))


def approx(a, b, tol=0.01):
    return a is not None and abs(a - b) <= tol


def base(**kw):
    d = {
        "months": [
            {"month": "2025-01", "revenue": 100000},
            {"month": "2025-02", "revenue": 110000},
            {"month": "2025-03", "revenue": 121000},
            {"month": "2025-04", "revenue": 110000},
            {"month": "2025-05", "revenue": 120000},
            {"month": "2025-06", "revenue": 130000},
            {"month": "2025-07", "revenue": 140000},
            {"month": "2025-08", "revenue": 150000},
            {"month": "2025-09", "revenue": 160000},
            {"month": "2025-10", "revenue": 170000},
            {"month": "2025-11", "revenue": 180000},
            {"month": "2025-12", "revenue": 190000},
            {"month": "2026-01", "revenue": 200000},
        ],
        "by_product": [
            {"product": "Alpha", "revenue": 1200000},
            {"product": "Beta", "revenue": 400000},
            {"product": "Gamma", "revenue": 211000},
        ],
        "by_channel": [
            {"channel": "Direct", "revenue": 1000000},
            {"channel": "Partner", "revenue": 811000},
        ],
        "by_customer": [
            {"customer": "Big Buyer", "revenue": 900000},
            {"customer": "Small Fry", "revenue": 911000},
        ],
    }
    d.update(kw)
    return d


def main():
    r = E.build(E.parse_inputs(base()))
    check("total 1881000", r["total_revenue"] == 1881000.0, str(r["total_revenue"]))
    check("13 months", r["months_count"] == 13)
    check("avg", approx(r["avg_monthly_revenue"], 1881000 / 13), str(r["avg_monthly_revenue"]))
    check("best 2026-01", r["best_month"]["month"] == "2026-01")
    check("worst 2025-01", r["worst_month"]["month"] == "2025-01")
    mom = {g["month"]: g["growth_pct"] for g in r["mom_growth"]}
    check("MoM Feb +10%", approx(mom["2025-02"], 10.0), str(mom["2025-02"]))
    check("MoM Mar +10%", approx(mom["2025-03"], 10.0), str(mom["2025-03"]))
    check("MoM Apr -9.09%", approx(mom["2025-04"], -9.0909, 0.01), str(mom["2025-04"]))
    yoy = {g["month"]: g["growth_pct"] for g in r["yoy_growth"]}
    check("YoY Jan 2026 +100%", approx(yoy["2026-01"], 100.0), str(yoy.get("2026-01")))
    check("only 1 YoY point", len(r["yoy_growth"]) == 1)
    ma3 = {g["month"]: g["ma3"] for g in r["moving_avg_3m"]}
    check("MA3 Mar 110333.33", approx(ma3["2025-03"], (100000 + 110000 + 121000) / 3), str(ma3["2025-03"]))
    check("MA3 count 11", len(r["moving_avg_3m"]) == 11)
    check("trend rising", r["trend"] == "rising", r["trend"])
    check("slope positive", r["trend_slope_per_month"] > 0, str(r["trend_slope_per_month"]))
    cp = r["concentration_product"]
    check("top product Alpha", cp["top_label"] == "Alpha")
    check("top product share 63.80%", approx(cp["top_share_pct"], 1200000 / 1881000 * 100), str(cp["top_share_pct"]))
    check("HHI > 2500 flagged", cp["hhi"] > 2500 and "highly concentrated" in cp["hhi_flag"], str(cp["hhi"]))
    check("HHI value", approx(cp["hhi"], (1200000 / 1881000 * 100) ** 2 + (400000 / 1881000 * 100) ** 2 + (211000 / 1881000 * 100) ** 2, 1.0), str(cp["hhi"]))
    check("channel top Direct", r["concentration_channel"]["top_label"] == "Direct")
    check("seasonality 12 entries", len(r["seasonality"]) == 12)
    check("seasonal peak Dec", r["seasonal_peak"]["month_name"] == "Dec")
    check("seasonal trough Feb (Feb and Apr tie at 110000; Feb first)", r["seasonal_trough"]["month_name"] == "Feb")
    # single month: no MoM/YoY/MA3, flat trend
    r2 = E.build(E.parse_inputs({"months": [{"month": "2026-01", "revenue": 50000}]}))
    check("single month total", r2["total_revenue"] == 50000.0)
    check("single month no MoM", r2["mom_growth"] == [])
    check("single month no YoY", r2["yoy_growth"] == [])
    check("single month no MA3", r2["moving_avg_3m"] == [])
    check("single month flat", r2["trend"] == "flat")
    # zero previous month -> MoM None, not crash
    r3 = E.build(E.parse_inputs({"months": [{"month": "2026-01", "revenue": 0}, {"month": "2026-02", "revenue": 100}]}))
    check("MoM from zero is None", r3["mom_growth"][0]["growth_pct"] is None)
    # validation
    for bad, why in [
        (base(months=[{"month": "2026-01", "revenue": 100}, {"month": "2026-03", "revenue": 100}]), "gap in months"),
        (base(months=[{"month": "2026-01", "revenue": 100}, {"month": "2026-01", "revenue": 100}]), "duplicate month"),
        (base(months=[{"month": "Jan-2026", "revenue": 100}]), "bad month format"),
        (base(months=[{"month": "2026-13", "revenue": 100}]), "month 13"),
        (base(months=[{"month": "2026-01", "revenue": -5}]), "negative revenue"),
        (base(months=[]), "empty months"),
        (base(by_product=[{"product": "A", "revenue": -1}]), "negative product revenue"),
        ("nope", "non-dict"),
    ]:
        try:
            E.parse_inputs(bad)
            check("reject: " + why, False, "no ValueError")
        except ValueError:
            check("reject: " + why, True)
    md = E.export_text(r, "md")
    check("export has total", "1,881,000" in md)
    check("export txt has HHI", "HHI" in E.export_text(r, "txt"))
    print("%d passed, %d failed" % (PASSED, len(FAILED)))
    for f in FAILED:
        print("FAIL:", f)
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
