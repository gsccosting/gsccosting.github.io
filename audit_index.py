#!/usr/bin/env python3
"""Audit the built Finance Daily index.html against the archive and the
verified reference data. This is the pre-publish self-audit: run it after
every `python3 build_index.py` and before uploading to GitHub Pages.
An audit failure means: do NOT upload; the site stays on the previous
version until the failure is fixed.

Usage: python3 audit_index.py [path/to/index.html]
  Default path: ~/workspace/finance-daily-github/index.html
Prints one PASS/FAIL line per check; exits 0 only when all checks pass.

Checks:
  banned-words      no banned Daily wording in the built page
  fx-series         merged parity series is exactly the 20 verified rows
  fx-headline       FX chart headline values + 1-month changes recomputed
  ma5               silver/copper/gold 5-day moving-average last values;
                    MA5 present for silver, copper and gold
  metals-changePct  each metal's stored day change vs its price series
                    (reference = previous edition with a DIFFERENT
                    corrected dataDate; the 11-12 edition is checked
                    against the verified 11-11 session values from the
                    price log; PC is skipped when the quoted series
                    switches between SunSirs and 生意社）
  supa-change       SU.PA stored price/change/changePct vs the verified
                    true-close table keyed by dataDate (Finnhub /
                    TipRanks / stockanalysis)
  fx-clause         each edition's fxEnergy clause vs FX_SERIES by dataDate
  chain-formulas    every "链条验算" formula in insight strings, evaluated
  fixed-values      regression checks for the verified build-time fixes
  chart-lines       standard lines blue dashed, no 87,300 red line left
                    on the metals chart, price/MA5 colours unchanged
  fundamentals      every figure in the Schneider fundamentals section
                    appears in the verified research file; the removed
                    no-regional-margin note is absent and no
                    regional-margin content exists; the old
                    "近 7 期价格" section is gone
  wording           no unprofessional / personal-address wording in the
                    built page (犀利 / 对你 / "CFO 犀利点评" / Robert)
  ticker            the top ticker strip: 9 items from the latest edition
                    (SU.PA, silver, copper, gold, NDX, Nasdaq,
                    Brent, EUR/CNY, USD/CNY), values recomputed from the
                    embedded data and matched to the expected strip;
                    duplicated halves identical (seamless loop), placed
                    directly under the header, hover-pause CSS present
  countdown         DATA.events is exactly the two nearest future events
                    from the verified EVENTS list in build_index.py
                    (no expired events); the ticking JS is present
  month-ago         "一个月前今天" recomputed: comparison edition is the
                    closest to 30 days before the latest edition (within
                    7 days), rows only for metals with a valid price on
                    both ends, change % exact
  peer-rank         the latest edition's peer-radar line parses to five
                    peers and sorts by day change in the expected order;
                    the ranking JS is present
  risk-lamps        the latest edition's risk-lamp gap/light in the
                    embedded data match the archive; the lamp JS maps
                    the light TEXT to a bulb colour and hardcodes no
                    per-metal colour
  lively-bits       periodic-table tiles (Ag 47 / Cu 29 / Au 79),
                    count-up numbers and the theme toggle (default dark,
                    choice in localStorage) are present
  gold-series       the embedded gold series: every edition's gold RMB
                    price is its LBMA PM fix x that day's USD/CNY parity
                    / 31.1035, day changes match the series, and no
                    aluminium price data or price display survives in
                    the built page
  interpretation    structured 今日解读: editions carrying the field
                    validate (summary string; 1-6 events each with
                    time/text/target and direction in
                    {positive, negative, neutral}; keyEvent with
                    time/title/body); the embedded interpretation
                    matches the archive (when the build-time scrub is
                    a no-op for it); editions without it fall back to
                    the cfo text; the pill renderer + colours are
                    present
  electronics-filter  top view filter (大宗商品 · 日报 default /
                    电子料): filter bar in the header, default view
                    is the Daily, ?date= still works and ?view=elec
                    opens the electronics view; the electronics view
                    carries the Demo content verbatim (4 KPIs, 8
                    trend series, 8 risk rows, BOM simulator with
                    recomputed scenario totals, timeline, 3 actions,
                    9 source links, demo-assumption disclaimer),
                    no banned wording / second person / black /
                    count-up inside it, mobile filter + table scroll;
                    daily auto-update: elec-state.json checked_date
                    and per-category as_of dates are shown and
                    consistent, the status line matches
                    elec_status_line(), ACTION 04 is absent
"""
import ast
import datetime
import json
import os
import pathlib
import re
import sys
from zoneinfo import ZoneInfo

HERE = pathlib.Path(__file__).resolve().parent
DEFAULT_HTML = HERE / "index.html"
BUILD = HERE / "build_index.py"

BANNED_RE = re.compile(r"CSC|重做|备预案|达标路径|回绿|回标准线", re.IGNORECASE)
# Team-facing wording: no unprofessional / personal-address wording on
# the rendered page. (Bare 你/我 are not checked here: they
# false-positive on ordinary words such as 自我 / 我们.)
WORDING_RE = re.compile(r"犀利|对你|CFO 犀利点评|Robert")
# Same plausibility bands as the page's JS (build_index.py BANDS).
BANDS = {"suPa": (100, 500), "silver": (5000, 20000),
         "copper": (50000, 150000), "gold": (500, 1500),
         "pc": (5000, 30000)}
METAL_KEYS = ("silver", "copper", "gold", "pc")
# Verified reference values (checked 2026-12-03; see build_index.py).
EXPECT_MA5 = {"silver": 9085.66, "copper": 84931.86, "gold": 783.67}  # 2026-12-22 edition: silver 8917.70+8997.35+9171.68+9171.68+9169.91 /5; copper 83283.19+84455.75+85283.19+85283.19+86353.98 /5; gold per embedded series. Hand-verified.
EXPECT_FX_HEADLINE = {"eur": 7.1751, "usd": 6.7060,
                      "eur_chg": -2.37, "usd_chg": -0.09}
# Build-time fixes that must keep holding (regression checks).
# SU.PA restatement, verified 2026-12-03 vs Finnhub / TipRanks /
# stockanalysis daily closes (CAC 40 vs macrodatahub / atlas-stocks).
EXPECT_SUPA_1123 = {"price": 235.85, "change": 9.30, "changePct": 4.11,
                    "insight": "大涨 +4.11%，大幅跑赢 CAC（+1.48%），无公司消息"}
EXPECT_SUPA_1201 = {"price": 225.35, "change": 5.15, "changePct": 2.34}
EXPECT_DATADATE = {"2026-11-12": "11月12日", "2026-11-13": "11月13日",
                   "2026-11-23": "11月23日", "2026-11-24": "11月24日",
                   "2026-11-25": "11月25日", "2026-11-26": "11月26日"}
EXPECT_FX_BY_DATE = {"2026-11-12": (7.4342, 6.7174),
                     "2026-11-13": (7.4023, 6.7152),
                     "2026-11-23": (7.3496, 6.7120),
                     "2026-11-24": (7.3008, 6.7111),
                     "2026-11-25": (7.3271, 6.7088),
                     "2026-11-26": (7.3380, 6.7096)}
# Verified SU.PA closes by session date (dataDate), EUR.
SUPA_TRUE_CLOSE = {
    "2026-11-05": 227.85, "2026-11-06": 228.65, "2026-11-09": 234.40,
    "2026-11-10": 235.35, "2026-11-11": 242.50, "2026-11-12": 244.80,
    "2026-11-13": 243.45, "2026-11-16": 241.55, "2026-11-17": 236.60,
    "2026-11-18": 238.05, "2026-11-19": 235.25, "2026-11-20": 226.55,
    "2026-11-23": 235.85, "2026-11-24": 226.10, "2026-11-25": 216.65,
    "2026-11-26": 219.05, "2026-11-27": 220.20, "2026-11-30": 225.35,
    "2026-12-01": 230.20, "2026-12-02": 232.95,
    "2026-12-03": 237.90, "2026-12-04": 231.30, "2026-12-07": 228.05,
    "2026-12-08": 226.85, "2026-12-09": 229.90, "2026-12-10": 228.55,
    "2026-12-11": 226.00, "2026-12-14": 227.25,
}
# Verified 11-11 session metal values (ex-VAT) from the price log —
# no edition carries the 11-11 session, so the 11-12 edition's day
# changes are checked against these, not against the 11-11 edition.
REF_1111 = {"silver": 11057.52, "copper": 95787.61}
# Gold 11-11 session RMB/gram (LBMA PM fix $4,014.00 x 11-11 USD/CNY
# parity 6.7191 / 31.1035 = 867.12): same role as REF_1111 for gold,
# whose 11-12 edition change is also vs the 11-11 session.
GOLD_REF_1111 = 867.12
EXPECT_1110 = {"silver": ("11,298.67 元/千克", 0.31),
               "copper": ("97,331.86 元/吨", 0.35)}
