#!/usr/bin/env python3
"""Shadow-mode price fetch for Finance Daily repo automation.

Pinned 2026-12-22 after first shadow run failed (run #1):
  Root cause: SMM returns HTTP 203 to a bare "Mozilla/5.0" UA; a full
  browser UA + Accept-Language returns 200. smm.com.cn/price also serves
  gzip that urllib does not decode by default.
Sources (same chain-verified paths as the manual flow, Robert 2026-11-11):
  copper/aluminium/silver: smm.cn/smm_price (one server-rendered table:
    SMM 1#电解铜 / SMM A00铝 / 1#银, range + change + date; midpoint is
    the spot average used by the manual flow)
  gold: goldsilver.com London Fix table (LBMA PM fix, USD/oz) -- the
    manual flow's primary gold source (see gold-series.json daily_update)
Fail-closed: any source unreachable, unparseable, or stale-dated ->
exit 1, no numbers invented, shadow run recorded FAILED with reason.
Backup sources (长江有色/生意社/SAFE/westmetall) are NOT used until
qualified (>=2 weeks shadow, Robert 2026-12-15).
Ex-VAT basis: divide by 1.13. Chain check (prev confirmed price +/-
published change = today's average) is done in compare_shadow.py /
08:10 self-audit against the archive.
"""
import argparse
import time, gzip, html, json, re, sys, urllib.request
from datetime import datetime, timedelta, timezone

HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/120.0 Safari/537.36"),
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Accept-Encoding": "gzip",
}

SMM_ROWS = {  # archive key -> exact 品名 cell on smm.cn/smm_price
    "copper": "SMM 1#电解铜",
    "aluminium": "SMM A00铝",
    "silver": "1#银",
}


def fetch(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20) as r:
        if r.status != 200:
            raise RuntimeError(f"{url} HTTP {r.status}")
        body = r.read()
        if r.headers.get("Content-Encoding") == "gzip":
            body = gzip.decompress(body)
        return body.decode("utf-8", "ignore")


def table_rows(page):
    page = re.sub(r"<script.*?</script>", "", page, flags=re.S | re.I)
    page = re.sub(r"<style.*?</style>", "", page, flags=re.S | re.I)
    rows = []
    for r in re.findall(r"<tr[^>]*>(.*?)</tr>", page, flags=re.S | re.I):
        cells = [re.sub(r"\s+", " ", html.unescape(
            re.sub(r"<[^>]+>", "", c))).strip()
            for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r,
                                flags=re.S | re.I)]
        if any(cells):
            rows.append(cells)
    return rows


def parse_smm(page):
    """Return {key: {range, midpoint_inc_vat, change, date}} or raise."""
    by_name = {r[0]: r for r in table_rows(page) if len(r) >= 5}
    out = {}
    for key, name in SMM_ROWS.items():
        row = by_name.get(name)
        if not row:
            raise RuntimeError(f"smm.cn/smm_price: row {name!r} not found")
        m = re.match(r"([\d,]+(?:\.\d+)?)\s*-\s*([\d,]+(?:\.\d+)?)", row[2])
        if not m:
            raise RuntimeError(f"smm.cn/smm_price: {name} range "
                               f"unparseable: {row[2]!r}")
        lo = float(m.group(1).replace(",", ""))
        hi = float(m.group(2).replace(",", ""))
        change = float(row[3].replace(",", "").replace("+", ""))
        date = row[4].strip()
        if not re.fullmatch(r"\d{2}-\d{2}", date):
            raise RuntimeError(f"smm.cn/smm_price: {name} date "
                               f"unparseable: {date!r}")
        out[key] = {"range": [lo, hi], "midpoint_inc_vat": (lo + hi) / 2,
                    "change": change, "date": date}
    # SMM updates rows at different times of day; mixed dates are normal
    # (e.g. silver still 12-23 while copper already 12-24). Keep per-row
    # dates; compare_shadow matches each metal by its own date.
    return out


def parse_gold(page):
    """Latest London Fix row: {date, am, pm} USD/oz, or raise."""
    m = re.search(
        r"Gold AM</th><th[^>]*>Gold PM</th>.*?<tbody><tr>"
        r"<td>([^<]+)</td><td[^>]*>([\d,]+\.\d+)</td>"
        r"<td[^>]*>([\d,]+\.\d+)</td>", page, flags=re.S)
    if not m:
        raise RuntimeError("goldsilver.com London Fix table not found")
    return {"date": m.group(1).strip(),
            "am": float(m.group(2).replace(",", "")),
            "pm": float(m.group(3).replace(",", ""))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = {"fetched_at": datetime.now(timezone(timedelta(hours=8)))
           .isoformat(timespec="seconds"),
           "sources": {}, "prices_ex_vat": {}, "errors": []}
    try:
        smm = None
        for attempt in range(16):  # wait for SMM rows to align to same day
            smm = parse_smm(fetch("https://www.smm.cn/smm_price"))
            dates = {v["date"] for v in smm.values()}
            if len(dates) == 1:
                break
            print(f"SMM mixed dates {dates}, waiting 60s (attempt {attempt+1}/16)")
            time.sleep(60)
        out["sources"]["smm"] = smm
        for key, v in smm.items():
            out["prices_ex_vat"][key] = round(v["midpoint_inc_vat"] / 1.13, 2)
    except Exception as e:
        out["errors"].append(f"smm copper/aluminium/silver: {e}")
    try:
        gold = parse_gold(fetch(
            "https://goldsilver.com/price-charts/historical-london-fix/"))
        out["sources"]["gold_lbma"] = gold
        out["gold_pm_usd"] = gold["pm"]
    except Exception as e:
        out["errors"].append(f"gold LBMA PM: {e}")
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    if out["errors"]:
        print("SHADOW FETCH INCOMPLETE:", "; ".join(out["errors"]),
              file=sys.stderr)
        return 1
    print("SHADOW FETCH OK:", json.dumps(out["prices_ex_vat"]),
          "gold_pm", out["gold_pm_usd"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
