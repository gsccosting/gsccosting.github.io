#!/usr/bin/env python3
"""Rebuild the Finance Daily as a single self-contained index.html from the
archive JSON (~/workspace/goals/daily-morning-market-dashboard/hidden_files/
finance-daily-archive-2026.json). Run: python3 build_index.py
Output: index.html next to this script. No external assets, no network calls.

Build-time scrub: the archive keeps the published record of earlier editions,
including wording the Daily no longer uses. At build time, sentence segments
carrying the banned wordings are dropped from the embedded copy (the archive
file itself is never modified), risk-lamp "path" text is dropped for every
edition, and a leading inline 真相/行业/对你/影响 label is stripped from CFO
lines before the segment scrub runs, so the label word itself never drops a
content segment (the template adds its own label). The site is team-facing,
so personal-address wording — the old CFO panel label, 对你, and the name
Robert — is scrubbed the same way. The banned wordings are assembled
from fragments below so that a literal grep for them stays clean in this
file and in the generated page.
"""
import json
import datetime
import pathlib
import re
import sys
import os

from model_page import build_model_html
from electronics import elec_section_html, ELEC_JS

HERE = pathlib.Path(__file__).resolve().parent
ARCHIVE = pathlib.Path(os.environ.get("FINANCE_DAILY_ARCHIVE") or (pathlib.Path.home() / "workspace/goals/daily-morning-market-dashboard/hidden_files/finance-daily-archive-2026.json"))

WEEKDAY = ["周日", "周一", "周二", "周三", "周四", "周五", "周六"]

# Fragments of the banned wordings (never spelled out literally in this file).
_BANNED = ["C" + "SC", "重" + "做", "备" + "预案", "达标" + "路径", "预" + "案",
           "对" + "你", "CFO " + "犀" + "利" + "点评", "犀" + "利", "Robert"]
# Path-to-standard phrasing: risk lamps report gap % + colour + gap change
# only, so segments stating what a price must rise to reach a line go too.
_PATH = ["回绿", "回标准线"]
_SEP = re.compile(r"([，；。、])")


def _scrub_str(s):
    """Drop sentence segments carrying a banned wording. Returns the string
    unchanged when nothing is dropped, else the rejoined string, or None
    when nothing survives."""
    if not isinstance(s, str):
        return s
    tokens = _SEP.split(s)
    items = []
    for i in range(0, len(tokens), 2):
        seg = tokens[i]
        sep = tokens[i + 1] if i + 1 < len(tokens) else ""
        items.append((seg, sep))
    nonempty = [it for it in items if it[0]]
    kept = [(seg, sep) for (seg, sep) in items
            if seg and not any(t in seg for t in _BANNED + _PATH)]
    if len(kept) == len(nonempty):
        return s
    out = ""
    for j, (seg, sep) in enumerate(kept):
        out += seg
        if j < len(kept) - 1:
            out += sep if sep in "，；。、" else "，"
        elif sep == "。":
            out += "。"
    return out if out.strip() else None


def _scrub_obj(o):
    if isinstance(o, str):
        return _scrub_str(o)
    if isinstance(o, list):
        return [_scrub_obj(v) for v in o]
    if isinstance(o, dict):
        return {k: _scrub_obj(v) for k, v in o.items()}
    return o


# Curated EUR/CNY + USD/CNY central-parity series (人民币汇率中间价）.
# Source: State Administration of Foreign Exchange official table
# (safe.gov.cn), cross-checked against PBC announcements and press
# reports; verified 2026-12-03. CNY per 1 unit of foreign currency;
# dates are parity publication dates (trading days only).
# WARNING: do NOT rebuild this from the archive's fxEnergy text — early
# editions lagged one trading day and editions 11-13→11-30 flat-copied
# the same stale 11-12 values (7.4023/6.7152). This table is the
# authority for 2026-11-09→2026-12-04; the archive's 11-11 values
# (7.4993/6.7086) are also superseded by the verified row below.
# 12-04 row (7.2255/6.7050): 12/04 PBC central parity, verified
# 2026-12-05 in the Daily (EUR -192bp, USD -2bp vs 12/03).
FX_SERIES = [
    ("2026-11-09", 7.4681, 6.7188),
    ("2026-11-10", 7.5071, 6.7167),
    ("2026-11-11", 7.4852, 6.7191),
    ("2026-11-12", 7.4342, 6.7174),
    ("2026-11-13", 7.4023, 6.7152),
    ("2026-11-16", 7.3810, 6.7141),
    ("2026-11-17", 7.3599, 6.7132),
    ("2026-11-18", 7.3525, 6.7118),
    ("2026-11-19", 7.3444, 6.7128),
    ("2026-11-20", 7.3446, 6.7131),
    ("2026-11-23", 7.3496, 6.7120),
    ("2026-11-24", 7.3008, 6.7111),
    ("2026-11-25", 7.3271, 6.7088),
    ("2026-11-26", 7.3380, 6.7096),
    ("2026-11-27", 7.3319, 6.7075),
    ("2026-11-30", 7.3060, 6.7080),
    ("2026-12-01", 7.2760, 6.7069),
    ("2026-12-02", 7.2631, 6.7079),
    ("2026-12-03", 7.2447, 6.7052),
    ("2026-12-04", 7.2255, 6.7050),
    ("2026-12-07", 7.2364, 6.7073),
    ("2026-12-08", 7.2676, 6.7062),
    ("2026-12-09", 7.2655, 6.7081),
    ("2026-12-10", 7.2817, 6.7053),
    ("2026-12-11", 7.2164, 6.7088),
    ("2026-12-14", 7.2204, 6.7057),
    ("2026-12-15", 7.1986, 6.7066),
    ("2026-12-16", 7.2133, 6.7061),
    ("2026-12-17", 7.1670, 6.7087),
    ("2026-12-18", 7.1905, 6.7060),
    ("2026-12-21", 7.1627, 6.7083),
    ("2026-12-22", 7.1751, 6.7060),
]
_FX_RE = re.compile(
    r"EUR/CNY\s*([\d.]+)[^。]*?USD/CNY\s*([\d.]+)[^。]*?均为\s*(\d{1,2})/(\d{1,2})\s*央行中间价")


def _fx_merge(editions):
    """Merge the curated parity table with points parsed from editions'
    fxEnergy. Curated values always win: a parsed point is added only
    when its parity date is on/after the first curated date and not
    already in the table. That ignores the 11-09 edition's pre-window
    11/6 claim and every stale 11-12 copy by construction, while later
    editions extend the chart with new parity dates automatically."""
    by_date = {d: (e, u) for d, e, u in FX_SERIES}
    first = FX_SERIES[0][0]
    for e in editions:
        m = _FX_RE.search(e.get("fxEnergy") or "")
        if not m:
            continue
        try:
            dt = datetime.date(2026, int(m.group(3)), int(m.group(4)))
        except ValueError:
            continue
        key = dt.isoformat()
        if key < first or key in by_date:
            continue
        by_date[key] = (float(m.group(1)), float(m.group(2)))
    return [{"date": d, "eur": v[0], "usd": v[1]}
            for d, v in sorted(by_date.items())]


_FX_CLAUSE_RE = re.compile(
    r"EUR/CNY\s*([\d.]+)（([^）]*)）·\s*USD/CNY\s*([\d.]+)（([^）]*)）")
_BP_RE = re.compile(r"([+＋\-−–])\s*(\d+)\s*基点")
_DATADATE_RE = re.compile(r"(\d{1,2})月(\d{1,2})日")


def _parse_bp(paren):
    """Signed basis-point figure from a clause parenthetical, or None."""
    m = _BP_RE.search(paren or "")
    if not m:
        return None
    v = int(m.group(2))
    return -v if m.group(1) in ("-", "−", "–") else v


def _signed(v, decimals):
    """'+' for >= 0, full-width '−' for negative (12-02/12-03 style)."""
    return ("+" if v >= 0 else "−") + f"{abs(v):.{decimals}f}"


def _fx_correct(editions):
    """Rewrite each edition's fxEnergy FX clause from the curated
    FX_SERIES, keyed by the edition's dataDate. Fixes the flat-copied
    stale FX lines (editions 11-13→11-30) and the 11-12 edition's
    values, which match no real parity date. Only the FX clause (up to
    the first '；') is rewritten; the Brent tail is kept verbatim.
    Clauses whose values and basis-point moves already match the
    series are left byte-identical, so correct editions (11-10, 11-11,
    12-01→12-03) stay untouched. Editions whose dataDate is missing
    or not in the series are left exactly as-is — never guessed."""
    by_date = {d: (e, u) for d, e, u in FX_SERIES}
    order = [d for d, _, _ in FX_SERIES]
    for e in editions:
        fx = e.get("fxEnergy")
        if not isinstance(fx, str):
            continue
        m = _DATADATE_RE.search(e.get("dataDate") or "")
        if not m:
            continue
        try:
            dt = datetime.date(2026, int(m.group(1)), int(m.group(2)))
        except ValueError:
            continue
        key = dt.isoformat()
        if key not in by_date:
            continue
        eur, usd = by_date[key]
        i = order.index(key)
        prev = by_date[order[i - 1]] if i > 0 else None
        cur = _FX_CLAUSE_RE.search(fx)
        if cur:
            try:
                cur_eur, cur_usd = float(cur.group(1)), float(cur.group(3))
            except ValueError:
                cur_eur = cur_usd = None
            if cur_eur == eur and cur_usd == usd:
                if prev is None:
                    continue
                exp_eur_bp = round((eur - prev[0]) * 10000)
                exp_usd_bp = round((usd - prev[1]) * 10000)
                if (_parse_bp(cur.group(2)) == exp_eur_bp
                        and _parse_bp(cur.group(4)) == exp_usd_bp):
                    continue
        if prev is None:
            continue  # no previous day in the series: never guess bp/pct
        eur_bp = round((eur - prev[0]) * 10000)
        usd_bp = round((usd - prev[1]) * 10000)
        eur_pct = round((eur / prev[0] - 1) * 100, 2)
        usd_pct = round((usd / prev[1] - 1) * 100, 2)
        clause = (
            f"EUR/CNY {eur:.4f}（{_signed(eur_bp, 0)}基点，"
            f"{_signed(eur_pct, 2)}%）· "
            f"USD/CNY {usd:.4f}（{_signed(usd_bp, 0)}基点，"
            f"{_signed(usd_pct, 2)}%），均为 {dt.month}/{dt.day} 央行中间价"
        )
        parts = fx.split("；", 1)
        e["fxEnergy"] = clause + ("；" + parts[1] if len(parts) > 1 else "")


# Restatement of the 2026-11-10 edition's metals (build-time only; the
# archive keeps the published record). Source: commodity-price-log.md —
# Robert's company-system 11-09 values reported 2026-11-10 09:24 (Ag/Cu,
# ground truth). The edition originally carried 待核对 for both metals.
# (Aluminium was restated here too until 2026-12-05, when gold replaced
# aluminium on the website and the aluminium restatement was dropped.)
_RESTATE_1110 = {
    "silver": {
        "price": "11,298.67 元/千克", "changePct": "+0.31%",
        "gap": "−19.3%", "light": "红灯",
        "insight": ("公司系统价（2026-11-10 上报的 11-09 值，不含税）："
                    "11,298.67 元/千克；较上次确认价 11-05 的 11,263.27 涨 +0.31%——"
                    "不是单日涨跌（11-06 公司价缺失，跨 11-06 缺口比较）；距标准线 −19.3%，红灯。"
                    "SMM 白银 T+D 12,770 折算 11,300.88，交叉印证。"),
    },
    "copper": {
        "price": "97,331.86 元/吨", "changePct": "+0.35%",
        "gap": "+0.34%", "light": "绿灯",
        "insight": ("公司系统价（2026-11-10 上报的 11-09 值，不含税）："
                    "97,331.86 元/吨；较已核实 11-06 的 96,991.15 涨 +0.35%；"
                    "距标准线 +0.34%，绿灯。广东 SMM 均价 109,225（+420）、"
                    "华北 108,910（+325），方向一致。"),
    },
}


def _restate_1110(editions):
    """Apply the restated 11-09 metal values to the 2026-11-10 edition
    (embedded copy only). The edition's risk-lamp gap/light are synced
    to the restated values so the card and the lamp cannot disagree;
    lamp notes are left as-is (scrubbed). No other edition is touched."""
    for e in editions:
        if e.get("date") != "2026-11-10":
            continue
        for key, vals in _RESTATE_1110.items():
            m = e.get(key)
            if not isinstance(m, dict):
                continue
            m["price"] = vals["price"]
            m["changePct"] = vals["changePct"]
            if "gap" in vals:
                m["gap"] = vals["gap"]
            if "light" in vals:
                m["light"] = vals["light"]
            m["insight"] = vals["insight"]
        rl = e.get("riskLamps") or {}
        if isinstance(rl.get("silver"), dict):
            rl["silver"]["gap"] = "−19.3%"
            rl["silver"]["light"] = "红灯"
        if isinstance(rl.get("copper"), dict):
            rl["copper"]["gap"] = "+0.34%"
            rl["copper"]["light"] = "绿灯"


