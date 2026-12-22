#!/usr/bin/env python3
"""Shadow-mode price fetch for Finance Daily repo automation.

Sources (same chain-verified paths as the manual flow, Robert 2026-11-11):
  copper/aluminium: smm.com.cn/price (SMM spot average, no login)
  silver:           smm.cn/smm_price (1# silver range, midpoint)
  gold:             LBMA PM fix (westmetall/kitco table) -- TODO wire parser
Fail-closed: any source unreachable or unparseable -> exit 1, no numbers
invented, shadow run recorded as FAILED with reason. Backup sources
(长江有色/生意社/SAFE/westmetall) are NOT used until qualified
(>=2 weeks shadow, Robert 2026-12-15).
Ex-VAT basis: divide by 1.13. Chain check vs previous archive edition is
done in compare_shadow.py.
"""
import argparse, json, re, sys, urllib.request

UA = {"User-Agent": "Mozilla/5.0"}

def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=15) as r:
        if r.status != 200:
            raise RuntimeError(f"{url} HTTP {r.status}")
        return r.read().decode("utf-8", "ignore")

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = {"sources": {}, "prices_ex_vat": {}, "errors": []}
    try:
        html = fetch("https://www.smm.com.cn/price")
        out["sources"]["smm_price_bytes"] = len(html)
        # Parser to be pinned against live page structure during shadow
        # week 1; until then record raw reachability only, never guess.
        out["errors"].append("copper/aluminium parser not yet pinned")
    except Exception as e:
        out["errors"].append(f"smm.com.cn/price: {e}")
    try:
        html = fetch("https://www.smm.cn/smm_price")
        out["sources"]["smm_silver_bytes"] = len(html)
        out["errors"].append("silver parser not yet pinned")
    except Exception as e:
        out["errors"].append(f"smm.cn/smm_price: {e}")
    out["errors"].append("gold LBMA PM parser not yet wired")
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    if out["errors"]:
        print("SHADOW FETCH INCOMPLETE:", "; ".join(out["errors"]), file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