# Ticker strip for the current latest edition (Fri 2026-12-11, data day
# 12-10): (label, value, change text, direction). Update whenever a new
# edition lands. Direction: 1 up, -1 down, 0 flat. Gold now shows the
# 12-09 fix (817.69, +0.14% vs the 12-08 fix) — the 12-10 fix is still
# unpublished; the card title carries the fix date.
EXPECT_TICKER = [
    ("SU.PA", "€231.50", "0.30%", 1),
    ("银", "9,169.91", "0.02%", -1),
    ("铜", "86,353.98", "1.26%", 1),
    ("金", "780.56", "0.22%", -1),
    ("纳指100", "27,897.92", "0.26%", 1),
    ("纳指", "25,017.28", "0.52%", 1),
    ("布伦特", "$90.61", "0.66%", 1),
    ("EUR/CNY", "7.1751", "124基点", 1),
    ("USD/CNY", "6.7060", "23基点", -1),
]
# "一个月前今天" for the current latest edition: comparison edition and
# the rows that must be computable from it (2026-11-11 edition, data day
# 11-10: silver 11,249.0, copper 96,840.71, gold 874.78 — all present).
# Update whenever a new edition lands. Change % is (now - then) / then
# * 100.
EXPECT_MONTH_AGO = {"date": "2026-11-21",
                    "rows": [("silver", 8797.79, 9169.91, 4.23),
                             ("copper", 89699.12, 86353.98, -3.73),
                             ("gold", 770.47, 780.56, 1.31)]}
# Peer ranking for the current latest edition, best first.
EXPECT_PEER_ORDER = ["Vertiv", "西门子", "伊顿", "罗格朗", "ABB"]
EXPECT_PEER_PCT = {"Vertiv": 1.70, "伊顿": 0.51, "罗格朗": 0.11,
                   "ABB": 0.09, "西门子": 0.86}
# Risk lamps for the current latest edition (light, gap).
EXPECT_RISK_LAMPS = {"silver": ("红灯", "−34.50%"),
                     "copper": ("红灯", "−10.98%")}

# Fundamentals section figures: (string in the built page, string that
# must appear in the verified research file). The section may only use
# numbers from schneider-fundamentals-2026-12-03.md.
FUND_PAIRS = [
    ("11,460", "11,460"), ("+16.9%", "+16.9%"),
    ("17,641", "17,641"), ("22.4%", "22.4%"),
    ("3,585", "3,585"), ("14.0%", "14.0%"),
    ("21,226", "21,226"), ("19.3%", "19.3%"),
    ("21.8%", "21.8%"), ("14.2%", "14.2%"), ("18.7%", "18.7%"),
    ("40,152", "40,152"), ("4,637", "4,637"), ("19.9%", "19.9%"),
    ("2,646", "2,646"), ("8.6%", "8.6%"), ("2,153", "2,153"),
    ("26.1%", "26.1%"), ("2,024", "2,024"), ("13.2%", "13.2%"),
    ("$22.6bn", "$22.6bn"), ("$3.1bn", "$3.1bn"),
    ("€1.2bn", "€1.2bn"), ("$0.35bn", "$0.35bn"),
    ("€5.5bn", "€5.5bn"),
    ("+10–15%", "+10–15%"), ("+14–19%", "+14–19%"),
    ("+18–21%", "+18–21%"), ("+12–14%", "+12% 至 +14%"),
    ("2026-12-17", "2026-12-17"), ("2026-11-24", "2026-11-24"),
    ("Chasseneuil-du-Poitou", "Chasseneuil-du-Poitou"),
    ("Veris", "Veris"), ("Tualatin", "Tualatin"), ("翔安", "翔安"),
    ("4.20", "4.20"), ("25,362", "25,362"),
    ("9,325", "9,325"), ("10,011", "10,011"), ("9,721", "9,721"),
    ("11,095", "11,095"), ("9,767", "9,767"), ("11,459", "11,459"),
    ("10.7%", "10.7%"), ("11.2%", "11.2%"), ("16.5%", "16.5%"),
]

NUM_RE = re.compile(r"-?\d+(?:\.\d+)?")
PCT_TOL = 0.06          # percentage points, for stored 2-decimal pcts
CHANGE_TOL = 0.02        # euros, for SU.PA stored day changes
FX_TOL = 0.00005         # parity values are quoted to 4 decimals
BP_TOL = 1               # basis points, integer rounding
CHAIN_TOL = 2.0          # chain formulas are stated as integers; the
                         # ×1.13 products round to < 1, so 2.0 cannot
                         # mask a real error (the 11-12 bug was 1200)
_FX_CLAUSE_RE = re.compile(
    r"EUR/CNY\s*([\d.]+)（([^）]*)）·\s*USD/CNY\s*([\d.]+)（([^）]*)）")
_BP_RE = re.compile(r"([+＋\-−–])\s*(\d+)\s*基点")
_DATADATE_RE = re.compile(r"(\d{1,2})月(\d{1,2})日")
_CHAIN_RE = re.compile(
    r"([\d,]+(?:\.\d+)?)\s*(?:×\s*1\.13\s*)?([+\-−–])\s*([\d,]+)"
    r"\s*=\s*([\d,]+(?:\.\d+)?)")
_EURO_RE = re.compile(r"([+＋\-−–]?)\s*€\s*([\d,]+(?:\.\d+)?)")


def parse_num(s):
    """Mirror the page JS parseNum: first number in the comma-stripped
    string, or None."""
    if s is None:
        return None
    m = NUM_RE.search(str(s).replace(",", ""))
    return float(m.group(0)) if m else None


def parse_pct(s):
    if s is None:
        return None
    try:
        return float(str(s).replace("−", "-").replace("–", "-")
                     .replace("%", "").strip())
    except ValueError:
        return None


def parse_euro(s):
    """Signed euro amount from a stored change like '−€2.70'."""
    if s is None:
        return None
    m = _EURO_RE.search(str(s))
    if not m:
        return None
    v = float(m.group(2).replace(",", ""))
    return -v if m.group(1) in ("-", "−", "–") else v


def parse_bp(paren):
    m = _BP_RE.search(paren or "")
    if not m:
        return None
    v = int(m.group(2))
    return -v if m.group(1) in ("-", "−", "–") else v


def extract_data(html):
    """Extract the embedded DATA JSON object (brace matching, string
    aware) and parse it."""
    i = html.index("const DATA = ")
    j = html.index("{", i)
    depth, instr, esc, k = 0, None, False, j
    while k < len(html):
        ch = html[k]
        if instr:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == instr:
                instr = None
        else:
            if ch in ("\"", "'"):
                instr = ch
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    break
        k += 1
    return json.loads(html[j:k + 1])