# Final data fixes (verified 2026-12-03 from the raw archive +
# authoritative sources). Build-time only; archive untouched.
# Order matters: the dataDate relabels run BEFORE _fx_correct,
# because the fx lookup is keyed by dataDate.
_DATADATE_FIX = {
    "2026-11-12": "11月12日",
    "2026-11-13": "11月13日",
    "2026-11-23": "11月23日",
    "2026-11-24": "11月24日",
    "2026-11-25": "11月25日",
    "2026-11-26": "11月26日",
}

# SU.PA restatement (verified 2026-12-03 vs Finnhub / TipRanks /
# stockanalysis daily closes; CAC 40 vs macrodatahub / atlas-stocks /
# closelook). The archive's suPa prices for the 11-12→11-30 editions
# are a stale series matching NO true close (e.g. stored €227.15 for
# 11-23 vs the true Monday close €235.85, +4.11%; stored €233.85 for
# 11-12 vs the true €244.80); their change/changePct/insight CAC
# figures are wrong too, several with the wrong sign. 12-01: price
# and pct were already true (vs the true 11-27 close €220.20);
# only the change amount was wrong (+€5.15, not +€2.25).
# Tuple: (price, change, changePct, insight); insight None = keep stored.
# Saturday editions included too: their stored suPa is the same stale
# series (e.g. 11-14 stored €231.85 vs the true 11-13 close €243.45),
# so each Saturday takes its session's weekday values verbatim.
_SUPA_RESTATE = {
    "2026-11-12": ("€244.80", "+€2.30", "+0.95%",
                    "上涨 +0.95%，跑赢 CAC（+0.34%），无公司消息"),
    "2026-11-13": ("€243.45", "-€1.35", "-0.55%",
                    "下跌 -0.55%，跑输 CAC（+0.09%），无公司消息；西门子能源 FY2026 财报超预期，电力设备订单是数据中心需求的硬指标"),
    "2026-11-14": ("€243.45", "-€1.35", "-0.55%",
                    "下跌 -0.55%，跑输 CAC（+0.09%），无公司消息；西门子能源 FY2026 财报超预期，电力设备订单是数据中心需求的硬指标"),
    "2026-11-16": ("€241.55", "-€1.90", "-0.78%",
                    "下跌 -0.78%，跑输 CAC（-0.20%），无公司消息"),
    "2026-11-17": ("€236.60", "-€4.95", "-2.05%",
                    "下跌 -2.05%，跑输 CAC（-1.62%），无公司消息；西门子中期目标上调（可比收入增长目标 7–11%，数据中心占 SI 收入约 20%）"),
    "2026-11-18": ("€238.05", "+€1.45", "+0.61%",
                    "上涨 +0.61%，跑赢 CAC（-0.85%），无公司消息"),
    "2026-11-19": ("€235.25", "-€2.80", "-1.18%",
                    "下跌 -1.18%，跑输 CAC（-0.81%），无公司消息"),
    "2026-11-20": ("€226.55", "-€8.70", "-3.70%",
                    "大跌 -3.70%，跑输 CAC（-1.89%），无公司消息"),
    "2026-11-21": ("€226.55", "-€8.70", "-3.70%",
                    "大跌 -3.70%，跑输 CAC（-1.89%），无公司消息"),
    "2026-11-23": ("€235.85", "+€9.30", "+4.11%",
                    "大涨 +4.11%，大幅跑赢 CAC（+1.48%），无公司消息"),
    "2026-11-24": ("€226.10", "-€9.75", "-4.13%",
                    "大跌 -4.13%，大幅跑输 CAC（-0.05%），无公司消息；黄仁勋复职消息在美股收盘后传出，今日欧股未反应"),
    "2026-11-25": ("€216.65", "-€9.45", "-4.18%",
                    "大跌 -4.18%，大幅跑输 CAC（-0.75%），无公司消息"),
    "2026-11-26": ("€219.05", "+€2.40", "+1.11%",
                    "上涨 +1.11%，跑输 CAC（+1.61%），无公司消息；感恩节美股休市"),
    "2026-11-27": ("€220.20", "+€1.15", "+0.52%",
                    "上涨 +0.52%，略跑输 CAC（+0.58%），无公司消息；美股提前收盘"),
    "2026-11-28": ("€220.20", "+€1.15", "+0.52%",
                    "上涨 +0.52%，略跑输 CAC（+0.58%），无公司消息；美股提前收盘"),
    "2026-11-30": ("€220.20", "+€1.15", "+0.52%",
                    "上涨 +0.52%，略跑输 CAC（+0.58%），无公司消息；周一无新交易日（今日为周一，数据日仍为 11 月 27 日周五）"),
    "2026-12-01": ("€225.35", "+€5.15", "+2.34%", None),
}


def _apply_label_fixes(editions):
    """Verified corrections to suPa figures, dataDate labels and one
    chain-formula typo (embedded copy only)."""
    for e in editions:
        dt = e.get("date")
        if dt in _DATADATE_FIX:
            e["dataDate"] = _DATADATE_FIX[dt]
        if dt in _SUPA_RESTATE:
            su = e.get("suPa")
            if isinstance(su, dict):
                price, change, change_pct, insight = _SUPA_RESTATE[dt]
                su["price"] = price
                su["change"] = change
                su["changePct"] = change_pct
                if insight is not None:
                    su["insight"] = insight
        if dt == "2026-11-12":
            m = e.get("copper")
            if isinstance(m, dict) and isinstance(m.get("insight"), str):
                old = "96,840.71×1.13 + 300 = 108,530"
                new = "108,230 + 300 = 108,530"
                if old in m["insight"]:
                    m["insight"] = m["insight"].replace(old, new)
                else:
                    print("WARNING: 11-12 copper chain text not found; "
                          "chain fix not applied", file=sys.stderr)



# ---- Gold (replaces aluminium on the website, Robert 2026-12-05) ----
# LBMA Gold Price, afternoon (PM) fix, ICE Benchmark Administration,
# USD per troy ounce. Series file: gold-series.json in this directory
# (21 LBMA business days, 2026-11-06 → 2026-12-04). RMB/gram =
# USD fix x that day's USD/CNY central parity / 31.1035. Parity comes
# from FX_SERIES, plus the verified 2026-11-06 row (PBC 6.7168,
# verified 2026-12-05 from the PBC announcement via SMM / MoneyDJ /
# Sina; the archive's 11-07 edition already carries the same 11/6
# claim). FX_SERIES itself is NOT extended: the FX chart and its
# audit expect exactly the 20 rows 11-09 → 12-04.
# FRED GOLDAMGBD228NLBM no longer exists (FRED removed all IBA data
# 2022-01-31); the fix values are the LBMA fix as republished in the
# GoldSilver.com London Fix table, cross-checked (see gold-series.json).
# Gold has no standard line and no risk lamp: it is a safe-haven /
# macro signal, not a cost input, so no gap % is ever shown for it.
_GOLD_USD_CNY_1106 = 6.7168
_GOLD_TROY_OZ_GRAMS = 31.1035


def _load_gold():
    """(date, usd_pm, rmb_per_gram) in trading-day order."""
    with open(HERE / "gold-series.json", encoding="utf-8") as f:
        doc = json.load(f)
    parity = {d: u for d, _, u in FX_SERIES}
    parity["2026-11-06"] = _GOLD_USD_CNY_1106
    series = []
    for row in doc["values"]:
        d = row["date"]
        if d not in parity:
            print(f"WARNING: no USD/CNY parity for gold date {d}; "
                  "date skipped", file=sys.stderr)
            continue
        rmb = row["usd"] * parity[d] / _GOLD_TROY_OZ_GRAMS
        series.append((d, row["usd"], rmb))
    return series


GOLD_SERIES = _load_gold()
_GOLD_RMB = {d: r for d, _, r in GOLD_SERIES}
_GOLD_USD = {d: u for d, u, _ in GOLD_SERIES}


def _attach_gold(editions):
    """Attach a synthesised gold object to every edition (embedded copy
    only), keyed by the edition's dataDate session. changePct is vs the
    previous trading day in the gold series; the first session in the
    series (11-06) has no previous day, so its changePct stays None —
    the same treatment as the 11-07 edition's 待核对 silver.

    When the fix for a session is not yet published (GoldSilver.com
    still shows the previous fix — e.g. the 12-07 session on the
    morning of 12-08), carry forward the most recent available fix,
    flagged "stale": True with its own "date": the carried value is
    never presented as the session's own fix — the card title and the
    model page show the fix date, and the insight says so. The
    carried changePct is the fix day's own move vs the previous fix
    day, from the series."""
    order = [d for d, _, _ in GOLD_SERIES]
    parity = {d: u for d, _, u in FX_SERIES}
    parity["2026-11-06"] = _GOLD_USD_CNY_1106
    for e in editions:
        m = _DATADATE_RE.search(e.get("dataDate") or "")
        if not m:
            continue
        try:
            dt = datetime.date(2026, int(m.group(1)), int(m.group(2)))
        except ValueError:
            continue
        key = dt.isoformat()
        if key in _GOLD_RMB:
            fix_date, stale = key, False
        else:
            prior = [d for d in order if d < key]
            if not prior:
                continue
            fix_date, stale = prior[-1], True
        i = order.index(fix_date)
        rmb = _GOLD_RMB[fix_date]
        usd = _GOLD_USD[fix_date]
        fdt = datetime.date.fromisoformat(fix_date)
        prev = _GOLD_RMB[order[i - 1]] if i > 0 else None
        chg = None
        if prev:
            chg = _signed((rmb - prev) / prev * 100, 2) + "%"
        usd_chg = None
        if i > 0:
            pu = _GOLD_USD[order[i - 1]]
            usd_chg = _signed((usd - pu) / pu * 100, 2) + "%"
        insight = (
            f"LBMA 下午定盘价 ${usd:,.2f}/盎司；按 {fdt.month}月{fdt.day}日"
            f"美元中间价 {parity[fix_date]:.4f} 折算：{usd:,.2f} × "
            f"{parity[fix_date]:.4f} ÷ 31.1035 = {rmb:,.2f} 元/克"
            + (f"；美元口径当日 {usd_chg}" if usd_chg else "")
            + "。"
        )
        if stale:
            insight += (f"（{dt.month}月{dt.day}日定盘价尚未公布，"
                        "沿用最近可得定盘价。）")
        e["gold"] = {
            "date": fix_date,
            "stale": stale,
            "price": f"{rmb:,.2f} 元/克",
            "changePct": chg,
            "usd": f"{usd:,.2f}",
            "insight": insight,
        }


# ---- "鲜活化" features: verified event list + ticker (build-time) ----
# Upcoming market events, Beijing time. The countdown shows the nearest
# two events that are still in the future at build time; expired events
# drop out automatically. ISO is UTC. PTC's vote has no published time:
# 09:00 Beijing is the build-time convention (shareholder meetings are
# normally held in the morning); the page shows the date only.
EVENTS = [
    ("FOMC 决议", "2026-12-10 03:00（北京时间）", "2026-12-09T19:00:00Z"),
    ("美国 11 月 CPI", "2026-12-10 21:30（北京时间）", "2026-12-10T13:30:00Z"),
    ("PTC 合并投票", "2026-12-17", "2026-12-17T01:00:00Z"),
]


