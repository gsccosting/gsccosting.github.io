#!/usr/bin/env python3
"""Compare shadow fetch against the LIVE published edition (gsccosting.github.io).

Why not the repo archive: data/finance-daily-archive-2026.json in the repo is
not synced daily (stuck at the 2026-12-22 edition), so comparing against it
is PENDING forever. The live index.html embeds the published editions
(scrubbed) as `const DATA = {...}`; silver/copper are in it, aluminium is
not (replaced by gold on the site; aluminium is covered by the separate
backup-source validation).

Timing (the part that makes a plain date-match useless on weekdays):
the shadow runs 11:00 CST and fetches TODAY's SMM row (Robert 2026-12-24:
same-day data), but today's row only enters the published edition tomorrow
morning. So per metal:
  - row date == a published edition's dataDate
        -> direct compare of ex-VAT prices (weekends/holidays/delayed runs)
  - row date newer than the latest published dataDate
        -> chain check: latest published ex-VAT * 1.13 + SMM change
           == today's SMM midpoint (inc-VAT). This is the same chain
           arithmetic the manual flow uses to verify SMM, and it gives a
           real PASS/FAIL the same day instead of eternal PENDING.
  - row date older than latest published but no edition matches
        -> PENDING (recorded, exit 0); should not happen, kept fail-safe.
Mismatch, fetch errors, or live page unreachable/unparseable -> FAIL (exit 1).
Aluminium: SKIP with reason (not on the website), never blocks the verdict.
"""
import argparse, gzip, json, os, pathlib, re, time, urllib.request

LIVE_URL = os.environ.get("FINANCE_DAILY_LIVE_URL", "https://gsccosting.github.io/")
# For local simulation: FINANCE_DAILY_LIVE_INDEX=/path/to/index.html
LIVE_INDEX_FILE = os.environ.get("FINANCE_DAILY_LIVE_INDEX")

HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/120.0 Safari/537.36"),
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Accept-Encoding": "gzip",
}


def load_live_editions():
    if LIVE_INDEX_FILE:
        page = pathlib.Path(LIVE_INDEX_FILE).read_text(encoding="utf-8")
    else:
        last = None
        page = None
        for attempt in range(3):
            try:
                req = urllib.request.Request(LIVE_URL, headers=HEADERS)
                with urllib.request.urlopen(req, timeout=20) as r:
                    if r.status != 200:
                        raise RuntimeError(f"{LIVE_URL} HTTP {r.status}")
                    body = r.read()
                    if r.headers.get("Content-Encoding") == "gzip":
                        body = gzip.decompress(body)
                    page = body.decode("utf-8", "ignore")
                break
            except Exception as e:  # transient network: retry, then fail-closed
                last = e
                if attempt < 2:
                    time.sleep(10)
        if page is None:
            raise RuntimeError(f"live index unreachable after 3 tries: {last}")
    marker = "const DATA = "
    i = page.find(marker)
    if i < 0:
        raise RuntimeError("live index: const DATA not found")
    data, _ = json.JSONDecoder().raw_decode(page[i + len(marker):])
    editions = data.get("editions") or []
    if not editions:
        raise RuntimeError("live index: no editions in DATA")
    return editions


def parse_mmdd(s):
    """'12-25' or '12月25日' -> (12, 25); else None."""
    if not s:
        return None
    m = re.fullmatch(r"(\d{1,2})-(\d{1,2})", str(s).strip())
    if m:
        return int(m.group(1)), int(m.group(2))
    m = re.fullmatch(r"(\d{1,2})月(\d{1,2})日", str(s).strip())
    if m:
        return int(m.group(1)), int(m.group(2))
    return None


def newer(a, b):
    """Is MM-DD a strictly newer than b, allowing Dec -> Jan wrap?"""
    if a == b:
        return False
    if a[0] == 1 and b[0] == 12:
        return True
    if a[0] == 12 and b[0] == 1:
        return False
    return a > b


def published_price(edition, key):
    raw = str((edition.get(key) or {}).get("price") or "")
    m = re.search(r"[\d,]+\.?\d*", raw)
    return float(m.group(0).replace(",", "")) if m else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prices", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    shadow = json.loads(pathlib.Path(args.prices).read_text(encoding="utf-8"))
    smm = (shadow.get("sources") or {}).get("smm") or {}
    lines = ["## shadow compare — vs live published edition, per-metal", ""]

    def finish(verdict, code):
        lines.append(f"\nVerdict: {verdict}")
        pathlib.Path(args.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(lines[-1])
        return code

    if shadow.get("errors"):
        lines.append(f"- fetch errors: {'; '.join(shadow['errors'])}")
        return finish("FAIL", 1)
    try:
        editions = load_live_editions()
    except Exception as e:
        lines.append(f"- live edition load failed: {e}")
        return finish("FAIL", 1)

    by_data_date = {}
    for e in editions:
        md = parse_mmdd(e.get("dataDate"))
        if md:
            by_data_date[md] = e  # later edition wins on duplicate dataDate
    latest = editions[-1]
    latest_md = parse_mmdd(latest.get("dataDate"))
    lines.append(f"- live latest edition {latest.get('date')} "
                 f"dataDate {latest.get('dataDate')}")

    ok = True
    any_pending = False
    for key in ("silver", "copper", "aluminium"):
        row = smm.get(key) or {}
        if key == "aluminium":
            lines.append(f"- aluminium: SKIP (not on website; shadow="
                         f"{shadow.get('prices_ex_vat', {}).get(key)} "
                         f"date={row.get('date')}; covered by backup-source "
                         f"validation)")
            continue
        md = parse_mmdd(row.get("date"))
        got = shadow.get("prices_ex_vat", {}).get(key)
        if md is None or got is None:
            ok = False
            lines.append(f"- {key}: MISSING shadow date/price "
                         f"(date={row.get('date')} shadow={got})")
            continue
        ed = by_data_date.get(md)
        if ed is not None:
            pub = published_price(ed, key)
            match = pub is not None and abs(pub - got) <= 0.01
            ok = ok and bool(match)
            lines.append(f"- {key}: direct published={pub} shadow={got} "
                         f"dataDate={ed.get('dataDate')} "
                         f"{'OK' if match else 'MISMATCH'}")
        elif latest_md and newer(md, latest_md):
            pub = published_price(latest, key)
            midpoint = row.get("midpoint_inc_vat")
            change = row.get("change")
            if pub is None or midpoint is None or change is None:
                ok = False
                lines.append(f"- {key}: chain inputs missing "
                             f"(published={pub} midpoint={midpoint} "
                             f"change={change})")
                continue
            expected = pub * 1.13 + change
            tol = max(1.0, midpoint * 0.0001)
            match = abs(expected - midpoint) <= tol
            ok = ok and bool(match)
            lines.append(f"- {key}: chain published {pub} x1.13 + change "
                         f"{change} = {expected:.2f} vs shadow midpoint "
                         f"{midpoint} (tol {tol:.2f}) "
                         f"{'OK' if match else 'MISMATCH'}")
        else:
            any_pending = True
            lines.append(f"- {key}: shadow={got} date={row.get('date')} "
                         f"(no matching published edition) PENDING")
    verdict = "FAIL" if not ok else ("PENDING" if any_pending else "PASS")
    return finish(verdict, 0 if ok else 1)


if __name__ == "__main__":
    raise SystemExit(main())