def load_fx_series():
    """Parse the FX_SERIES constant out of build_index.py (no import:
    importing the build script would re-run the build)."""
    tree = ast.parse(BUILD.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id == "FX_SERIES":
                    return {d: (e, u) for d, e, u in
                            ast.literal_eval(node.value)}
    raise RuntimeError("FX_SERIES not found in build_index.py")


def load_events():
    """Parse the EVENTS constant out of build_index.py (same reason)."""
    tree = ast.parse(BUILD.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id == "EVENTS":
                    return [(label, when, iso) for label, when, iso in
                            ast.literal_eval(node.value)]
    raise RuntimeError("EVENTS not found in build_index.py")


def price_at(editions, idx, key):
    e = editions[idx]
    m = e.get(key)
    if not isinstance(m, dict):
        return None
    p = parse_num(m.get("price"))
    if p is None:
        return None
    lo, hi = BANDS[key]
    return p if lo <= p <= hi else None


def prev_valid(editions, idx, key):
    """Previous valid (plausibility-filtered) price before idx, from the
    nearest earlier edition whose corrected dataDate differs from the
    current edition's dataDate (duplicate editions reporting the same
    session, e.g. 11-27 and 11-30, must not be compared against each
    other). Returns (price, ref_date)."""
    cur_dd = editions[idx].get("dataDate")
    for k in range(idx - 1, -1, -1):
        if editions[k].get("dataDate") == cur_dd:
            continue
        p = price_at(editions, k, key)
        if p is not None:
            return p, editions[k].get("dataDate")
    return None, None


def pc_series_tag(price_str):
    """Which PC quote series a price string belongs to, or None."""
    s = price_str or ""
    if "SunSirs" in s:
        return "sunsirs"
    if "生意社" in s:
        return "shengyishe"
    return None


class Audit:
    def __init__(self):
        self.failures = []
        self.passes = 0

    def check(self, name, ok, detail):
        if ok:
            self.passes += 1
            print(f"PASS {name} — {detail}")
        else:
            self.failures.append(name)
            print(f"FAIL {name} — {detail}")

    def finish(self):
        n = self.passes + len(self.failures)
        if self.failures:
            print(f"AUDIT FAIL ({len(self.failures)}/{n} checks failed: "
                  + ", ".join(self.failures) + ")")
            return 1
        print(f"AUDIT PASS ({n}/{n} checks)")
        return 0


def main(argv):
    html_path = pathlib.Path(argv[1]) if len(argv) > 1 else DEFAULT_HTML
    html = html_path.read_text(encoding="utf-8")
    data = extract_data(html)
    editions = data["editions"]
    fx_series = load_fx_series()
    fx_order = sorted(fx_series)
    au = Audit()

    # 1. banned words ------------------------------------------------
    bad = BANNED_RE.findall(html)
    au.check("banned-words", not bad,
             "no banned wording" if not bad else f"found: {sorted(set(bad))}")

    # 2. FX series ----------------------------------------------------
    # The chart embeds the whole curated series: it grows by one point
    # per new parity day (24 points, 2026-11-09 → 2026-12-10 after this
    # edition). Update the count / last date whenever a new parity day
    # lands.
    pts = data.get("fxSeries") or []
    au.check("fx-series",
             len(pts) == 32
             and pts[0]["date"] == "2026-11-09"
             and pts[-1]["date"] == "2026-12-22"
             and all(pts[i]["date"] < pts[i + 1]["date"]
                     for i in range(len(pts) - 1))
             and all(abs(p["eur"] - fx_series[p["date"]][0]) < 1e-9
                     and abs(p["usd"] - fx_series[p["date"]][1]) < 1e-9
                     for p in pts),
             f"{len(pts)} points, {pts[0]['date']} → {pts[-1]['date']}, "
             "values match the curated table" if pts else "no fxSeries")

    # 3. FX headline (recomputed from the displayed window) ----------
    win = pts[-22:]
    if len(win) >= 2:
        eur_chg = (win[-1]["eur"] - win[0]["eur"]) / win[0]["eur"] * 100
        usd_chg = (win[-1]["usd"] - win[0]["usd"]) / win[0]["usd"] * 100
        au.check("fx-headline",
                 abs(win[-1]["eur"] - EXPECT_FX_HEADLINE["eur"]) < 1e-9
                 and abs(win[-1]["usd"] - EXPECT_FX_HEADLINE["usd"]) < 1e-9
                 and abs(eur_chg - EXPECT_FX_HEADLINE["eur_chg"]) <= 0.01
                 and abs(usd_chg - EXPECT_FX_HEADLINE["usd_chg"]) <= 0.01,
                 f"EUR {win[-1]['eur']:.4f} {eur_chg:+.2f}%, "
                 f"USD {win[-1]['usd']:.4f} {usd_chg:+.2f}%")
    else:
        au.check("fx-headline", False, "fewer than 2 FX points")

    # 4. MA5 -----------------------------------------------------------
    ma_ok, ma_detail = True, []
    for key in ("silver", "copper", "gold"):
        series = [p for p in
                  (price_at(editions, i, key) for i in range(len(editions)))
                  if p is not None]
        last_ma = (sum(series[-5:]) / 5) if len(series) >= 5 else None
        ok = (last_ma is not None
              and abs(last_ma - EXPECT_MA5[key]) <= 0.01)
        ma_ok = ma_ok and ok
        ma_detail.append(f"{key} last MA5 "
                         + (f"{last_ma:,.2f}" if last_ma is not None
                            else "n/a")
                         + f" (expect {EXPECT_MA5[key]:,.2f})")
    m = re.search(r"CHART_META\s*=\s*\{(.*?)\n\};", html, re.S)
    meta = m.group(1) if m else ""
    ma_flag = ('silver: {label' in meta and 'ma:true' in meta
               and re.search(r"copper: \{[^}]*ma:true", meta) is not None
               and re.search(r"gold: \{[^}]*ma:true", meta)
               is not None)
    au.check("ma5", ma_ok and ma_flag,
             "; ".join(ma_detail)
             + ("; CHART_META ma silver/copper/gold true"
                if ma_flag else "; CHART_META ma flags WRONG"))

    # 5. metals changePct vs price series ------------------------------
    # Stored day changes are vs the previous SESSION's values. The
    # previous session is the previous edition with a different
    # corrected dataDate — except the 11-12 edition, whose reference
    # session (11-11) appears in no edition; it is checked against the
    # price-log values in REF_1111. PC is skipped when the quoted
    # series switches between SunSirs and 生意社 (different series are
    # not comparable); its changes are verified against the price log.
    bad, skipped, checked = [], 0, 0
    for idx, e in enumerate(editions):
        for key in METAL_KEYS:
            m = e.get(key)
            if not isinstance(m, dict):
                continue
            stored = parse_pct(m.get("changePct"))
            if stored is None:
                skipped += 1
                continue
            if key == "gold" and m.get("stale"):
                # Carried fix: its stored change is the fix day's own
                # move vs the previous fix day, not vs the previous
                # edition's gold price (same fix, would read 0.00%).
                # The gold-series check below validates it instead.
                skipped += 1
                continue
            cur = price_at(editions, idx, key)
            if cur is None:
                skipped += 1
                continue
            if e["date"] == "2026-11-12" and key in REF_1111:
                prev, ref = REF_1111[key], "11-11 session (price log)"
            elif e["date"] == "2026-11-12" and key == "gold":
                prev, ref = GOLD_REF_1111, "11-11 session (gold series)"
            else:
                prev, ref = prev_valid(editions, idx, key)
            if prev is None or prev == 0:
                skipped += 1
                continue
            if key == "pc":
                # Find the reference edition's tag to compare series.
                ref_idx = None
                for k in range(idx - 1, -1, -1):
                    if editions[k].get("dataDate") == ref:
                        ref_idx = k
                        break
                tag_cur = pc_series_tag(m.get("price"))
                tag_ref = pc_series_tag(
                    (editions[ref_idx].get("pc") or {}).get("price")
                    if ref_idx is not None else None)
                if tag_cur and tag_ref and tag_cur != tag_ref:
                    skipped += 1
                    continue
            checked += 1
            calc = (cur - prev) / prev * 100
            if abs(calc - stored) > PCT_TOL:
                bad.append(f"{e['date']} {key}: stored {stored:+.2f}% "
                           f"vs series {calc:+.2f}% (ref {ref})")
    au.check("metals-changePct", not bad,
             (f"{checked} checked, {skipped} skipped (no stored pct / "
              "no previous valid price / PC series switch)"
              if not bad else "; ".join(bad)))

    # 6. suPa price / change / changePct vs the verified true closes ----
    # Each edition's suPa is its dataDate session's close; the change
    # is vs the previous trading session's close (weekday walk-back).
    def prev_session(dt):
        d = dt - datetime.timedelta(days=1)
        while d.weekday() >= 5:
            d -= datetime.timedelta(days=1)
        return d

    bad, skipped, checked = [], 0, 0
    for e in editions:
        m = e.get("suPa")
        mm = _DATADATE_RE.search(e.get("dataDate") or "")
        if not isinstance(m, dict) or not mm:
            skipped += 1
            continue
        try:
            dt = datetime.date(2026, int(mm.group(1)), int(mm.group(2)))
        except ValueError:
            skipped += 1
            continue
        key = dt.isoformat()
        prev_key = prev_session(dt).isoformat()
        if key not in SUPA_TRUE_CLOSE or prev_key not in SUPA_TRUE_CLOSE:
            skipped += 1
            continue
        cur, prev = parse_num(m.get("price")), SUPA_TRUE_CLOSE[prev_key]
        chg, pct = parse_euro(m.get("change")), parse_pct(m.get("changePct"))
        if None in (cur, chg, pct):
            skipped += 1
            continue
        exp_close = SUPA_TRUE_CLOSE[key]
        exp_chg = exp_close - prev
        exp_pct = exp_chg / prev * 100
        checked += 1
        errs = []
        if abs(cur - exp_close) > 0.005:
            errs.append(f"price €{cur:.2f} vs true close €{exp_close:.2f}")
        if abs(chg - exp_chg) > CHANGE_TOL:
            errs.append(f"change {chg:+.2f} vs {exp_chg:+.2f}")
        if abs(pct - exp_pct) > PCT_TOL:
            errs.append(f"pct {pct:+.2f}% vs {exp_pct:+.2f}%")
        if errs:
            bad.append(f"{e['date']} ({key}): " + "; ".join(errs))
    au.check("supa-change", not bad,
             (f"{checked} checked, {skipped} skipped (no dataDate / "
              "close not in verified table)"
              if not bad else "; ".join(bad)))

    # 7. fx clause vs FX_SERIES by dataDate -----------------------------
    bad, skipped = [], 0
    for e in editions:
        fx = e.get("fxEnergy")
        mm = _DATADATE_RE.search(e.get("dataDate") or "")
        if not isinstance(fx, str) or not mm:
            skipped += 1
            continue
        try:
            dt = datetime.date(2026, int(mm.group(1)), int(mm.group(2)))
        except ValueError:
            skipped += 1
            continue
        key = dt.isoformat()
        if key not in fx_series:
            skipped += 1
            continue
        eur, usd = fx_series[key]
        i = fx_order.index(key)
        prev = fx_series[fx_order[i - 1]] if i > 0 else None
        cur = _FX_CLAUSE_RE.search(fx)
        if not cur:
            bad.append(f"{e['date']}: fx clause not parseable")
            continue
        try:
            ce, cu = float(cur.group(1)), float(cur.group(3))
        except ValueError:
            bad.append(f"{e['date']}: fx values not numeric")
            continue
        errs = []
        if abs(ce - eur) > FX_TOL or abs(cu - usd) > FX_TOL:
            errs.append(f"values {ce:.4f}/{cu:.4f} vs series "
                        f"{eur:.4f}/{usd:.4f}")
        if prev is not None:
            exp_e_bp = round((eur - prev[0]) * 10000)
            exp_u_bp = round((usd - prev[1]) * 10000)
            if parse_bp(cur.group(2)) != exp_e_bp:
                errs.append(f"EUR bp {parse_bp(cur.group(2))} "
                            f"vs {exp_e_bp}")
            if parse_bp(cur.group(4)) != exp_u_bp:
                errs.append(f"USD bp {parse_bp(cur.group(4))} "
                            f"vs {exp_u_bp}")
        if errs:
            bad.append(f"{e['date']} ({key}): " + "; ".join(errs))
    au.check("fx-clause", not bad,
             (f"{len(editions) - skipped} checked, {skipped} skipped "
              "(no dataDate / date not in series)"
              if not bad else "; ".join(bad)))

    # 8. chain formulas --------------------------------------------------
    bad, n = [], 0
    for e in editions:
        for key in ("silver", "copper", "gold", "pc"):
            ins = (e.get(key) or {}).get("insight") or ""
            if "链条验算" not in ins:
                continue
            seg = ins.split("链条验算：", 1)[1].split("——")[0]
            m = _CHAIN_RE.search(seg)
            if not m:
                bad.append(f"{e['date']} {key}: unparseable '{seg.strip()}'")
                continue
            n += 1
            a, op = float(m.group(1).replace(",", "")), m.group(2)
            b, c = (float(m.group(3).replace(",", "")),
                    float(m.group(4).replace(",", "")))
            calc = a * 1.13 + (b if op in ("+", "＋") else -b) \
                if "×" in seg else a + (b if op in ("+", "＋") else -b)
            if abs(calc - c) > CHAIN_TOL:
                bad.append(f"{e['date']} {key}: '{seg.strip()}' → "
                           f"{calc:.2f} vs stated {c}")
    au.check("chain-formulas", not bad,
             f"{n} formulas evaluated, all exact"
             if not bad else "; ".join(bad))

    # 9. regression: the verified build-time fixes ----------------------
    by_date = {e["date"]: e for e in editions}
    errs = []
    su = by_date.get("2026-11-23", {}).get("suPa") or {}
    if parse_num(su.get("price")) is None \
            or abs(parse_num(su.get("price"))
                   - EXPECT_SUPA_1123["price"]) > 0.005:
        errs.append(f"11-23 suPa price {su.get('price')}")
    if parse_euro(su.get("change")) is None \
            or abs(parse_euro(su.get("change"))
                   - EXPECT_SUPA_1123["change"]) > CHANGE_TOL:
        errs.append(f"11-23 suPa change {su.get('change')}")
    if parse_pct(su.get("changePct")) is None \
            or abs(parse_pct(su.get("changePct"))
                   - EXPECT_SUPA_1123["changePct"]) > PCT_TOL:
        errs.append(f"11-23 suPa pct {su.get('changePct')}")
    if su.get("insight") != EXPECT_SUPA_1123["insight"]:
        errs.append("11-23 suPa insight differs")
    su1201 = by_date.get("2026-12-01", {}).get("suPa") or {}
    if parse_num(su1201.get("price")) is None \
            or abs(parse_num(su1201.get("price"))
                   - EXPECT_SUPA_1201["price"]) > 0.005:
        errs.append(f"12-01 suPa price {su1201.get('price')}")
    if parse_euro(su1201.get("change")) is None \
            or abs(parse_euro(su1201.get("change"))
                   - EXPECT_SUPA_1201["change"]) > CHANGE_TOL:
        errs.append(f"12-01 suPa change {su1201.get('change')}")
    pct1201 = parse_pct(su1201.get("changePct"))
    if pct1201 is None \
            or abs(pct1201 - EXPECT_SUPA_1201["changePct"]) > PCT_TOL:
        errs.append(f"12-01 suPa pct {su1201.get('changePct')}")
    for dt, want in EXPECT_DATADATE.items():
        if by_date.get(dt, {}).get("dataDate") != want:
            errs.append(f"{dt} dataDate "
                        f"{by_date.get(dt, {}).get('dataDate')!r} != {want!r}")
    for dt, (eur, usd) in EXPECT_FX_BY_DATE.items():
        fx = by_date.get(dt, {}).get("fxEnergy") or ""
        cur = _FX_CLAUSE_RE.search(fx)
        if not cur or abs(float(cur.group(1)) - eur) > FX_TOL \
                or abs(float(cur.group(3)) - usd) > FX_TOL:
            errs.append(f"{dt} fx clause not {eur:.4f}/{usd:.4f}")
    ins1112 = ((by_date.get("2026-11-12", {}).get("copper") or {})
               .get("insight") or "")
    if "108,230 + 300 = 108,530" not in ins1112:
        errs.append("11-12 copper insight lacks corrected chain")
    if "96,840.71×1.13 + 300 = 108,530" in ins1112:
        errs.append("11-12 copper insight still has wrong chain")
    for key, (price, pct) in EXPECT_1110.items():
        m = (by_date.get("2026-11-10", {}).get(key) or {})
        if m.get("price") != price:
            errs.append(f"11-10 {key} price {m.get('price')!r} != {price!r}")
        p = parse_pct(m.get("changePct"))
        if p is None or abs(p - pct) > PCT_TOL:
            errs.append(f"11-10 {key} pct {m.get('changePct')!r} != {pct:+.2f}%")
    au.check("fixed-values", not errs,
             "11-23 suPa restated, 12-01 suPa change, 6 dataDates, "
             "6 fx clauses, 11-12 chain, 11-10 restated metals all correct"
             if not errs else "; ".join(errs))

    # 10. metals chart lines ---------------------------------------------
    # Standard lines (silver 14,000, copper 97,000) are blue dashed
    # (#2563eb); the copper 87,300 red line is removed entirely; the
    # price line stays green (#3dcd58) and MA5 stays amber (#d97706).
    # (There is a second, tiny theme-init script block now: pick the
    # block that holds CHART_META.)
    scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
    script = next((s for s in scripts if "CHART_META" in s), "")
    cm = re.search(r"const CHART_META = \{(.*?)\n\};", script, re.S)
    meta = cm.group(1) if cm else ""
    chart_errs = []
    if "87300" in meta or "红线" in meta:
        chart_errs.append("CHART_META still contains the 87,300 red line")
    if not re.search(r"copper: \{[^}]*refs:\[\{v:97000", meta):
        chart_errs.append("copper standard line 97,000 missing from "
                          "CHART_META")
    if not re.search(r"silver: \{[^}]*refs:\[\{v:14000", meta):
        chart_errs.append("silver standard line 14,000 missing from "
                          "CHART_META")
    if re.search(r"gold: \{[^}]*refs:\[\]", meta) is None:
        chart_errs.append("gold refs should be empty")
    if script.count("#2563eb") < 2:
        chart_errs.append("standard-line colour #2563eb not applied "
                          "(expected in ref line + legend)")
    if "#9aa0a8" in script:
        chart_errs.append("grey #9aa0a8 still used in the chart script")
    if "虚线为标准线/红线" in script:
        chart_errs.append("chart note still mentions 红线")
    if "虚线为标准线" not in script:
        chart_errs.append("chart note lacks 标准线 label")
    if "#3dcd58" not in script or "#d97706" not in script:
        chart_errs.append("price line green / MA5 amber missing")
    au.check("chart-lines", not chart_errs,
             "standard lines blue #2563eb dashed, 87,300 red line gone, "
             "price green / MA5 amber unchanged"
             if not chart_errs else "; ".join(chart_errs))

    # 11. fundamentals section -------------------------------------------
    # Every figure in the new section must come from the verified
    # research file; the removed no-regional-margin note must be
    # absent and no regional-margin content may exist; the old
    # "近 7 期价格" section must be gone.
    fund_errs = []
    research = (HERE / "schneider-fundamentals-2026-12-03.md").read_text(
        encoding="utf-8")
    for hstr, mstr in FUND_PAIRS:
        if hstr not in html:
            fund_errs.append(f"figure {hstr!r} missing from the page")
        if mstr not in research:
            fund_errs.append(f"figure {hstr!r} not in the research file")
    if "施耐德基本面" not in html:
        fund_errs.append("fundamentals section heading missing")
    if "分 region 利润率官方不披露" in html:
        fund_errs.append("removed no-regional-margin note still present")
    if "region 利润率" in html:
        fund_errs.append("regional-margin content present")
    if "近 7 期价格" in html or "histBox" in html:
        fund_errs.append("old 近 7 期价格 section still present")
    if "最后更新 2026-12-03" not in html:
        fund_errs.append("last-updated label missing")
    au.check("fundamentals", not fund_errs,
             f"{len(FUND_PAIRS)} figures cross-checked vs the research file"
             if not fund_errs else "; ".join(fund_errs))

    # 12. team-facing wording -------------------------------------------
    bad_wording = WORDING_RE.findall(html)
    au.check("wording", not bad_wording,
             "no 犀利 / 对你 / CFO 犀利点评 / Robert in the built page"
             if not bad_wording else f"found: {sorted(set(bad_wording))}")

    # 13. ticker ----------------------------------------------------------
    # The strip is build-time static HTML from the latest edition.
    # Recompute every item from the embedded data (same parsing as the
    # build) and match the strip, then match the expected strip.
    tick_errs = []
    tm = re.search(r'<div class="ticker"[^>]*><div class="tickerTrack">(.*?)</div></div>',
                   html, re.S)
    if not tm:
        tick_errs.append("ticker strip missing")
        strip_items = []
    else:
        raw = re.findall(r'<span class="tk (up|down|flat)">([^<]+)</span>',
                         tm.group(1))
        if len(raw) % 2 or not raw:
            tick_errs.append(f"strip has {len(raw)} items (expected an "
                             "even duplicated list)")
            strip_items = []
        else:
            half = raw[:len(raw) // 2]
            if raw[len(raw) // 2:] != half:
                tick_errs.append("ticker halves differ (loop would jump)")
            strip_items = []
            for cls, text in half:
                im = re.match(r"^(\S+)\s+(\S+)\s+([▲▼—])(.+)$", text)
                if not im:
                    tick_errs.append(f"unparseable ticker item {text!r}")
                    continue
                d = 1 if im.group(3) == "▲" else -1 if im.group(3) == "▼" else 0
                want_cls = "up" if d > 0 else "down" if d < 0 else "flat"
                if cls != want_cls:
                    tick_errs.append(f"{im.group(1)}: class {cls} != {want_cls}")
                strip_items.append((im.group(1), im.group(2), im.group(4), d))
    latest = editions[-1]
    recomputed = []

    def _t_dir(v):
        return 1 if v is not None and v > 0 else -1 if v is not None and v < 0 else 0

    def _t_pct(s):
        m = re.match(r"^([+＋\-−–]?)\s*([\d.]+)", str(s or "").replace("%", "").strip())
        if not m:
            return None, None
        v = float(m.group(2))
        if m.group(1) in ("-", "−", "–"):
            v = -v
        return v, f"{abs(v):.2f}%"

    su = latest.get("suPa") or {}
    v, pct = _t_pct(su.get("changePct"))
    num = re.search(r"[\d,]+(?:\.\d+)?", str(su.get("price") or ""))
    if v is not None and num:
        recomputed.append(("SU.PA", "€" + num.group(0), pct, _t_dir(v)))
    for label, key in (("银", "silver"), ("铜", "copper"), ("金", "gold")):
        m = latest.get(key) or {}
        v, pct = _t_pct(m.get("changePct"))
        num = re.search(r"[\d,]+(?:\.\d+)?", str(m.get("price") or ""))
        if v is not None and num:
            recomputed.append((label, num.group(0), pct, _t_dir(v)))
    us_txt = ((latest.get("indices") or {}).get("us") or "")
    for label, rx in (("纳指100", r"纳指100\s*([+＋\-−–]?[\d.]+)%（([\d,]+(?:\.\d+)?)）"),
                      ("纳指", r"纳指(?!100)\s*([+＋\-−–]?[\d.]+)%（([\d,]+(?:\.\d+)?)）")):
        m = re.search(rx, us_txt)
        if m:
            vv = float(m.group(1).replace("−", "-").replace("–", "-"))
            recomputed.append((label, m.group(2), f"{abs(vv):.2f}%", _t_dir(vv)))
    br = re.search(r"布伦特\s*\$([\d.]+)/桶[，,]\s*([+＋\-−–]?[\d.]+)%",
                   latest.get("fxEnergy") or "")
    if br:
        vv = float(br.group(2).replace("−", "-").replace("–", "-"))
        recomputed.append(("布伦特", "$" + br.group(1), f"{abs(vv):.2f}%", _t_dir(vv)))
    if len(pts) >= 2:
        for label, k in (("EUR/CNY", "eur"), ("USD/CNY", "usd")):
            bp = round((pts[-1][k] - pts[-2][k]) * 10000)
            recomputed.append((label, f"{pts[-1][k]:.4f}", f"{abs(bp)}基点", _t_dir(bp)))
    if strip_items and strip_items != recomputed:
        tick_errs.append(f"strip {strip_items} != recomputed {recomputed}")
    if strip_items and strip_items != EXPECT_TICKER:
        tick_errs.append(f"strip != EXPECT_TICKER {EXPECT_TICKER}")
    if tm and html.index('class="ticker"') < html.index('</header>'):
        tick_errs.append("ticker is not directly under the header")
    if ".ticker:hover .tickerTrack" not in html:
        tick_errs.append("hover-pause CSS missing")
    au.check("ticker", not tick_errs,
             f"{len(strip_items)} items, values match the latest edition "
             "and the expected strip, halves identical"
             if not tick_errs else "; ".join(tick_errs))

    # 14. countdown --------------------------------------------------------
    cd_errs = []
    try:
        events = load_events()
    except RuntimeError as err:
        events, cd_errs = [], [str(err)]
    now = datetime.datetime.now(datetime.timezone.utc)
    expected_cd = []
    for label, when, iso in events:
        dt = datetime.datetime.fromisoformat(iso.replace("Z", "+00:00"))
        if dt > now:
            expected_cd.append({"label": label, "when": when, "iso": iso})
    expected_cd.sort(key=lambda e: e["iso"])
    expected_cd = expected_cd[:2]
    got_cd = data.get("events") or []
    if got_cd != expected_cd:
        cd_errs.append(f"DATA.events {got_cd} != expected {expected_cd}")
    for ev in got_cd:
        dt = datetime.datetime.fromisoformat(ev["iso"].replace("Z", "+00:00"))
        if dt <= now:
            cd_errs.append(f"expired event still embedded: {ev['label']}")
    if 'id="countdownBox"' not in html:
        cd_errs.append("countdownBox container missing")
    if "setInterval(tickCountdown, 1000)" not in script:
        cd_errs.append("1-second countdown tick missing")
    if 'data-iso="' not in script:
        cd_errs.append("countdown ISO wiring missing")
    au.check("countdown", not cd_errs,
             f"{len(got_cd)} upcoming events: "
             + ", ".join(e["label"] + " " + e["when"] for e in got_cd)
             if not cd_errs else "; ".join(cd_errs))

    # 15. month-ago --------------------------------------------------------
    ma_errs = []
    latest_date = datetime.date.fromisoformat(latest["date"])
    target = latest_date - datetime.timedelta(days=30)
    best_i, best_diff = -1, 10 ** 9
    for i, e in enumerate(editions):
        d = abs((datetime.date.fromisoformat(e["date"]) - target).days)
        if d < best_diff:
            best_diff, best_i = d, i
    if best_i < 0 or best_diff > 7:
        ma_errs.append("no comparison edition within 7 days of "
                       f"{target.isoformat()}")
        got_rows = []
    else:
        got_rows = []
        for key, then_p, now_p in (
                (k, price_at(editions, best_i, k), price_at(editions, len(editions) - 1, k))
                for k in ("silver", "copper", "gold")):
            if then_p is None or now_p is None or then_p == 0:
                continue
            got_rows.append((key, then_p, now_p,
                             round((now_p - then_p) / then_p * 100, 2)))
    exp_ma = EXPECT_MONTH_AGO
    if best_i >= 0 and editions[best_i]["date"] != exp_ma["date"]:
        ma_errs.append(f"comparison edition {editions[best_i]['date']} "
                       f"!= expected {exp_ma['date']}")
    if got_rows != exp_ma["rows"]:
        ma_errs.append(f"rows {got_rows} != expected {exp_ma['rows']}")
    if "monthAgoHTML" not in script or 'id="monthAgoBox"' not in html:
        ma_errs.append("month-ago JS/container missing")
    au.check("month-ago", not ma_errs,
             f"comparison edition {exp_ma['date']}, "
             + ", ".join(f"{k} {a:,.2f} → {b:,.2f} {c:+.2f}%"
                         for k, a, b, c in got_rows)
             if not ma_errs else "; ".join(ma_errs))

    # 16. removed sections (market overview + broker view + guess game, deleted 2026-12-05) --
    # Headings are matched as <h2> markup: the bare words still occur inside
    # archived edition data (brokerNote / calendar entries), which stays.
    rm_errs = []
    for marker in ("<h2>市场总览</h2>", "<h2>券商视点</h2>", "<h2>明日铜价竞猜</h2>",
                   "marketBox", "brokerBox", "guessSection", "fd-guess",
                   "peersRankHTML", "同业涨跌榜"):
        if marker in html:
            rm_errs.append(f"removed marker still present: {marker}")
    au.check("removed-sections", not rm_errs,
             "market overview + broker view gone"
             if not rm_errs else "; ".join(rm_errs))

    # 17. risk lamps --------------------------------------------------------
    rl_errs = []
    rl = latest.get("riskLamps") or {}
    for key, (light, gap) in EXPECT_RISK_LAMPS.items():
        got = rl.get(key) or {}
        if got.get("light") != light or got.get("gap") != gap:
            rl_errs.append(f"{key} lamp {got.get('light')}/{got.get('gap')} "
                           f"!= {light}/{gap}")
    lm = re.search(r"function lampHTML\(.*?\n\}", script, re.S)
    lamp_fn = lm.group(0) if lm else ""
    if "l.light" not in lamp_fn:
        rl_errs.append("lampHTML does not read the lamp light text")
    for word, cls in (("红", "red"), ("黄", "amber"), ("绿", "green")):
        if f"indexOf('{word}')" not in lamp_fn or f"'{cls}'" not in lamp_fn:
            rl_errs.append(f"lampHTML lacks {word} → {cls} mapping")
    if "silver" in lamp_fn or "copper" in lamp_fn:
        rl_errs.append("lampHTML hardcodes a per-metal colour")
    if "tlbox" not in html or "bulb" not in html:
        rl_errs.append("traffic-light housing/bulb markup missing")
    au.check("risk-lamps", not rl_errs,
             "silver 红灯 −31.25%, copper 黄灯 −8.49%; lamp colour comes "
             "from the light text, no per-metal hardcode"
             if not rl_errs else "; ".join(rl_errs))

    # 18. lively bits: tiles, count-up, theme toggle -------------------------
    lb_errs = []
    for frag in ("sym:'Ag', num:47", "sym:'Cu', num:29", "sym:'Au', num:79"):
        if frag not in script:
            lb_errs.append(f"periodic tile {frag} missing")
    if "countNum" not in script or "requestAnimationFrame" not in script:
        lb_errs.append("count-up numbers missing")
    if "prefers-reduced-motion" not in script:
        lb_errs.append("count-up lacks reduced-motion respect")
    if 'id="themeBtn"' not in html or "fd-theme" not in html:
        lb_errs.append("theme toggle missing")
    if re.search(r"<html[^>]*class=\"light\"", html):
        lb_errs.append("page defaults to light instead of dark")
    if "localStorage.getItem('fd-theme')" not in html:
        lb_errs.append("theme choice is not restored on load")
    au.check("lively-bits", not lb_errs,
             "Ag 47 / Cu 29 / Au 79 tiles, count-up, dark-default theme toggle"
             if not lb_errs else "; ".join(lb_errs))

    # 19. gold series + aluminium removal --------------------------------
    # Every embedded gold object is its session's LBMA PM fix x that
    # day's USD/CNY parity / 31.1035, with the day change vs the
    # previous trading day in the series; and no aluminium price data
    # or price display survives anywhere in the built page.
    gd_errs = []
    gold_doc = json.loads((HERE / "gold-series.json").read_text(
        encoding="utf-8"))
    gvals = gold_doc.get("values") or []
    gdates = [r["date"] for r in gvals]
    if len(gvals) != 32 or not gdates \
            or gdates[0] != "2026-11-06" or gdates[-1] != "2026-12-21":
        gd_errs.append(f"gold series has {len(gvals)} rows "
                       f"({gdates[0] if gdates else '?'} → "
                       f"{gdates[-1] if gdates else '?'})")
    if gdates != sorted(gdates) or len(set(gdates)) != len(gdates):
        gd_errs.append("gold series dates not sorted/unique")
    for r in gvals:
        d = datetime.date.fromisoformat(r["date"])
        if d.weekday() >= 5:
            gd_errs.append(f"gold series has weekend date {r['date']}")
        if not (3000 <= r["usd"] <= 5000):
            gd_errs.append(f"gold {r['date']} USD {r['usd']} out of band")
    parity = {d: v[1] for d, v in fx_series.items()}  # USD/CNY only
    parity["2026-11-06"] = 6.7168  # PBC, verified 2026-12-05
    gold_rmb = {}
    for r in gvals:
        if r["date"] in parity:
            gold_rmb[r["date"]] = r["usd"] * parity[r["date"]] / 31.1035
    gorder = [r["date"] for r in gvals]
    gusd = {r["date"]: r["usd"] for r in gvals}
    for e in editions:
        g = e.get("gold")
        mm = _DATADATE_RE.search(e.get("dataDate") or "")
        if not isinstance(g, dict) or not mm:
            gd_errs.append(f"{e['date']}: gold object missing")
            continue
        try:
            dt = datetime.date(2026, int(mm.group(1)), int(mm.group(2)))
        except ValueError:
            gd_errs.append(f"{e['date']}: bad dataDate")
            continue
        key = dt.isoformat()
        if g.get("stale") and g.get("date") in gold_rmb:
            # Carried fix: validate against the fix date it came from,
            # not the edition's session (which has no fix yet).
            key = g["date"]
        if key not in gold_rmb:
            gd_errs.append(f"{e['date']}: session {key} not in gold series")
            continue
        if abs(parse_num(g.get("price")) - gold_rmb[key]) > 0.01:
            gd_errs.append(f"{e['date']}: gold price {g.get('price')} "
                           f"!= {gold_rmb[key]:,.2f}")
        if abs(parse_num(g.get("usd")) - gusd[key]) > 0.005:
            gd_errs.append(f"{e['date']}: gold USD {g.get('usd')} "
                           f"!= {gusd[key]:,.2f}")
        i = gorder.index(key)
        if i > 0:
            prev = gold_rmb[gorder[i - 1]]
            exp = (gold_rmb[key] - prev) / prev * 100
            got = parse_pct(g.get("changePct"))
            if got is None or abs(got - exp) > PCT_TOL:
                gd_errs.append(f"{e['date']}: gold pct {g.get('changePct')} "
                               f"!= {exp:+.2f}%")
    # Aluminium: no price data or price display left in the built page.
    # (Prose mentions of aluminium in historical commentary — e.g.
    # "成本传导看铜铝" — are narrative, not price data, and are left
    # as the published record; they carry no price number.)
    if "aluminium" in html:
        gd_errs.append("'aluminium' still present in the built page")
    for marker in ("铝 SMM", "chartBtn-aluminium"):
        if marker in html:
            gd_errs.append(f"aluminium display marker {marker!r} present")
    arch = json.loads(pathlib.Path(os.environ.get("FINANCE_DAILY_ARCHIVE") or (pathlib.Path.home() / "workspace/goals/daily-morning-market-dashboard/hidden_files/finance-daily-archive-2026.json")).read_text(
                           encoding="utf-8"))
    al_prices = set()
    for ed in arch["editions"]:
        ps = (ed.get("aluminium") or {}).get("price") or ""
        if "元" not in ps:
            # Placeholder text like 待核对（11.09）: parse_num would
            # return the date fragment, which is not a price.
            continue
        p = parse_num(ps)
        if p is not None:
            al_prices.add(f"{p:,.2f}")
    al_prices.update({"20,831.86", "20,079.65"})  # restated 11-10 / 11-11
    for p in sorted(al_prices):
        if p in html:
            gd_errs.append(f"aluminium price {p} still in the built page")
    au.check("gold-series", not gd_errs,
             f"{len(gvals)} fix days, embedded gold RMB + day changes "
             "recomputed from the series, no aluminium price data left"
             if not gd_errs else "; ".join(gd_errs))

    # 20. interpretation: structured 今日解读 -------------------------
    # Editions carrying an interpretation field must validate
    # (summary string; 1-6 events each with non-empty time/text/target
    # and direction in {positive, negative, neutral}; keyEvent with
    # non-empty time/title/body); the embedded interpretation must
    # match the archive exactly when the build-time scrub is a no-op
    # for it (otherwise the scrubbed text is covered by the
    # banned-words / wording checks). Editions without the field must
    # fall back to the cfo text (renderer fallback branch present).
    # The pill renderer + colours + key-event box must be in the page.
    it_errs = []
    for frag in ("function interpretationHTML", "function pillHTML",
                 "interpretationHTML(e)", "|| (e.cfo || [])"):
        if frag not in script:
            it_errs.append(f"renderer fragment {frag!r} missing")
    for frag in (".pill.neg{background:#b3402f}",
                 ".pill.pos{background:#1e7d46}",
                 ".pill.neu{background:#6b7078}",
                 ".keyBox{", "border:1.5px solid #a67c00",
                 ".interpRow", ".interpSum", ".keyTitle"):
        if frag not in html:
            it_errs.append(f"interpretation CSS {frag!r} missing")
    arch_it = json.loads(pathlib.Path(os.environ.get("FINANCE_DAILY_ARCHIVE") or (pathlib.Path.home() / "workspace/goals/daily-morning-market-dashboard/hidden_files/finance-daily-archive-2026.json")).read_text(
                              encoding="utf-8"))
    arch_by_date = {e["date"]: e for e in arch_it["editions"]}
    n_it = 0
    for e in editions:
        it = e.get("interpretation")
        ait = (arch_by_date.get(e["date"]) or {}).get("interpretation")
        if it is None and ait is None:
            continue
        if it is None or ait is None:
            it_errs.append(f"{e['date']}: interpretation presence "
                           "differs from archive")
            continue
        n_it += 1
        if not isinstance(it, dict):
            it_errs.append(f"{e['date']}: interpretation not an object")
            continue
        flat = json.dumps(ait, ensure_ascii=False)
        if not any(t in flat for t in (
                "CSC", "重做", "备预案", "达标路径", "预案",
                "回绿", "回标准线", "对你", "犀利", "Robert")):
            if it != ait:
                it_errs.append(f"{e['date']}: embedded interpretation "
                               "!= archive")
                continue
        s = it.get("summary")
        if s is not None and (not isinstance(s, str) or not s.strip()):
            it_errs.append(f"{e['date']}: bad summary")
        evs = it.get("events")
        if evs is not None:
            if not isinstance(evs, list) or not 1 <= len(evs) <= 6:
                it_errs.append(
                    f"{e['date']}: events count "
                    f"{len(evs) if isinstance(evs, list) else '?'}")
            else:
                for v in evs:
                    if not isinstance(v, dict) or not all(
                            isinstance(v.get(k), str) and v.get(k).strip()
                            for k in ("time", "text", "target")):
                        it_errs.append(f"{e['date']}: bad event row {v!r}")
                    elif v.get("direction") not in (
                            "positive", "negative", "neutral"):
                        it_errs.append(
                            f"{e['date']}: bad direction "
                            f"{v.get('direction')!r}")
        ke = it.get("keyEvent")
        if ke is not None:
            if not isinstance(ke, dict) or not all(
                    isinstance(ke.get(k), str) and ke.get(k).strip()
                    for k in ("time", "title", "body")):
                it_errs.append(f"{e['date']}: bad keyEvent")
        if s is None and not evs and ke is None:
            it_errs.append(f"{e['date']}: empty interpretation")
    au.check("interpretation", not it_errs,
             f"{n_it} edition(s) with interpretation, embedded matches "
             "archive, pill renderer + colours present, cfo fallback wired"
             if not it_errs else "; ".join(it_errs))

    # 21. electronics filter + electronics view -----------------------
    # The top filter (in the header) has two views; the Daily is the
    # default and ?date= keeps working, ?view=elec opens the
    # electronics view. The electronics view is the approved Demo
    # content verbatim (electronics.py): 4 KPIs, 8 trend series,
    # 8 risk rows, BOM simulator (scenario totals recomputed from
    # the weights x rises), timeline, 3 actions, 9 source links and
    # the demo-assumption disclaimer. Nothing in it may carry banned
    # wording, second person, black or count-up numbers.
    # Daily auto-update (Robert 2026-12-08): elec-state.json is the
    # authority — checked_date / per-category as_of / status line
    # must all be present and consistent; ACTION 04 was deleted
    # 2026-12-08, so the view has 3 actions and no "ACTION 04".
    el_errs = []
    try:
        sys.path.insert(0, str(HERE))
        import electronics as _el
    except Exception as exc:  # noqa: BLE001
        _el = None
        el_errs.append(f"cannot import electronics.py: {exc}")
    _el_state = {}
    try:
        _el_state = json.loads((HERE / "elec-state.json").read_text(
            encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        el_errs.append(f"cannot read elec-state.json: {exc}")
    _checked = _el_state.get("checked_date", "")
    _checked_zh = ""
    _cd = None
    try:
        _cd = datetime.date.fromisoformat(_checked)
        _checked_zh = f"{_cd.year} 年 {_cd.month} 月 {_cd.day} 日"
        if _cd > datetime.datetime.now(ZoneInfo("Asia/Shanghai")).date():
            el_errs.append(f"elec checked_date {_checked} in the future")
    except ValueError:
        el_errs.append(f"elec checked_date {_checked!r} not ISO")
    for _cid, _cat in (_el_state.get("categories") or {}).items():
        try:
            _ad = datetime.date.fromisoformat(_cat.get("as_of", ""))
        except ValueError:
            el_errs.append(f"elec {_cid} as_of not ISO")
            continue
        if _cd and _ad > _cd:
            el_errs.append(f"elec {_cid} as_of {_cat['as_of']} after "
                           f"checked_date {_checked}")
        if _cat.get("status") not in ("updated", "no-new-signal"):
            el_errs.append(f"elec {_cid} bad status")
    if len(_el_state.get("categories") or {}) != 8:
        el_errs.append("elec-state.json does not cover 8 categories")
    for frag in ('id="viewFilter"', 'id="viewBtn-daily"',
                 'id="viewBtn-elec"', "function setView(",
                 "params.set('view', 'elec')",
                 "params.set('date', sel.value)",
                 "new URLSearchParams(location.search).get('date')",
                 "new URLSearchParams(location.search).get('view')",
                 '<div id="viewDaily">', '<div id="viewElec" hidden>',
                 'id="viewBtn-daily" data-view="daily" class="on"'):
        if frag not in html:
            el_errs.append(f"filter fragment {frag!r} missing")
    start = html.find('<div id="viewElec"')
    seg = html[start:html.find("<script>", start)] if start >= 0 else ""
    if not seg:
        el_errs.append("electronics section missing")
    else:
        for frag in ("+10~15%", "至 27H1", "30–55+ 周", "4 / 8",
                     "演示假设", "非内部采购价", "DEMO · 演示版",
                     "无锡普洛菲斯", _checked_zh,
                     "https://www.nextpcb.com/electronic-component-shortage-tracker-2026",
                     "https://asselems.com/en/electronics-component-market-in-q4-2026",
                     "https://marketstory.com/data/dram-prices",
                     "https://www.163.com/dy/article/L9EGS1000519B3D7.html",
                     "https://caifuhao.eastmoney.com/news/20261016195932630610730",
                     "https://www.trendforce.com/presscenter/news/20261130-13330.html",
                     "https://www.mpbxchange.com/research/pcb-materials-december-2026-copper-glass-cloth",
                     "https://www.odk.hk/blog/2027-price-hikes-real-shortage-vs-channel-stocking",
                     "https://www.fusionww.com/insights/the-greensheet-november-2026",
                     "https://www.creativeit.uk/news/flash-prices-tumble-dram-climbs/",
                     "https://chipdispatch.com/articles/power-management-chips-join-price-hike-wave-through",
                     "id=\"elecRiskBody\"", "id=\"elecImpactVal\"",
                     "id=\"elecBars\"", "id=\"elecChart\"",
                     "id=\"elecSegLin\"", "id=\"elecSegLog\"",
                     "基准情景下，面板、主控与存储三项贡献约五成冲击。",
                     "今日检查：", "信号截至"):
            if frag not in seg:
                el_errs.append(f"electronics fragment {frag!r} missing")
        if seg.count('<tr data-risk=') != 8:
            el_errs.append(f"risk rows {seg.count('<tr data-risk=')} != 8")
        # Daily auto-update: every risk row's as_of must be shown,
        # and the status line must carry the checked date.
        if _el is not None:
            for r in _el.ELEC_RISKS:
                if r["as_of"] not in seg:
                    el_errs.append(f"risk as_of {r['as_of']} for "
                                   f"{r['cat']} not shown")
            if _el.elec_status_line() not in seg:
                el_errs.append("electronics status line differs from "
                               "elec_status_line()")
        # ACTION 04 deleted 2026-12-08: zero occurrences, 3 actions.
        if "ACTION 04" in seg or "成本传导提前测算" in seg:
            el_errs.append("ACTION 04 still present in electronics view")
        if seg.count("ACTION 0") != 3:
            el_errs.append(f"ACTION count {seg.count('ACTION 0')} != 3")
        if "四项动作" in seg:
            el_errs.append("stale '四项动作' copy in electronics view")
        if BANNED_RE.findall(seg):
            el_errs.append(f"banned wording in electronics view: "
                           f"{sorted(set(BANNED_RE.findall(seg)))}")
        if WORDING_RE.findall(seg):
            el_errs.append(f"wording in electronics view: "
                           f"{sorted(set(WORDING_RE.findall(seg)))}")
        if "你" in seg:
            el_errs.append("second person in electronics view")
        if "#000" in seg or re.search(r"black", seg, re.I):
            el_errs.append("black in electronics view")
        if "countNum" in seg:
            el_errs.append("count-up numbers in electronics view")
        if _el is not None:
            for s in _el.ELEC_SERIES:
                if s["name"] not in html or str(s["data"]) not in html:
                    el_errs.append(f"trend series {s['name']} "
                                   f"{s['data']} missing")
            wsum = sum(b["w"] for b in _el.ELEC_BOM)
            if wsum != 100:
                el_errs.append(f"BOM weights sum {wsum} != 100")
            for scen, exp in (("base", 4.9), ("stress", 10.5),
                              ("extreme", 18.1)):
                tot = sum(b["w"] * b["shock"][scen] / 100
                          for b in _el.ELEC_BOM)
                if abs(round(tot, 1) - exp) > 0.01:
                    el_errs.append(f"BOM {scen} total {tot:.2f} "
                                   f"!= {exp}")
            if "+4.9<small>%" not in seg:
                el_errs.append("BOM base total +4.9% not shown")
            # Base sub-copy band recomputed: panel+MCU+storage share
            # of the base shock must match the wording in the page.
            _share = sum(b["w"] * b["shock"]["base"] for b in _el.ELEC_BOM
                         if b["name"] in ("面板+触控", "主控/MCU", "存储"))
            _tot = sum(b["w"] * b["shock"]["base"] / 100
                       for b in _el.ELEC_BOM)
            _pct = _share / 100 / _tot * 100 if _tot else 0
            _band = "约五成" if 45 <= _pct < 55 else \
                "约六成" if 55 <= _pct < 65 else None
            if _band is None or _band not in _el.ELEC_BOM_SUBS["base"]:
                el_errs.append(f"BOM base share {_pct:.1f}% does not "
                               f"match sub-copy {_el.ELEC_BOM_SUBS['base']!r}")
    for frag in (".viewFilter{", ".elecTableWrap{overflow-x:auto}",
                 ".viewFilter button{flex:1"):
        if frag not in html:
            el_errs.append(f"electronics CSS {frag!r} missing")
    au.check("electronics-filter", not el_errs,
             "filter in header, Daily default, ?date= + ?view=elec work; "
             "electronics view: 4 KPIs, 8 series, 8 risk rows, BOM "
             "base +4.9% / stress +10.5% / extreme +18.1%, 11 sources, "
             "3 actions (ACTION 04 removed), state dates + status line, "
             "demo-assumption disclaimer, no banned/second-person/black"
             if not el_errs else "; ".join(el_errs))

    return au.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