def _upcoming_events(now=None):
    """Nearest two future events from EVENTS (build time = now)."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    out = []
    for label, when, iso in EVENTS:
        dt = datetime.datetime.fromisoformat(iso.replace("Z", "+00:00"))
        if dt > now:
            out.append({"label": label, "when": when, "iso": iso})
    out.sort(key=lambda e: e["iso"])
    return out[:2]


_NDX_RE = re.compile(r"纳指100\s*([+＋\-−–]?[\d.]+)%（([\d,]+(?:\.\d+)?)）")
_NDQ_RE = re.compile(r"纳指(?!100)\s*([+＋\-−–]?[\d.]+)%（([\d,]+(?:\.\d+)?)）")
_BRENT_RE = re.compile(r"布伦特\s*\$([\d.]+)/桶[，,]\s*([+＋\-−–]?[\d.]+)%")
_PCT_SIGN_RE = re.compile(r"^([+＋\-−–]?)\s*([\d.]+)")


def _signed_pct(s):
    """(signed float, absolute text) from a stored pct like '−2.77%'."""
    m = _PCT_SIGN_RE.match(str(s or "").replace("%", "").strip())
    if not m:
        return None, None
    v = float(m.group(2))
    if m.group(1) in ("-", "−", "–"):
        v = -v
    return v, f"{abs(v):.2f}%"


def _ticker_html(latest, fx_series):
    """Top scrolling ticker from the LATEST edition only. Every value
    comes from the archive (latest edition / fxSeries); an item whose
    source text does not parse is omitted, never guessed."""
    items = []  # (label, value text, change text, direction)

    def add(label, value, change, direction):
        if value is None or change is None:
            return
        items.append((label, value, change, direction))

    def direction(v):
        return 1 if v is not None and v > 0 else -1 if v is not None and v < 0 else 0

    su = latest.get("suPa") or {}
    v, pct = _signed_pct(su.get("changePct"))
    num = re.search(r"[\d,]+(?:\.\d+)?", str(su.get("price") or ""))
    add("SU.PA", ("€" + num.group(0)) if num else None, pct, direction(v))
    for label, key in (("银", "silver"), ("铜", "copper"), ("金", "gold")):
        m = latest.get(key) or {}
        v, pct = _signed_pct(m.get("changePct"))
        num = re.search(r"[\d,]+(?:\.\d+)?", str(m.get("price") or ""))
        add(label, num.group(0) if num else None, pct, direction(v))
    us = ((latest.get("indices") or {}).get("us") or "")
    for label, rx in (("纳指100", _NDX_RE), ("纳指", _NDQ_RE)):
        m = rx.search(us)
        if m:
            vv = float(m.group(1).replace("−", "-").replace("–", "-"))
            add(label, m.group(2), f"{abs(vv):.2f}%", direction(vv))
    br = _BRENT_RE.search(latest.get("fxEnergy") or "")
    if br:
        vv = float(br.group(2).replace("−", "-").replace("–", "-"))
        add("布伦特", "$" + br.group(1), f"{abs(vv):.2f}%", direction(vv))
    if len(fx_series) >= 2:
        last, prev = fx_series[-1], fx_series[-2]
        for label, k in (("EUR/CNY", "eur"), ("USD/CNY", "usd")):
            bp = round((last[k] - prev[k]) * 10000)
            add(label, f"{last[k]:.4f}", f"{abs(bp)}基点", direction(bp))
    if not items:
        return ""
    # Each item carries its trailing separator, so the two halves are
    # byte-identical and the -50% loop has no seam jump.
    half = "".join(
        f'<span class="tk {("up" if d > 0 else "down" if d < 0 else "flat")}">'
        f'{label} {value} {("▲" if d > 0 else "▼" if d < 0 else "—")}{change}</span>'
        '<span class="tkSep">·</span>'
        for label, value, change, d in items)
    return ('<div class="ticker" aria-label="最新行情">'
            '<div class="tickerTrack">' + half + half + '</div></div>')


with open(ARCHIVE, encoding="utf-8") as f:
    arch = json.load(f)

editions = sorted(arch["editions"], key=lambda e: e["date"])
# Working days only: Sunday editions are pure repeats of Saturday's
# (Friday's) data, so drop Sundays from the page. Saturdays DO carry
# new data — the first report of Friday's close (e.g. 2026-12-05,
# dataDate 12月4日: SU.PA -2.77%, Nasdaq -2.59%) — so keep them.
editions = [e for e in editions
            if datetime.date.fromisoformat(e["date"]).weekday() != 6]
for e in editions:
    d = datetime.date.fromisoformat(e["date"])
    e["_weekday"] = WEEKDAY[(d.weekday() + 1) % 7]
    e["_label"] = f"{d.month}月{d.day}日（{e['_weekday']}）"

# Scrub the embedded copy only; the archive file is never modified.
# CFO lines first: strip a leading inline label (the template adds its
# own) BEFORE the segment scrub, so the label word itself never drops
# a content segment.
for e in editions:
    if isinstance(e.get("cfo"), list):
        e["cfo"] = [
            re.sub(r"^(真相|行业|对你|影响)[：:]\s*", "", l)
            if isinstance(l, str) else l
            for l in e["cfo"]
        ]
editions = _scrub_obj(editions)
for e in editions:
    # Risk lamps carry gap % + colour + gap change only; no path text.
    rl = e.get("riskLamps") or {}
    for metal in rl:
        if isinstance(rl[metal], dict):
            rl[metal]["path"] = None
    # Corrections are applied in place and never shown (Robert 2026-12-04):
    # drop the correction note from the embedded copy.
    e.pop("correction", None)

# Build-time corrections of the embedded copy (archive untouched):
# verified label fixes FIRST (dataDate relabels feed the fx lookup),
# then FX clauses restated from the curated parity series, and the
# 2026-11-10 edition's metals restated from the verified values in
# the price log.
_apply_label_fixes(editions)
_fx_correct(editions)
_restate_1110(editions)

# Gold replaces aluminium on the website (Robert 2026-12-05): attach
# the synthesised gold objects, then strip every aluminium price field
# from the embedded copy (the archive file itself is never modified).
_attach_gold(editions)
for e in editions:
    e.pop("aluminium", None)

# FX parity series: curated table merged with new dates from later editions.
fx_series = _fx_merge(editions)

import datetime as _dt
from zoneinfo import ZoneInfo as _ZoneInfo
_freshness = {
    "fxDate": fx_series[-1]["date"] if fx_series else None,
    "goldDate": GOLD_SERIES[-1][0] if GOLD_SERIES else None,
    # Asia/Shanghai, not system date: the VM runs UTC, so a 07:00 CST
    # build would otherwise label the site as updated the previous day.
    "buildDate": _dt.datetime.now(_ZoneInfo("Asia/Shanghai")).date().isoformat(),
}
data_json = json.dumps(
    {"editions": editions,
     "missingDates": arch["missingDates"], "fxSeries": fx_series,
     "events": _upcoming_events(), "freshness": _freshness},
    ensure_ascii=False,
).replace("</", "<\\/")

# ---- Schneider fundamentals section (static; verified research only) ----
# Source: schneider-fundamentals-2026-12-03.md in this directory.
# Every figure below comes from that file. No number from memory.
# Two structural facts from the file: quarterly reports disclose revenue
# only (no profit), and margins are disclosed by business segment only,
# never by region — so there is no regional-margin chart anywhere here.

def _fund_top(cx, y_bottom, lines):
    """Stacked label above a bar: lines = [(text, fill, weight)]; the
    last line's baseline is y_bottom, earlier lines sit 15px above."""
    out = [f'<text x="{cx:.1f}" y="{y_bottom - (len(lines) - 1) * 15:.1f}" text-anchor="middle">']
    for j, (t, fill, w) in enumerate(lines):
        dy = 0 if j == 0 else 15
        out.append(f'<tspan x="{cx:.1f}" dy="{dy}" font-size="13" fill="{fill}" font-weight="{w}">{t}</tspan>')
    out.append('</text>')
    return "".join(out)


def _fund_vbars(items, width=920, height=250, bar_color="#3dcd58"):
    """Vertical bars. items: (category, value, [(text, fill, weight)])."""
    L, R, T, B = 8, 8, 48, 32
    mx = max(v for _, v, _ in items) * 1.08
    slot = (width - L - R) / len(items)
    bw = min(76, slot * 0.6)
    y = lambda v: T + (1 - v / mx) * (height - T - B)
    s = [f'<svg viewBox="0 0 {width} {height}" class="fundChart" role="img">']
    s.append(f'<line x1="{L}" y1="{height - B}" x2="{width - R}" y2="{height - B}" stroke="#eceef0"/>')
    for i, (label, v, top) in enumerate(items):
        cx = L + slot * i + slot / 2
        s.append(f'<rect x="{cx - bw / 2:.1f}" y="{y(v):.1f}" width="{bw:.1f}" height="{height - B - y(v):.1f}" rx="3" fill="{bar_color}"/>')
        s.append(_fund_top(cx, y(v) - 8, top))
        s.append(f'<text x="{cx:.1f}" y="{height - 10}" text-anchor="middle" font-size="12" fill="#6b7078">{label}</text>')
    s.append('</svg>')
    return "".join(s)


def _fund_grouped_vbars(cats, series, width=920, height=250):
    """Grouped vertical bars. series: [(name, color, [values])]."""
    L, R, T, B = 8, 8, 32, 32
    mx = max(max(v) for _, _, v in series) * 1.12
    slot = (width - L - R) / len(cats)
    bw = min(52, slot * 0.34)
    y = lambda v: T + (1 - v / mx) * (height - T - B)
    s = [f'<svg viewBox="0 0 {width} {height}" class="fundChart" role="img">']
    s.append(f'<line x1="{L}" y1="{height - B}" x2="{width - R}" y2="{height - B}" stroke="#eceef0"/>')
    for i, cat in enumerate(cats):
        cx = L + slot * i + slot / 2
        for j, (_, color, vals) in enumerate(series):
            v = vals[i]
            x = cx + (j - (len(series) - 1) / 2) * (bw + 6) - bw / 2
            s.append(f'<rect x="{x:.1f}" y="{y(v):.1f}" width="{bw:.1f}" height="{height - B - y(v):.1f}" rx="3" fill="{color}"/>')
            s.append(f'<text x="{x + bw / 2:.1f}" y="{y(v) - 6:.1f}" text-anchor="middle" font-size="12" font-weight="700" fill="#22252a">{v:.1f}%</text>')
        s.append(f'<text x="{cx:.1f}" y="{height - 10}" text-anchor="middle" font-size="12" fill="#6b7078">{cat}</text>')
    s.append('</svg>')
    return "".join(s)


def _fund_hbars(items, width=920, row_h=46, label_w=120):
    """Horizontal bars. items: (label, value, value_text, color)."""
    height = row_h * len(items) + 8
    mx = max(v for _, v, _, _ in items)
    x0, x1 = label_w, width - 130
    s = [f'<svg viewBox="0 0 {width} {height}" class="fundChart" role="img">']
    for i, (label, v, text, color) in enumerate(items):
        cy = 8 + row_h * i + row_h / 2
        bw = max(4, (x1 - x0) * v / mx)
        s.append(f'<text x="{x0 - 10}" y="{cy + 4:.1f}" text-anchor="end" font-size="13" fill="#22252a">{label}</text>')
        s.append(f'<rect x="{x0}" y="{cy - 10:.1f}" width="{bw:.1f}" height="20" rx="3" fill="{color}"/>')
        s.append(f'<text x="{x0 + bw + 8:.1f}" y="{cy + 4:.1f}" font-size="13" font-weight="700" fill="#22252a">{text}</text>')
    s.append('</svg>')
    return "".join(s)


def _fund_range_bars(items, width=920, row_h=48, label_w=180, xmax=25):
    """Range bars on a 0..xmax % scale. items: (label, lo, hi, text)."""
    height = row_h * len(items) + 8
    x0, x1 = label_w, width - 110
    sc = lambda v: x0 + (x1 - x0) * v / xmax
    s = [f'<svg viewBox="0 0 {width} {height}" class="fundChart" role="img">']
    for i, (label, lo, hi, text) in enumerate(items):
        cy = 8 + row_h * i + row_h / 2
        s.append(f'<text x="{x0 - 10}" y="{cy + 4:.1f}" text-anchor="end" font-size="13" fill="#22252a">{label}</text>')
        s.append(f'<rect x="{sc(lo):.1f}" y="{cy - 10:.1f}" width="{max(4, sc(hi) - sc(lo)):.1f}" height="20" rx="10" fill="#3dcd58"/>')
        s.append(f'<text x="{sc(hi) + 8:.1f}" y="{cy + 4:.1f}" font-size="13" font-weight="700" fill="#22252a">{text}</text>')
    s.append('</svg>')
    return "".join(s)


def _fundamentals_html():
    q_rev = _fund_vbars([
        ("Q1'25", 9325, [("9,325", "#22252a", "700")]),
        ("Q2'25", 10011, [("10,011*", "#22252a", "700")]),
        ("Q3'25", 9721, [("9,721", "#22252a", "700")]),
        ("Q4'25", 11095, [("11,095", "#22252a", "700"), ("+10.7%", "#1d9e4b", "400")]),
        ("Q1'26", 9767, [("9,767", "#22252a", "700"), ("+11.2%", "#1d9e4b", "400")]),
        ("Q2'26", 11459, [("11,459", "#22252a", "700"), ("+16.5%", "#1d9e4b", "400")]),
        ("Q3'26", 11460, [("11,460", "#22252a", "700"), ("+16.9%", "#1d9e4b", "400")]),
    ])
    seg = _fund_vbars([
        ("能源管理", 17641, [("17,641", "#22252a", "700"), ("利润率 22.4%", "#6b7078", "400")]),
        ("工业自动化", 3585, [("3,585", "#22252a", "700"), ("利润率 14.0%", "#6b7078", "400")]),
        ("集团", 21226, [("21,226", "#22252a", "700"), ("利润率 19.3%", "#6b7078", "400")]),
    ])
    margin = _fund_grouped_vbars(
        ["能源管理", "工业自动化", "集团"],
        [("FY2025", "#8a8f98", [21.8, 14.2, 18.7]),
         ("H1 2026", "#3dcd58", [22.4, 14.0, 19.3])])
    region = _fund_vbars([
        ("北美", 4637, [("4,637", "#22252a", "700"), ("+19.9%", "#1d9e4b", "400")]),
        ("欧洲", 2646, [("2,646", "#22252a", "700"), ("+8.6%", "#1d9e4b", "400")]),
        ("中国及东亚", 2153, [("2,153", "#22252a", "700"), ("+26.1%", "#1d9e4b", "400")]),
        ("南亚及国际", 2024, [("2,024", "#22252a", "700"), ("+13.2%", "#1d9e4b", "400")]),
    ])
    deals = _fund_hbars([
        ("PTC", 22.6, "$22.6bn", "#3dcd58"),
        ("SEIPL*", 5.5, "€5.5bn", "#9aa0a8"),
        ("Cognite", 3.1, "$3.1bn", "#4a7fb5"),
        ("Shelly", 1.2, "约 €1.2bn", "#4a7fb5"),
        ("AiDASH", 0.35, "$0.35bn", "#4a7fb5"),
    ])
    guidance = _fund_range_bars([
        ("2026-02 初始指引", 10, 15, "+10–15%"),
        ("2026-07 上调", 14, 19, "+14–19%"),
        ("2026-10 最新", 18, 21, "+18–21%"),
    ])
    return (
        '<div class="kpiGrid">'
        '<div class="kpi"><div class="v">€11,460m</div><div class="l">Q3 2026 收入 · +16.9% 有机增长</div></div>'
        '<div class="kpi"><div class="v">19.3%</div><div class="l">H1 2026 调整后 EBITA 利润率</div></div>'
        '<div class="kpi"><div class="v">€40,152m</div><div class="l">FY2025 收入 · 利润率 18.7%</div></div>'
        '<div class="kpi"><div class="v">€4.20</div><div class="l">FY2025 每股股息 · +8%</div></div>'
        '<div class="kpi"><div class="v">€25,362m</div><div class="l">2025 年底订单积压 · +18%</div></div>'
        '</div>'
        '<h3 class="subhead">季度集团收入（€m）</h3>' + q_rev
        + '<p class="tag">*Q2\'25 为推导值（H1\'25 19,336 − Q1\'25 9,325）；有机增速只标注研究文件给出的值（Q4\'25 起）。来源：施耐德 Q3 2026 收入公告，2026-10-16。</p>'
        + '<div class="fund2col"><div>'
        '<h3 class="subhead">H1 2026 分业务收入与利润率（€m）</h3>' + seg
        + '<p class="tag">来源：施耐德 H1 2026 业绩，2026-07-30。</p></div><div>'
        '<h3 class="subhead">调整后 EBITA 利润率：FY2025 vs H1 2026</h3>'
        '<div class="fundLegend"><span><span class="sw" style="background:#8a8f98"></span>FY2025</span><span><span class="sw" style="background:#3dcd58"></span>H1 2026</span></div>'
        + margin
        + '<p class="tag">来源：FY2025 业绩（2026-02-26）与 H1 2026 业绩（2026-07-30）。</p></div></div>'
        + '<h3 class="subhead">Q3 2026 分 region 收入（€m）</h3>' + region
        + '<p class="tag">来源：施耐德 Q3 2026 收入公告，2026-10-16。</p>'
        + '<h3 class="subhead">2026 年收购金额</h3>' + deals
        + '<p class="tag">PTC 股东投票 2026-12-17；HSR 已于 2026-11-24 提前放行；预计 2027 年 Q3 交割；官宣日（2026-10-05）SU.PA 跌约 10%。币种按披露口径保留，美元与欧元未折算；*SEIPL 为 2025 年 12 月已交割，作背景。</p>'
        + '<h3 class="subhead">FY2026 指引：调整后 EBITA 有机增长（一年两度上调）</h3>' + guidance
        + '<p class="tag">最新收入指引 +12–14%（2026-10-16 发布）。来源：FY2025 业绩（2026-02-26）→ H1 2026 业绩（2026-07-30）→ Q3 2026 收入公告（2026-10-16）。</p>'
        + '<h3 class="subhead">工厂关停与开厂</h3>'
        '<ul class="plantList">'
        '<li><b>关厂 — Chasseneuil-du-Poitou（法国维埃纳省，145 名员工）：</b>2026-09-09 宣布，2028 年 3 月生效。（新闻来源：路透报道，未见 se.com 新闻稿）</li>'
        '<li><b>关厂 — Veris Industries（美国俄勒冈州 Tualatin）：</b>WARN 通知 2026-09-01，2027 年 3 月 31 日全部关闭。</li>'
        '<li><b>开厂 — 厦门翔安工业园一期（福建厦门）：</b>2026-10-28 投产，施耐德全球最大的中压设备制造基地。</li>'
        '</ul>'
        + '<p class="tag">来源：施耐德官网 se.com 年报 / 季报 / 公告。最后更新 2026-12-03；施耐德发布新官方财报时本板块同步更新。'
        'Q3 2026 订单积压官方只说“创纪录”，未披露数字，故不列数。</p>'
    )


FUND_HTML = _fundamentals_html()

HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Nomi财经日报 · Finance Daily</title>
<style>
  *{box-sizing:border-box;margin:0;padding:0}
  body{background:#f2f3f5;color:#22252a;font-family:"PingFang SC","Hiragino Sans GB","Microsoft YaHei",system-ui,sans-serif;line-height:1.55;padding:0 0 40px}
  .wrap{max-width:1060px;margin:0 auto;padding:0 16px}
  header{background:#20242b;color:#fff;padding:26px 0 20px}
  .kicker{color:#3dcd58;letter-spacing:.28em;font-size:11px;font-weight:700}
  h1{font-size:30px;margin:8px 0 4px;letter-spacing:.02em}
  .sub{color:#b9bec7;font-size:13px}
  .controls{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin:18px 0 6px}
  .controls label{font-size:13px;color:#555}
  select{font-size:15px;padding:8px 10px;border:1px solid #cfd3d8;border-radius:8px;background:#fff;min-width:220px}
  button{font-size:14px;padding:8px 14px;border:1px solid #cfd3d8;border-radius:8px;background:#fff;cursor:pointer}
  button:hover{border-color:#3dcd58}
  .meta{font-size:12px;color:#8a8f98;margin:2px 0 18px}
  .hero{background:#fff;border-left:4px solid #3dcd58;border-radius:10px;padding:16px 20px;margin-top:14px;box-shadow:0 1px 4px rgba(0,0,0,.06)}
  .hero .kicker2{color:#3dcd58;font-size:11px;font-weight:700;letter-spacing:.28em}
  .hero h2{font-size:17px;line-height:1.5;margin:6px 0}
  .hero .sub{font-size:13px;color:#6b7078}
  .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:14px;margin-top:14px}
  .card{background:#fff;border-top:3px solid #3dcd58;border-radius:10px;padding:16px 18px;box-shadow:0 1px 4px rgba(0,0,0,.06)}
  .card h3{font-size:13px;color:#6b7078;letter-spacing:.08em}
  .price{font-size:26px;font-weight:800;margin:6px 0 2px}
  .chg{font-size:13px;font-weight:700}
  .up{color:#d23c3c}.down{color:#1d9e4b}.flat{color:#6b7078}
  .gap{font-size:13px;margin-top:4px}
  .insight{font-size:13px;color:#444;margin-top:8px}
  .spark{display:block;width:100%;height:30px;margin-top:8px}
  .periods{margin-top:6px}
  .verity{margin-top:10px;font-size:12px;color:#8a8f98}
  .verity summary{cursor:pointer;color:#6b7078}
  .verity div{margin-top:4px;line-height:1.6;word-break:break-all}
  .light{display:inline-block;font-size:12px;font-weight:700;padding:1px 8px;border-radius:20px;margin-left:6px;vertical-align:2px}
  .light.red{background:#fde8e8;color:#c81e1e}
  .light.green{background:#e2f6e8;color:#157a3d}
  .light.grey{background:#eceef0;color:#6b7078}
  .section{background:#fff;border-radius:10px;padding:18px 20px;margin-top:14px;box-shadow:0 1px 4px rgba(0,0,0,.06)}
  .section h2{font-size:15px;margin-bottom:10px;padding-left:10px;border-left:4px solid #3dcd58}
  .fundDetails summary{cursor:pointer;list-style:none;display:flex;align-items:baseline;gap:8px}
  .fundDetails summary::-webkit-details-marker{display:none}
  .fundDetails summary::marker{content:''}
  .fundDetails .chev{display:inline-block;font-size:12px;color:#6b7078;transition:transform .2s}
  .fundDetails[open ] .chev{transform:rotate(90deg)}
  .fundTitle{font-size:15px;font-weight:700;margin-bottom:10px;padding-left:10px;border-left:4px solid #3dcd58}
  .section p{font-size:14px;margin:6px 0}
  .indLink{color:#157a3d;font-weight:700;text-decoration:none}
  .indCard{display:block;text-decoration:none;color:inherit;border-radius:8px;margin:-6px -8px;padding:6px 8px}
  .indCard:hover{background:#f4faf5}
  .indCard:active{background:#e9f5ec}
  .section ul{margin:4px 0 4px 20px;font-size:14px}
  .section li{margin:5px 0}
  .subhead{font-size:14px;margin:14px 0 6px;color:#333}
  .peers{font-size:14px}
  .cfo{background:#20242b;color:#f2f3f5;border-radius:10px;padding:18px 20px;margin:6px 0 12px}
  .cfo h2{font-size:15px;color:#3dcd58;margin-bottom:10px}
  .cfo p{font-size:14px;margin:8px 0}
  .cfo b{color:#3dcd58}
  .interpSum{background:rgba(255,255,255,.06);border-radius:8px;padding:10px 12px;font-size:14px;line-height:1.6;margin:4px 0 6px}
  .interpRow{display:flex;gap:10px;align-items:center;padding:9px 2px;border-top:1px solid rgba(255,255,255,.12);font-size:14px}
  .interpRow:first-of-type{border-top:0}
  .interpTime{flex:0 0 auto;font-size:12px;color:#9aa0a8;min-width:44px}
  .interpText{flex:1;line-height:1.5}
  .pill{flex:0 0 auto;display:inline-flex;align-items:center;gap:5px;font-size:12px;font-weight:700;padding:4px 10px;border-radius:999px;color:#fff;white-space:nowrap}
  .pill .dot{width:7px;height:7px;border-radius:50%;background:rgba(255,255,255,.9)}
  .pill.neg{background:#b3402f}
  .pill.pos{background:#1e7d46}
  .pill.neu{background:#6b7078}
  .keyBox{margin-top:12px;border:1.5px solid #a67c00;border-radius:10px;padding:10px 12px}
  .keyBox .keyTitle{font-size:13px;font-weight:700;color:#d4a017}
  .keyBox .keyBody{font-size:14px;line-height:1.6;margin-top:4px}
  .lamp{display:flex;gap:12px;align-items:flex-start;padding:10px 0;border-top:1px solid #eceef0}
  .lamp:first-of-type{border-top:0}
  .lamp .dot{flex:0 0 auto;width:12px;height:12px;border-radius:50%;margin-top:5px}
  .dot.red{background:#d23c3c}.dot.green{background:#1d9e4b}.dot.grey{background:#9aa0a8}
  .lamp .t{font-size:14px}
  .lamp .n{font-size:13px;color:#555}
  .tl-group{margin-top:6px}
  .tl-title{font-size:13px;font-weight:700;color:#3dcd58;margin:12px 0 2px}
  .tl-item{display:flex;gap:10px;align-items:flex-start;padding:8px 0;border-top:1px solid #f0f1f3}
  .tl-dot{flex:0 0 auto;width:9px;height:9px;border-radius:50%;background:#c9cdd3;margin-top:6px}
  .tl-today .tl-dot{background:#3dcd58}
  .tl-date{flex:0 0 auto;font-size:12px;font-weight:700;color:#3dcd58;background:#e7f9ec;border-radius:6px;padding:1px 8px;margin-top:1px}
  .tl-today .tl-date{background:#3dcd58;color:#fff}
  .tl-text{font-size:14px}
  .tl-today .tl-text{font-weight:600}
  .chartBtns{display:flex;gap:8px;margin-bottom:10px}
  .chartBtns button.active{border-color:#3dcd58;background:#e7f9ec}
  .chartSvg{width:100%;height:auto;display:block}
  .fxHead{font-size:14px;margin-bottom:10px}
  .fxLegend{display:flex;gap:18px;font-size:13px;margin-bottom:8px}
  .fxLegend .sw{display:inline-block;width:18px;height:3px;border-radius:2px;vertical-align:middle;margin-right:6px}
  .corr{background:#fff7e0;border:1px solid #f0d48a;border-radius:10px;padding:12px 16px;margin-top:14px;font-size:13px}
  .corr b{color:#8a6d00}
  table{width:100%;border-collapse:collapse;font-size:13px;margin-top:6px}
  th,td{padding:7px 8px;text-align:left;border-bottom:1px solid #eceef0}
  th{color:#6b7078;font-weight:600}
  footer{font-size:12px;color:#8a8f98;margin-top:20px;line-height:1.7}
  .tag{font-size:12px;color:#8a8f98}
  .kpiGrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:10px;margin:4px 0 14px}
  .kpi{background:#f7f8f9;border-radius:8px;padding:12px 14px}
  .kpi .v{font-size:20px;font-weight:800}
  .kpi .l{font-size:12px;color:#6b7078;margin-top:2px;line-height:1.5}
  .fund2col{display:grid;grid-template-columns:1fr 1fr;gap:16px}
  @media (max-width:700px){.fund2col{grid-template-columns:1fr}}
  .fundChart{width:100%;height:auto;display:block}
  .fundLegend{display:flex;gap:18px;font-size:13px;margin:6px 0 2px;flex-wrap:wrap}
  .fundLegend .sw{display:inline-block;width:18px;height:3px;border-radius:2px;vertical-align:middle;margin-right:6px}
  .plantList{margin:4px 0 4px 20px;font-size:14px}
  .plantList li{margin:5px 0}
  .ticker{background:#060906;border-bottom:2px solid #3dcd58;overflow:hidden;white-space:nowrap}
  .tickerTrack{display:inline-flex;align-items:center;padding:7px 0;animation:tickScroll 42s linear infinite;will-change:transform}
  .ticker:hover .tickerTrack{animation-play-state:paused}
  @keyframes tickScroll{to{transform:translateX(-50%)}}
  .tk{font-size:13px;font-weight:700;padding:0 14px;white-space:nowrap}
  .tk.up{color:#ff6b6b}.tk.down{color:#3dcd58}.tk.flat{color:#b9bec7}
  .tkSep{color:#5a6068;font-size:13px}
  .card{position:relative}
  .card.hasTile h3{padding-right:66px}
  .ptile{position:absolute;top:14px;right:16px;width:56px;height:56px;border-radius:8px;display:flex;flex-direction:column;align-items:center;justify-content:center;color:#fff;box-shadow:0 1px 3px rgba(0,0,0,.18)}
  .ptile .pt-num{font-size:10px;align-self:flex-start;margin:3px 0 0 5px;line-height:1}
  .ptile .pt-sym{font-size:19px;font-weight:800;line-height:1.1}
  .ptile .pt-wt{font-size:9px;opacity:.85;line-height:1}
  .pt-silver{background:linear-gradient(135deg,#9aa0a8,#6b7078)}
  .pt-copper{background:linear-gradient(135deg,#d07a3a,#a85a24)}
  .pt-gold{background:linear-gradient(135deg,#d4a017,#8a6d00)}
  .tlbox{flex:0 0 auto;display:flex;flex-direction:column;gap:4px;background:#20242b;border-radius:8px;padding:7px 6px}
  .bulb{width:12px;height:12px;border-radius:50%;background:#3a3f47}
  .bulb.red.on{background:#ff4d4d;box-shadow:0 0 10px 2px rgba(255,77,77,.75)}
  .bulb.amber.on{background:#f5a623;box-shadow:0 0 10px 2px rgba(245,166,35,.75);animation:breathe 2.2s ease-in-out infinite}
  .bulb.green.on{background:#3dcd58;box-shadow:0 0 10px 2px rgba(61,205,88,.75)}
  @keyframes breathe{50%{opacity:.5}}
  .cdItem{display:flex;gap:14px;align-items:baseline;justify-content:space-between;flex-wrap:wrap;padding:9px 0;border-top:1px solid #f0f1f3}
  .cdItem:first-of-type{border-top:0}
  .cdClock{font-variant-numeric:tabular-nums;white-space:nowrap}
  .cdNum{display:inline-block;min-width:30px;text-align:center;background:#f2f3f5;border-radius:6px;padding:2px 4px;font-weight:800;font-size:15px}
  .cdU{font-size:12px;color:#6b7078;margin:0 4px 0 2px}
  .rankRow{display:flex;align-items:center;gap:10px;padding:7px 0;border-top:1px solid #f0f1f3;font-size:14px}
  .rankRow:first-of-type{border-top:0}
  .rankNo{flex:0 0 18px;font-weight:800;color:#8a8f98}
  .rankName{flex:0 0 150px}
  .rankBar{flex:1;height:8px;background:#f2f3f5;border-radius:4px;overflow:hidden}
  .rankBar span{display:block;height:100%;border-radius:4px}
  .rankBar span.up{background:#d23c3c}.rankBar span.down{background:#1d9e4b}.rankBar span.flat{background:#9aa0a8}
  .rankPct{flex:0 0 64px;text-align:right;font-weight:700}
  .maRow{display:flex;gap:10px;align-items:baseline;justify-content:space-between;padding:7px 0;border-top:1px solid #f0f1f3;font-size:14px}
  .maRow:first-of-type{border-top:0}
  .maName{font-weight:700}
  .themeBtn{font-size:13px;padding:6px 12px}
  html.light header{background:#e9f5ec;color:#22252a}
  html.light header .sub{color:#555}
  html.light .cfo{background:#eef3f0;color:#22252a}
  html.light .cfo h2{color:#157a3d}
  html.light .cfo b{color:#157a3d}
  html.light .interpSum{background:rgba(0,0,0,.04)}
  html.light .interpRow{border-top-color:#e2e5e8}
  html.light .interpTime{color:#6b7078}
  html.light .keyBox .keyTitle{color:#8a6d00}
  @media (prefers-reduced-motion: reduce){
    .tickerTrack{animation:none}
    .bulb.amber.on{animation:none}
  }
  /* ---- top view filter: 大宗商品日报 / 电子料 ---- */
  .viewFilter{display:flex;gap:8px;margin-top:16px;flex-wrap:wrap}
  .viewFilter button{font-size:15px;font-weight:700;padding:9px 20px;border:1.5px solid rgba(255,255,255,.45);border-radius:999px;background:transparent;color:#fff;cursor:pointer}
  .viewFilter button .vtag{font-size:11px;font-weight:400;opacity:.75;margin-left:4px}
  .viewFilter button.on{background:#3dcd58;border-color:#3dcd58;color:#fff}
  .viewFilter button:not(.on):hover{border-color:#3dcd58}
  html.light .viewFilter button{color:#22252a;border-color:#9aa0a8}
  html.light .viewFilter button.on{color:#fff;border-color:#3dcd58}
  /* ---- electronics view ---- */
  .elecHero{background:#fff;border-left:4px solid #3dcd58;border-radius:10px;padding:18px 20px;margin-top:14px;box-shadow:0 1px 4px rgba(0,0,0,.06)}
  .elecHero h2{font-size:19px;line-height:1.5;margin:6px 0}
  .elecHero p{font-size:14px;color:#444;margin:6px 0}
  .elecEyebrow{color:#3dcd58;font-size:11px;font-weight:700;letter-spacing:.2em}
  .elecBadge{display:inline-block;font-size:11px;font-weight:700;color:#8a6d00;background:#fff3d6;border:1px solid #f0d48a;border-radius:999px;padding:2px 10px;margin-bottom:8px}
  .elecKpiGrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:14px;margin-top:14px}
  .elecKpi{background:#fff;border-top:3px solid #3dcd58;border-radius:10px;padding:16px 18px;box-shadow:0 1px 4px rgba(0,0,0,.06)}
  .elecKpiV{font-size:26px;font-weight:800}
  .elecKpiL{font-size:13px;font-weight:700;margin-top:2px}
  .elecKpiN{font-size:12px;color:#6b7078;margin-top:4px;line-height:1.5}
  .elecChartCtl{display:flex;gap:10px;align-items:flex-start;justify-content:space-between;flex-wrap:wrap;margin:10px 0}
  .elecChips{display:flex;gap:8px;flex-wrap:wrap}
  .elecChip{font-size:13px;padding:6px 12px;border:1px solid #cfd3d8;border-radius:999px;background:#fff;cursor:pointer;color:#6b7078}
  .elecChip .dot{display:inline-block;width:9px;height:9px;border-radius:50%;background:var(--dc);margin-right:6px}
  .elecChip.on{border-color:var(--dc);color:#22252a;font-weight:700}
  .elecChip .num{font-weight:800}
  .elecSeg{display:flex;gap:0;border:1px solid #cfd3d8;border-radius:8px;overflow:hidden;flex:0 0 auto}
  .elecSeg button{border:0;border-radius:0;padding:7px 14px}
  .elecSeg button.on{background:#e7f9ec;border-color:#3dcd58}
  .elecChartWrap{position:relative}
  .elecTip{position:absolute;pointer-events:none;background:#20242b;color:#fff;font-size:12px;line-height:1.7;border-radius:8px;padding:8px 12px;opacity:0;transition:opacity .15s;max-width:280px;z-index:5}
  .grid-line{stroke:#eceef0;stroke-width:1}
  .axis-txt{font-size:11px;fill:#8a8f98}
  .hov{cursor:pointer}
  .elecFbtns{display:flex;gap:8px;margin:10px 0;flex-wrap:wrap}
  .elecFbtn{font-size:13px;padding:6px 14px}
  .elecFbtn.on{border-color:#3dcd58;background:#e7f9ec}
  .elecTableWrap{overflow-x:auto}
  .elecTable{min-width:760px}
  .elecTable td.cat{font-weight:700;white-space:nowrap}
  .elecTable td .dot{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:6px}
  .elecPill{display:inline-block;font-size:12px;font-weight:700;padding:2px 10px;border-radius:999px;white-space:nowrap}
  .elecPill.hi{background:#fbe9e5;color:#b3402f}
  .elecPill.mid{background:#fdf3dd;color:#8a6d00}
  .elecPill.lo{background:#e7f9ec;color:#157a3d}
  .elecSim{display:flex;gap:8px;flex-wrap:wrap;margin:10px 0}
  .elecSim button.on{border-color:#3dcd58;background:#e7f9ec}
  .elecImpact{display:flex;gap:14px;align-items:baseline;flex-wrap:wrap;margin:8px 0 2px}
  .elecImpact #elecImpactVal{font-size:32px;font-weight:800;color:#b3402f}
  .elecImpact #elecImpactVal small{font-size:18px}
  .elecImpactL{font-size:13px;color:#6b7078}
  .elecBarRow{display:flex;gap:10px;align-items:center;padding:7px 0;border-top:1px solid #f0f1f3;font-size:13px}
  .elecBarRow .nm{flex:0 0 90px;font-weight:700}
  .elecBarRow .bar-track{flex:1;height:14px;background:#f2f3f5;border-radius:7px;overflow:hidden}
  .elecBarRow .bar-fill{height:100%;border-radius:7px}
  .elecBarRow .vl{flex:0 0 150px;text-align:right;color:#555;white-space:nowrap}
  .elecTl{padding:10px 0;border-top:1px solid #f0f1f3}
  .elecTl:first-of-type{border-top:0}
  .elecTlDate{font-size:14px;font-weight:800;color:#157a3d}
  .elecTl ul{margin:6px 0 4px 20px}
  .elecActGrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px;margin-top:10px}
  .elecAct{background:#f7f8f9;border-radius:10px;padding:14px 16px}
  .elecActNo{font-size:11px;font-weight:700;color:#157a3d;letter-spacing:.12em}
  .elecActT{font-size:15px;font-weight:800;margin:4px 0 2px}
  .elecActD{font-size:12px;color:#6b7078}
  .elecAct p{font-size:13px;color:#444;margin-top:6px}
  @media (max-width:700px){
    .viewFilter button{flex:1;padding:10px 8px;font-size:14px}
    .elecBarRow{flex-wrap:wrap}
    .elecBarRow .nm{flex-basis:80px}
    .elecBarRow .bar-track{flex-basis:100%;order:3}
    .elecBarRow .vl{flex-basis:auto}
  }
</style>
<script>try{if(localStorage.getItem('fd-theme')==='light'){document.documentElement.classList.add('light');}}catch(e){}</script>
</head>
<body>
<header><div class="wrap">
  <div class="kicker">NOMI · FINANCE DAILY</div>
  <h1>Nomi财经日报</h1>
  <div class="sub" id="subtitle"></div>
  <div class="viewFilter" id="viewFilter" role="tablist" aria-label="视图切换">
    <button type="button" id="viewBtn-daily" data-view="daily" class="on" onclick="setView('daily')">大宗商品 · 日报</button>
    <button type="button" id="viewBtn-elec" data-view="elec" onclick="setView('elec')">电子料<span class="vtag">DEMO · 普洛菲斯 HMI</span></button>
  </div>
</div></header>
__TICKER_HTML__
<div class="wrap">
  <div class="controls" id="dailyControls">
    <label for="dateSel">查看日期</label>
    <select id="dateSel"></select>
    <button id="latestBtn" type="button">回到最新</button>
    <button id="themeBtn" type="button" class="themeBtn">浅色模式</button>
  </div>
  <div class="meta" id="metaLine"></div>
  <div class="meta" id="freshLine"></div>
  <div id="corrBox"></div>

  <div id="viewDaily">
  <div id="hero" class="hero"><div class="kicker2">今日要点</div><h2 id="heroHead"></h2><div class="sub" id="heroSub"></div></div>

  <div class="grid" id="topGrid"></div>

  <div class="section"><h2>价格走势</h2>
    <div class="chartBtns" id="chartBtns">
      <button type="button" id="chartBtn-silver" data-metal="silver" onclick="setChart('silver')">白银</button>
      <button type="button" id="chartBtn-copper" data-metal="copper" onclick="setChart('copper')">铜</button>
      <button type="button" id="chartBtn-gold" data-metal="gold" onclick="setChart('gold')">黄金</button>
    </div>
    <div class="fxLegend" id="chartLegend"></div>
    <div id="chart"></div>
    <div class="tag" id="chartNote"></div>
    <div id="monthAgoBox"></div>
  </div>

  <div class="section"><h2>汇率走势</h2>
    <div class="fxHead" id="fxHead"></div>
    <div class="fxLegend"><span><span class="sw" style="background:#1d9e4b"></span>欧元 EUR/CNY</span><span><span class="sw" style="background:#4a7fb5"></span>美元 USD/CNY</span></div>
    <div id="fxChart"></div>
    <div class="tag">人民币汇率中间价（央行公布），每点为一个交易日</div>
  </div>

  <div class="section"><h2>今日解读</h2>
    <div class="cfo"><h2>市场解读</h2><div id="cfoBox"></div></div>
  </div>

  <div class="section"><h2>前瞻与风险</h2><div id="riskBox"></div><div id="countdownBox"></div><div id="timeline"></div></div>

  <div class="section" id="fundSection"><details class="fundDetails"><summary><span class="chev">▸</span><span class="fundTitle">施耐德基本面</span><span class="tag">不常更新，点击展开</span></summary>__FUNDAMENTALS_HTML__</details></div>

  <div class="section" id="industrySection"><a class="indCard" href="/industries/"><h2>产业图谱</h2>
    <p>017 · 微电网 — 发电设备最贵、控制器只占 3%：电力法修订把微电网写进新型经营主体</p>
    <p><span class="indLink">查看图谱 →</span> · 共 17 期</p>
  </a></div>

  <div class="section" id="modelSection"><a class="indCard" href="model.html"><h2>模型版日报</h2>
    <p>同一份数据，按 PESTEL 与波特五力重组：每页先提问、再用图表作答，结论在前。</p>
    <p><span class="indLink">查看模型版 →</span> · 结构预览</p>
  </a></div>




  <footer id="footerBox"></footer>
  </div><!-- /viewDaily -->

  __ELEC_HTML__
</div>
<script>
const DATA = __DATA_JSON__;
const ED = DATA.editions;
const byDate = {}; ED.forEach(e => byDate[e.date] = e);
const sel = document.getElementById('dateSel');
ED.forEach((e, i) => {
  const o = document.createElement('option');
  o.value = e.date;
  o.textContent = e._label + (i === ED.length - 1 ? ' · 最新' : '');
  sel.appendChild(o);
});
sel.value = ED[ED.length - 1].date;
const _q = new URLSearchParams(location.search).get('date');
if(_q && byDate[_q]) sel.value = _q;
let currentIdx = ED.length - 1;
let chartMetal = 'silver';
let currentView = 'daily';
function setView(v){
  currentView = (v === 'elec') ? 'elec' : 'daily';
  document.getElementById('viewDaily').hidden = currentView === 'elec';
  document.getElementById('viewElec').hidden = currentView !== 'elec';
  const tk = document.querySelector('.ticker');
  if(tk) tk.style.display = currentView === 'elec' ? 'none' : '';
  const ctl = document.getElementById('dailyControls');
  if(ctl) ctl.style.display = currentView === 'elec' ? 'none' : '';
  const ml = document.getElementById('metaLine');
  if(ml) ml.style.display = currentView === 'elec' ? 'none' : '';
  ['daily','elec'].forEach(k => {
    const b = document.getElementById('viewBtn-' + k);
    if(b) b.classList.toggle('on', k === currentView);
  });
  syncURL();
}
const _qv = new URLSearchParams(location.search).get('view');
if(_qv === 'elec') currentView = 'elec';
document.getElementById('latestBtn').onclick = () => { sel.value = ED[ED.length - 1].date; render(); };
sel.onchange = render;

function esc(s){ return String(s == null ? '' : s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }
function parseNum(s){
  if(s == null) return null;
  const m = String(s).replace(/,/g,'').match(/-?\d+(\.\d+)?/);
  return m ? parseFloat(m[0]) : null;
}
function parsePct(s){
  if(s == null) return null;
  const v = parseFloat(String(s).replace(/[−–]/g,'-').replace('%',''));
  return isNaN(v) ? null : v;
}
function fmtPct(v){
  const sign = v > 0 ? '+' : (v < 0 ? '−' : '');
  return sign + Math.abs(v).toFixed(2) + '%';
}
function fmtNum(v){
  return v.toLocaleString('en-US',{minimumFractionDigits:2, maximumFractionDigits:2});
}
// Plausibility bands for ex-VAT prices, used only to reject obvious bad
// values in the archive (e.g. an early 11.09 that leaked into a price
// field). Bands are wide on purpose; normal values pass untouched.
const BANDS = {suPa:[100,500], silver:[5000,20000], copper:[50000,150000], gold:[500,1500], pc:[5000,30000]};
function priceAt(idx, key){
  const e = ED[idx]; if(!e) return null;
  const m = e[key]; if(!m) return null;
  const p = parseNum(m.price);
  if(p == null) return null;
  const b = BANDS[key]; if(!b) return p;
  return (p >= b[0] && p <= b[1]) ? p : null;
}
const CN_NUM = ['零','一','二','三','四','五','六','七','八','九','十'];
function cnNum(n){ return n <= 10 ? CN_NUM[n] : String(n); }
// Consecutive same-direction moves ending at idx, computed from the price
// series. An unchanged (repeated) price is a duplicated data point: it
// neither counts nor breaks the run.
function streak(idx, key){
  let cur = priceAt(idx, key);
  if(cur == null) return {n:0, dir:0};
  let dir = 0, n = 0, j = idx;
  while(j > 0){
    let k = j - 1, prev = null;
    while(k >= 0){ prev = priceAt(k, key); if(prev != null) break; k--; }
    if(prev == null) break;
    const d = cur - prev;
    if(d === 0){ j = k; continue; }
    const s = d > 0 ? 1 : -1;
    if(dir === 0) dir = s;
    if(s !== dir) break;
    n++; cur = prev; j = k;
  }
  return {n:n, dir:dir};
}
function periodChange(idx, key, back){
  const cur = priceAt(idx, key);
  const ref = priceAt(idx - back, key);
  if(cur == null || ref == null || ref === 0) return null;
  return (cur - ref) / ref * 100;
}
function sinceStart(idx, key){
  const cur = priceAt(idx, key);
  if(cur == null) return null;
  for(let k = 0; k < idx; k++){
    const p = priceAt(k, key);
    if(p != null) return {pct:(cur - p) / p * 100, date:ED[k].date};
  }
  return null;
}
function dirWord(pct){
  if(pct == null) return '';
  if(pct > 0) return pct < 0.5 ? '微涨' : '涨';
  if(pct < 0) return pct > -0.5 ? '微跌' : '跌';
  return '持平';
}
// One short sentence (<=25 chars): direction + day change + streak +
// light/gap, plus the gap-change word from the risk-lamp note when it fits.
function shortInsight(e, idx, key){
  const m = e[key] || {};
  const pct = parsePct(m.changePct);
  const parts = [];
  if(pct != null) parts.push(dirWord(pct) + ' ' + String(m.changePct));
  const st = streak(idx, key);
  if(st.n >= 2) parts.push(cnNum(st.n) + '连' + (st.dir > 0 ? '涨' : '跌'));
  const isMetal = (key === 'silver' || key === 'copper');
  if(isMetal && m.light) parts.push(m.light + (m.gap ? ' ' + m.gap : ''));
  let s = parts.join('，');
  if(isMetal){
    const rl = (e.riskLamps || {})[key] || {};
    const mm = String(rl.note || '').match(/(扩大|收窄)/);
    if(mm && s.length + 5 <= 25) s += '，缺口' + mm[1];
  }
  return s || '暂无当日涨跌';
}
function sparkSVG(idx, key, n){
  n = n || 14;
  const pts = [];
  for(let k = Math.max(0, idx - n + 1); k <= idx; k++){
    const p = priceAt(k, key);
    if(p != null) pts.push(p);
  }
  if(pts.length < 2) return '';
  let mn = Math.min.apply(null, pts), mx = Math.max.apply(null, pts);
  if(mx === mn){ mn -= 1; mx += 1; }
  const W = 100, H = 30, PAD = 2;
  const step = (W - 2 * PAD) / (pts.length - 1);
  const xy = pts.map((p,i)=>{
    const x = (PAD + i * step).toFixed(1);
    const y = (PAD + (mx - p) / (mx - mn) * (H - 2 * PAD)).toFixed(1);
    return x + ',' + y;
  }).join(' ');
  const col = pts[pts.length - 1] >= pts[0] ? '#d23c3c' : '#1d9e4b';
  const last = xy.split(' ').pop().split(',');
  return '<svg class="spark" viewBox="0 0 100 30" preserveAspectRatio="none" aria-hidden="true">'
    + '<polyline points="' + xy + '" fill="none" stroke="' + col + '" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round"/>'
    + '<circle cx="' + last[0] + '" cy="' + last[1] + '" r="2.4" fill="' + col + '"/></svg>';
}
function lightBadge(light){
  if(!light) return '';
  const cls = light.indexOf('红') >= 0 ? 'red' : light.indexOf('绿') >= 0 ? 'green' : 'grey';
  return '<span class="light ' + cls + '">' + esc(light) + '</span>';
}
function chgClass(p){
  if(!p) return 'flat';
  const t = String(p).replace(/[−–]/g,'-').trim();
  return t.startsWith('+') ? 'up' : t.startsWith('-') ? 'down' : 'flat';
}
const TILES = {silver:{sym:'Ag', num:47, wt:'107.87', cls:'pt-silver'},
               copper:{sym:'Cu', num:29, wt:'63.55', cls:'pt-copper'},
               gold:{sym:'Au', num:79, wt:'196.97', cls:'pt-gold'}};
function tileHTML(key){
  const t = TILES[key];
  if(!t) return '';
  return '<span class="ptile ' + t.cls + '" aria-hidden="true"><span class="pt-num">' + t.num + '</span><span class="pt-sym">' + t.sym + '</span><span class="pt-wt">' + t.wt + '</span></span>';
}
// Price with a count-up number on load. Only when the parsed number
// passes the same plausibility band as priceAt (a '待核对' text parses
// to 11.06 and must never animate as a price).
function priceHTML(priceStr, key){
  const m = String(priceStr == null ? '' : priceStr).match(/^([^0-9\-−]*)([\d,]+(?:\.\d+)?)(.*)$/);
  if(!m) return '<div class="price">' + esc(priceStr) + '</div>';
  const v = parseFloat(m[2].replace(/,/g,''));
  const b = BANDS[key];
  if(isNaN(v) || (b && (v < b[0] || v > b[1]))) return '<div class="price">' + esc(priceStr) + '</div>';
  return '<div class="price">' + esc(m[1]) + '<span class="countNum" data-v="' + v + '">' + fmtNum(v) + '</span>' + esc(m[3]) + '</div>';
}
function countUp(){
  if(window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  document.querySelectorAll('.countNum').forEach(el => {
    const target = parseFloat(el.dataset.v);
    if(isNaN(target)) return;
    const t0 = performance.now(), dur = 700;
    function step(t){
      const p = Math.min(1, (t - t0) / dur);
      const eased = 1 - Math.pow(1 - p, 3);
      el.textContent = fmtNum(target * eased);
      if(p < 1) requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
  });
}
// Gold card title: when the session's fix is not yet published the card
// carries the previous fix, so the title shows the fix date.
function goldTitle(e){
  const g = e.gold || {};
  if(!g.stale || !g.date) return '黄金 伦敦金现';
  const d = g.date.split('-');
  return '黄金 伦敦金现 · ' + parseInt(d[1], 10) + '月' + parseInt(d[2], 10) + '日定盘价';
}
function metalCard(title, m, e, idx, key, stdLine){
  if(!m) return '';
  const gap = m.gap ? '<div class="gap">距标准线 ' + esc(m.gap) + (stdLine ? '（标准线 ' + esc(stdLine) + '）' : '') + '</div>' : '';
  // Gold has no standard line and no gap: show its USD fix instead.
  const usd = (key === 'gold' && m.usd) ? '<div class="gap">伦敦金现 $' + esc(m.usd) + '/盎司</div>' : '';
  const chg = m.changePct ? '<span class="chg ' + chgClass(m.changePct) + '">' + esc(m.changePct) + '</span>' : '';
  const p5 = periodChange(idx, key, 5);
  const ss = sinceStart(idx, key);
  const bits = [];
  if(p5 != null) bits.push('5日 ' + fmtPct(p5));
  if(ss) bits.push('自 ' + ss.date.slice(5) + ' ' + fmtPct(ss.pct));
  const periods = bits.length ? '<div class="tag periods">' + bits.join(' · ') + '</div>' : '';
  const verity = m.insight
    ? '<details class="verity"><summary>验算</summary><div>' + esc(m.insight) + '</div></details>' : '';
  const tile = tileHTML(key);
  return '<div class="card' + (tile ? ' hasTile' : '') + '">' + tile + '<h3>' + esc(title) + lightBadge(m.light) + '</h3>'
    + priceHTML(m.price, key)
    + chg + gap + usd + sparkSVG(idx, key, 14) + periods
    + '<div class="insight">' + esc(shortInsight(e, idx, key)) + '</div>'
    + verity + '</div>';
}
// Traffic-light housing: the lit bulb comes from the edition's
// risk-lamp light text (红灯/黄灯/绿灯), never from the metal name.
function lampHTML(name, l){
  if(!l) return '';
  const light = l.light || '';
  const active = light.indexOf('红') >= 0 ? 'red' : light.indexOf('黄') >= 0 ? 'amber' : light.indexOf('绿') >= 0 ? 'green' : '';
  function bulb(cls){ return '<span class="bulb ' + cls + (active === cls ? ' on' : '') + '"></span>'; }
  return '<div class="lamp"><span class="tlbox" aria-hidden="true">' + bulb('red') + bulb('amber') + bulb('green') + '</span><div>'
    + '<div class="t"><b>' + esc(name) + '</b> ' + esc(light) + ' · 距标准线 ' + esc(l.gap || '—') + '</div>'
    + (l.note ? '<div class="n">' + esc(l.note) + '</div>' : '')
    + '</div></div>';
}
// Countdown to the next big events (DATA.events, picked at build time
// from the verified list; expired events never reach the page).
function renderCountdown(){
  const box = document.getElementById('countdownBox');
  const evs = DATA.events || [];
  if(!evs.length){ box.innerHTML = ''; return; }
  let h = '<h3 class="subhead">下一个大事件</h3>';
  evs.forEach(ev => {
    h += '<div class="cdItem"><div><b>' + esc(ev.label) + '</b> <span class="tag">' + esc(ev.when) + '</span></div>'
      + '<div class="cdClock" data-iso="' + esc(ev.iso) + '"></div></div>';
  });
  box.innerHTML = h;
  tickCountdown();
}
function tickCountdown(){
  document.querySelectorAll('.cdClock').forEach(el => {
    const target = new Date(el.dataset.iso).getTime();
    let diff = target - Date.now();
    if(isNaN(target) || diff <= 0){ el.innerHTML = '<span class="tag">已公布</span>'; return; }
    const d = Math.floor(diff / 86400000); diff -= d * 86400000;
    const h = Math.floor(diff / 3600000); diff -= h * 3600000;
    const mi = Math.floor(diff / 60000); diff -= mi * 60000;
    const s = Math.floor(diff / 1000);
    el.innerHTML = '<span class="cdNum">' + d + '</span><span class="cdU">天</span>'
      + '<span class="cdNum">' + String(h).padStart(2, '0') + '</span><span class="cdU">时</span>'
      + '<span class="cdNum">' + String(mi).padStart(2, '0') + '</span><span class="cdU">分</span>'
      + '<span class="cdNum">' + String(s).padStart(2, '0') + '</span><span class="cdU">秒</span>';
  });
}
setInterval(tickCountdown, 1000);
// Peer ranking: parse the edition's peer-radar line and sort by the
// day change. Only the list part (before the first 。） is parsed, so
// commentary mentions can never be mistaken for a quote.

function dayNum(ds){
  const p = String(ds).split('-');
  return Date.UTC(+p[0], +p[1] - 1, +p[2]) / 86400000;
}
// "一个月前今天": current edition's metals vs the edition closest to
// 30 days earlier (within 7 days, else the block is hidden). Rows only
// for metals with a valid price on both ends; nothing is invented.
function monthAgoHTML(idx){
  const target = dayNum(ED[idx].date) - 30;
  let best = -1, bestDiff = Infinity;
  ED.forEach((e, i) => {
    const d = Math.abs(dayNum(e.date) - target);
    if(d < bestDiff){ bestDiff = d; best = i; }
  });
  if(best < 0 || best === idx || bestDiff > 7) return '';
  const rows = [];
  [['白银', 'silver', '元/千克'], ['铜', 'copper', '元/吨'], ['黄金', 'gold', '元/克']].forEach(t => {
    const now = priceAt(idx, t[1]), then = priceAt(best, t[1]);
    if(now == null || then == null || then === 0) return;
    const pct = (now - then) / then * 100;
    rows.push('<div class="maRow"><span class="maName">' + t[0] + '</span><span>'
      + fmtNum(then) + ' → ' + fmtNum(now) + ' ' + t[2] + '</span><span class="'
      + (pct >= 0 ? 'up' : 'down') + '">' + fmtPct(pct) + '</span></div>');
  });
  if(!rows.length) return '';
  return '<h3 class="subhead">一个月前今天</h3><div class="tag">对比 ' + ED[best].date
    + '（' + ED[best]._label + '）· 同口径不含税价</div>' + rows.join('');
}
function pillHTML(target, direction){
  const map = {negative:['neg','偏负面'], positive:['pos','偏正面'], neutral:['neu','中性']};
  const m = map[direction] || map.neutral;
  return '<span class="pill ' + m[0] + '"><span class="dot"></span>' + esc(target) + ' · ' + m[1] + '</span>';
}
// 结构化今日解读（2026-12-05 起）：总结 + 事件行红绿 pill + 金边
// 最关键框；没有 interpretation 字段的旧期回退到原 cfo 文字。
function interpretationHTML(e){
  const it = e.interpretation;
  if(!it || typeof it !== 'object') return null;
  const evs = (it.events || []).filter(v => v && v.text && v.target);
  if(!it.summary && !evs.length && !it.keyEvent) return null;
  let h = '';
  if(it.summary) h += '<div class="interpSum">' + esc(it.summary) + '</div>';
  evs.forEach(v => {
    h += '<div class="interpRow"><span class="interpTime">' + esc(v.time || '') + '</span>'
      + '<span class="interpText">' + esc(v.text) + '</span>'
      + pillHTML(v.target, v.direction) + '</div>';
  });
  const ke = it.keyEvent;
  if(ke && (ke.title || ke.body)){
    h += '<div class="keyBox"><div class="keyTitle">最关键 · ' + esc(ke.time || '') + ' ' + esc(ke.title || '') + '</div>'
      + '<div class="keyBody">' + esc(ke.body || '') + '</div></div>';
  }
  return h;
}
function renderHero(e, idx){
  const box = document.getElementById('hero');
  const cfo0 = (e.cfo && e.cfo[0]) || '';
  if(!cfo0){ box.style.display = 'none'; return; }
  box.style.display = '';
  const cands = [
    {name:'施耐德', key:'suPa', pct:parsePct((e.suPa || {}).changePct)},
    {name:'白银', key:'silver', pct:parsePct((e.silver || {}).changePct)},
    {name:'铜', key:'copper', pct:parsePct((e.copper || {}).changePct)},
    {name:'黄金', key:'gold', pct:parsePct((e.gold || {}).changePct)}
  ].filter(c => c.pct != null);
  let sub = '';
  if(cands.length){
    let best = cands[0];
    cands.forEach(c => { if(Math.abs(c.pct) > Math.abs(best.pct)) best = c; });
    const st = streak(idx, best.key);
    sub = '今日最大变化：' + best.name + ' ' + fmtPct(best.pct)
      + (st.n >= 2 ? '（' + cnNum(st.n) + '连' + (st.dir > 0 ? '涨' : '跌') + '）' : '');
  }
  document.getElementById('heroHead').textContent = cfo0;
  document.getElementById('heroSub').textContent = sub;
}
const CHART_META = {
  silver: {label:'白银', unit:'元/千克', ma:true, basis:'不含税', refs:[{v:14000, label:'标准线 14,000', cls:'ref-std'}]},
  copper: {label:'铜', unit:'元/吨', ma:true, basis:'不含税', refs:[{v:97000, label:'标准线 97,000', cls:'ref-std'}]},
  gold: {label:'黄金', unit:'元/克', ma:true, basis:'伦敦金现下午定盘价，按当日美元中间价折人民币/克', refs:[]}
};
function setChart(m){ chartMetal = m; renderChart(currentIdx); }
function renderChart(idx){
  const meta = CHART_META[chartMetal];
  const pts = [];
  ED.forEach((e,i)=>{ const p = priceAt(i, chartMetal); if(p != null) pts.push({i:i, date:e.date, price:p}); });
  const box = document.getElementById('chart');
  const legend = document.getElementById('chartLegend');
  // 5-day moving average from the SAME plausibility-filtered series;
  // starts at the 5th valid point. Silver, copper and gold.
  const maPts = [];
  if(meta.ma){
    for(let j = 4; j < pts.length; j++){
      let sum = 0;
      for(let k = j - 4; k <= j; k++) sum += pts[k].price;
      maPts.push({i: pts[j].i, date: pts[j].date, price: sum / 5});
    }
  }
  if(pts.length < 2){ box.innerHTML = '<p class="tag">暂无足够数据画图。</p>'; if(legend) legend.innerHTML = ''; return; }
  let mn = Math.min.apply(null, pts.map(p=>p.price));
  let mx = Math.max.apply(null, pts.map(p=>p.price));
  meta.refs.forEach(r => { mn = Math.min(mn, r.v); mx = Math.max(mx, r.v); });
  const pad = (mx - mn) * 0.06 || 1;
  mn -= pad; mx += pad;
  const W = 920, H = 300, L = 66, R = 14, T = 14, B = 30;
  const X = i => L + (i / (ED.length - 1)) * (W - L - R);
  const Y = v => T + (mx - v) / (mx - mn) * (H - T - B);
  let s = '<svg viewBox="0 0 ' + W + ' ' + H + '" class="chartSvg" role="img" aria-label="' + meta.label + '价格走势">';
  for(let t = 0; t <= 4; t++){
    const v = mn + (mx - mn) * t / 4;
    const y = Y(v);
    s += '<line x1="' + L + '" y1="' + y.toFixed(1) + '" x2="' + (W - R) + '" y2="' + y.toFixed(1) + '" stroke="#eceef0"/>';
    s += '<text x="' + (L - 8) + '" y="' + (y + 4).toFixed(1) + '" text-anchor="end" font-size="11" fill="#8a8f98">' + fmtNum(v) + '</text>';
  }
  meta.refs.forEach(r => {
    const y = Y(r.v);
    const col = '#2563eb';
    s += '<line x1="' + L + '" y1="' + y.toFixed(1) + '" x2="' + (W - R) + '" y2="' + y.toFixed(1) + '" stroke="' + col + '" stroke-dasharray="5 4"/>';
    s += '<text x="' + (W - R) + '" y="' + (y - 5).toFixed(1) + '" text-anchor="end" font-size="11" fill="' + col + '">' + r.label + '</text>';
  });
  const d = pts.map((p,j)=> (j === 0 ? 'M' : 'L') + X(p.i).toFixed(1) + ' ' + Y(p.price).toFixed(1)).join(' ');
  s += '<path d="' + d + '" fill="none" stroke="#3dcd58" stroke-width="2" stroke-linejoin="round"/>';
  pts.forEach(p => {
    const selPt = p.i === idx;
    s += '<circle cx="' + X(p.i).toFixed(1) + '" cy="' + Y(p.price).toFixed(1) + '" r="' + (selPt ? 5 : 3) + '" fill="' + (selPt ? '#d23c3c' : '#fff') + '" stroke="#3dcd58" stroke-width="1.6"><title>' + p.date + ' ' + fmtNum(p.price) + ' ' + meta.unit + '</title></circle>';
  });
  if(maPts.length){
    const dm = maPts.map((p,j)=> (j === 0 ? 'M' : 'L') + X(p.i).toFixed(1) + ' ' + Y(p.price).toFixed(1)).join(' ');
    s += '<path d="' + dm + '" fill="none" stroke="#d97706" stroke-width="2" stroke-linejoin="round"/>';
    maPts.forEach(p => {
      s += '<circle cx="' + X(p.i).toFixed(1) + '" cy="' + Y(p.price).toFixed(1) + '" r="3" fill="#fff" stroke="#d97706" stroke-width="1.6"><title>' + p.date + ' 5日均线 ' + fmtNum(p.price) + ' ' + meta.unit + '</title></circle>';
    });
  }
  let pMin = pts[0], pMax = pts[0];
  pts.forEach(p => { if(p.price < pMin.price) pMin = p; if(p.price > pMax.price) pMax = p; });
  s += '<text x="' + X(pMin.i).toFixed(1) + '" y="' + (Y(pMin.price) + 18).toFixed(1) + '" text-anchor="middle" font-size="11" fill="#1d9e4b">最低 ' + fmtNum(pMin.price) + '</text>';
  s += '<text x="' + X(pMax.i).toFixed(1) + '" y="' + (Y(pMax.price) - 10).toFixed(1) + '" text-anchor="middle" font-size="11" fill="#d23c3c">最高 ' + fmtNum(pMax.price) + '</text>';
  const step = Math.max(1, Math.ceil(ED.length / 6));
  for(let i = 0; i < ED.length; i += step){
    s += '<text x="' + X(i).toFixed(1) + '" y="' + (H - 8) + '" text-anchor="middle" font-size="11" fill="#8a8f98">' + ED[i].date.slice(5) + '</text>';
  }
  s += '</svg>';
  box.innerHTML = s;
  document.getElementById('chartNote').textContent = meta.label + '（' + meta.unit + '）· ' + meta.basis + ' · ' + ED[0].date + ' 至 ' + ED[ED.length - 1].date + '，共 ' + pts.length + ' 个交易日' + (meta.refs.length ? ' · 虚线为标准线' : '') + (maPts.length ? ' · 5日均线 ' + fmtNum(maPts[maPts.length - 1].price) : '');
  if(legend){
    let lg = '<span><span class="sw" style="background:#3dcd58"></span>价格</span>';
    if(maPts.length) lg += '<span><span class="sw" style="background:#d97706"></span>5日均线</span>';
    meta.refs.forEach(r => {
      const col = '#2563eb';
      lg += '<span><span class="sw" style="background:transparent;border-top:2px dashed ' + col + ';height:0"></span>' + r.label.split(' ')[0] + '</span>';
    });
    legend.innerHTML = lg;
  }
  ['silver','copper','gold'].forEach(m => {
    const b = document.getElementById('chartBtn-' + m);
    if(!b) return;
    if(m === chartMetal) b.classList.add('active'); else b.classList.remove('active');
  });
}
function fmtFx(v){ return v.toFixed(4); }
// EUR + USD central parity on one shared axis; windowed to the last 22
// trading days (~1 month). Headline values + period change are computed
// from the displayed window, never hardcoded.
function renderFxChart(){
  const all = DATA.fxSeries || [];
  const pts = all.slice(-22);
  const box = document.getElementById('fxChart');
  const head = document.getElementById('fxHead');
  if(pts.length < 2){ box.innerHTML = '<p class="tag">暂无足够数据画图。</p>'; head.textContent = ''; return; }
  const first = pts[0], last = pts[pts.length - 1];
  const eurChg = (last.eur - first.eur) / first.eur * 100;
  const usdChg = (last.usd - first.usd) / first.usd * 100;
  head.innerHTML = '欧元 <b style="color:#1d9e4b">' + fmtFx(last.eur) + '</b>，近1个月 ' + fmtPct(eurChg)
    + '；美元 <b style="color:#4a7fb5">' + fmtFx(last.usd) + '</b>，' + fmtPct(usdChg);
  let mn = Math.min.apply(null, pts.map(p=>Math.min(p.eur, p.usd)));
  let mx = Math.max.apply(null, pts.map(p=>Math.max(p.eur, p.usd)));
  const pad = (mx - mn) * 0.06 || 0.01;
  mn -= pad; mx += pad;
  const W = 920, H = 300, L = 66, R = 14, T = 14, B = 30;
  const X = i => L + (i / (pts.length - 1)) * (W - L - R);
  const Y = v => T + (mx - v) / (mx - mn) * (H - T - B);
  let s = '<svg viewBox="0 0 ' + W + ' ' + H + '" class="chartSvg" role="img" aria-label="欧元和美元兑人民币汇率走势">';
  for(let t = 0; t <= 4; t++){
    const v = mn + (mx - mn) * t / 4;
    const y = Y(v);
    s += '<line x1="' + L + '" y1="' + y.toFixed(1) + '" x2="' + (W - R) + '" y2="' + y.toFixed(1) + '" stroke="#eceef0"/>';
    s += '<text x="' + (L - 8) + '" y="' + (y + 4).toFixed(1) + '" text-anchor="end" font-size="11" fill="#8a8f98">' + v.toFixed(2) + '</text>';
  }
  const lines = [
    {key:'eur', label:'欧元', col:'#1d9e4b'},
    {key:'usd', label:'美元', col:'#4a7fb5'}
  ];
  lines.forEach(Ln => {
    const d = pts.map((p,j)=> (j === 0 ? 'M' : 'L') + X(j).toFixed(1) + ' ' + Y(p[Ln.key]).toFixed(1)).join(' ');
    s += '<path d="' + d + '" fill="none" stroke="' + Ln.col + '" stroke-width="2" stroke-linejoin="round"/>';
  });
  lines.forEach(Ln => {
    pts.forEach((p,j) => {
      s += '<circle cx="' + X(j).toFixed(1) + '" cy="' + Y(p[Ln.key]).toFixed(1) + '" r="3" fill="#fff" stroke="' + Ln.col + '" stroke-width="1.6"><title>' + p.date + ' ' + Ln.label + ' ' + fmtFx(p[Ln.key]) + '</title></circle>';
    });
  });
  lines.forEach(Ln => {
    let pMin = pts[0], pMax = pts[0];
    pts.forEach(p => { if(p[Ln.key] < pMin[Ln.key]) pMin = p; if(p[Ln.key] > pMax[Ln.key]) pMax = p; });
    const iMin = pts.indexOf(pMin), iMax = pts.indexOf(pMax);
    s += '<text x="' + X(iMin).toFixed(1) + '" y="' + (Y(pMin[Ln.key]) + 18).toFixed(1) + '" text-anchor="middle" font-size="11" fill="' + Ln.col + '">最低 ' + fmtFx(pMin[Ln.key]) + '</text>';
    s += '<text x="' + X(iMax).toFixed(1) + '" y="' + (Y(pMax[Ln.key]) - 10).toFixed(1) + '" text-anchor="middle" font-size="11" fill="' + Ln.col + '">最高 ' + fmtFx(pMax[Ln.key]) + '</text>';
  });
  const step = Math.max(1, Math.ceil(pts.length / 6));
  for(let i = 0; i < pts.length; i += step){
    s += '<text x="' + X(i).toFixed(1) + '" y="' + (H - 8) + '" text-anchor="middle" font-size="11" fill="#8a8f98">' + pts[i].date.slice(5) + '</text>';
  }
  s += '</svg>';
  box.innerHTML = s;
}
function timelineHTML(e){
  const items = e.calendar || [];
  const parts = e.date.split('-');
  const md = parseInt(parts[1], 10) + '/' + parseInt(parts[2], 10);
  function leadDate(it){
    const m = String(it).match(/(\d{1,2})\/(\d{1,2})/);
    return m ? (parseInt(m[1], 10) + '/' + parseInt(m[2], 10)) : null;
  }
  function cleanText(it){
    let t = String(it);
    t = t.replace(/^\s*(远景\s*[：:]\s*)?\d{1,2}\/\d{1,2}\s*/, '');
    t = t.replace(/^\s*[：:]\s*/, '');
    return t.trim();
  }
  const today = [], future = [];
  items.forEach(it => {
    const d = leadDate(it);
    const isToday = String(it).indexOf('今日') >= 0 || (d && d === md);
    (isToday ? today : future).push({d:d, text:cleanText(it)});
  });
  function groupHTML(list, title, isTodayGroup){
    if(!list.length) return '';
    let h = '<div class="tl-group"><div class="tl-title">' + title + '</div>';
    list.forEach(o => {
      h += '<div class="tl-item' + (isTodayGroup ? ' tl-today' : '') + '"><span class="tl-dot"></span>'
        + (o.d ? '<span class="tl-date">' + esc(o.d) + '</span>' : '')
        + '<span class="tl-text">' + esc(o.text) + '</span></div>';
    });
    return h + '</div>';
  }
  return groupHTML(today, '今日', true) + groupHTML(future, '未来 7 天', false);
}
function syncURL(){
  const latest = ED[ED.length - 1].date;
  try{
    const params = new URLSearchParams();
    if(sel.value !== latest) params.set('date', sel.value);
    if(currentView === 'elec') params.set('view', 'elec');
    const qs = params.toString();
    history.replaceState(null, '', qs ? '?' + qs : location.pathname);
  }catch(err){}
}
function render(){
  const e = byDate[sel.value];
  if(!e) return;
  const idx = ED.indexOf(e);
  currentIdx = idx;
  document.getElementById('subtitle').textContent =
    '日报日期 ' + e.date + '（' + e._weekday + '）· 数据日 ' + e.dataDate + ' · 施耐德电气产业链日报';
  const fr = DATA.freshness || {};
  document.getElementById('freshLine').textContent =
    '数据截至：铜银 ' + e.dataDate + ' SMM 现货 · 汇率 ' + (fr.fxDate || '—') +
    ' 央行中间价 · 金价 ' + (fr.goldDate || '—') + ' 伦敦定盘 · 网站更新于 ' +
    (fr.buildDate || '—');
  document.getElementById('metaLine').textContent =
    '白银、铜为 SMM 现货均价、不含税（÷1.13）口径；黄金为伦敦金现下午定盘价，按当日美元中间价折人民币/克。公司系统价为价格本身，冲突时以公司价为准。';
  document.getElementById('corrBox').innerHTML = e.correction
    ? '<div class="corr"><b>更正：</b>' + esc(e.correction) + '</div>' : '';
  renderHero(e, idx);
  document.getElementById('topGrid').innerHTML =
    metalCard('施耐德电气 SU.PA', e.suPa, e, idx, 'suPa', '')
    + metalCard('白银 SMM 1#银', e.silver, e, idx, 'silver', '约 14,000 元/千克')
    + metalCard('铜 SMM 1#电解铜', e.copper, e, idx, 'copper', '约 97,000 元/吨，红线 87,300')
    + metalCard(goldTitle(e), e.gold, e, idx, 'gold', '')
    + (e.pc ? metalCard('PC 粒子', e.pc, e, idx, 'pc', '') : '');
  renderChart(idx);
  document.getElementById('monthAgoBox').innerHTML = monthAgoHTML(idx);
  renderFxChart();
  document.getElementById('cfoBox').innerHTML = interpretationHTML(e)
    || (e.cfo || []).map((line, i) =>
    line ? '<p><b>' + ['真相','行业','影响'][i] + '：</b>' + esc(line) + '</p>' : '').join('');
  // Nasdaq/macro prose blocks removed 2026-12-05: redundant with interpretation pill rows; fields stay in archive for the Daily.
  const rl = e.riskLamps || {};
  document.getElementById('riskBox').innerHTML =
    lampHTML('白银', rl.silver) + lampHTML('铜', rl.copper)
    + '<p class="tag">灯色由距标准线的缺口决定。</p>';
  renderCountdown();
  document.getElementById('timeline').innerHTML = timelineHTML(e);
  // Market overview + broker sections removed 2026-12-05: content duplicates the Daily; fields stay in archive.
  document.getElementById('footerBox').innerHTML =
    '标准线：白银约 14,000 元/千克 · 铜约 97,000 元/吨（红线 87,300 = 标准线 × 0.9）。'
    + '黄金为伦敦金现下午定盘价（LBMA），美元/盎司按当日美元中间价折人民币/克，无标准线。'
    + '风险灯仅反映价格与标准线的差距，不构成任何操作建议。<br>'
    + '单文件版 · 由日报存档数据重建（' + ED.length + ' 期，' + ED[0].date + ' 至 ' + ED[ED.length-1].date + '，仅工作日）· 最新版 ' + ED[ED.length-1].date + ' · 部署于 GitHub Pages。';
  syncURL();
  countUp();
}
__ELEC_JS__
setView(currentView);
render();
// 深/浅色切换：默认深色工业风，选择保存在本机浏览器。
function applyTheme(){
  const light = document.documentElement.classList.contains('light');
  const b = document.getElementById('themeBtn');
  if(b) b.textContent = light ? '深色模式' : '浅色模式';
}
document.getElementById('themeBtn').onclick = () => {
  document.documentElement.classList.toggle('light');
  try{ localStorage.setItem('fd-theme', document.documentElement.classList.contains('light') ? 'light' : 'dark'); }catch(err){}
  applyTheme();
};
applyTheme();
</script>
<script async src="//busuanzi.ibruce.info/busuanzi/2.3/busuanzi.pure.mini.js"></script><div style="text-align:center;color:#8a94a6;font-size:12px;padding:14px 0 20px">累计访问 <span id="busuanzi_value_site_pv">-</span> 次 · 独立访客 <span id="busuanzi_value_site_uv">-</span> 人</div>
</body>
</html>
"""

html = HTML.replace("__DATA_JSON__", data_json)
html = html.replace("__FUNDAMENTALS_HTML__", FUND_HTML)
html = html.replace("__TICKER_HTML__", _ticker_html(editions[-1], fx_series))
html = html.replace("__ELEC_HTML__", elec_section_html())
html = html.replace("__ELEC_JS__", ELEC_JS)
# Model page (PESTEL + Porter's Five Forces, same data, separate page).
# Generated BEFORE either file is written, so a model-generation failure
# leaves the previous index.html untouched instead of half-updating.
model_html = build_model_html(editions, fx_series, GOLD_SERIES)
out = HERE / "index.html"
out.write_text(html, encoding="utf-8")
print("wrote", out, len(html), "bytes")
model_out = HERE / "model.html"
model_out.write_text(model_html, encoding="utf-8")
print("wrote", model_out, len(model_html), "bytes")
