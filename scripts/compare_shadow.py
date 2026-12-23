#!/usr/bin/env python3
"""Compare shadow fetch against the published edition FOR THE SAME data date.

SMM row date (MM-DD) selects the archive edition by dataDate. GitHub
schedule can run hours late, so fetched prices may be newer than the
latest published edition: that is PENDING (recorded, exit 0), not FAIL.
Mismatch on a matched date, or fetch errors, is FAIL (exit 1)."""
import argparse, json, os, pathlib, re

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prices", required=True); ap.add_argument("--out", required=True)
    args = ap.parse_args()
    shadow = json.loads(pathlib.Path(args.prices).read_text(encoding="utf-8"))
    arch = json.loads(pathlib.Path(os.environ["FINANCE_DAILY_ARCHIVE"]).read_text(encoding="utf-8"))
    smm = (shadow.get("sources") or {}).get("smm") or {}
    row_date = next((v.get("date") for v in smm.values()), None)  # MM-DD
    ed = None
    if row_date:
        for e in arch["editions"]:
            if (e.get("dataDate") or "").endswith(row_date):
                ed = e
    lines = [f"## shadow compare — SMM data date {row_date}, "
             f"published edition {ed['date'] if ed else 'none yet'}", ""]
    if shadow.get("errors"):
        lines.append(f"- fetch errors: {'; '.join(shadow['errors'])}")
        lines.append("\nVerdict: FAIL")
        pathlib.Path(args.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(lines[-1]); return 1
    if ed is None:
        for key in ("silver", "copper", "aluminium"):
            lines.append(f"- {key}: shadow={shadow.get('prices_ex_vat', {}).get(key)} (awaiting published edition)")
        lines.append("\nVerdict: PENDING")
        pathlib.Path(args.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(lines[-1]); return 0
    ok = True
    for key in ("silver", "copper", "aluminium"):
        pub_raw = str((ed.get(key) or {}).get("price") or "")
        m = re.search(r"[\d,]+\.?\d*", pub_raw)
        pub = float(m.group(0).replace(",", "")) if m else None
        got = shadow.get("prices_ex_vat", {}).get(key)
        match = pub is not None and got is not None and abs(pub - got) <= 0.01
        ok = ok and bool(match)
        lines.append(f"- {key}: published={pub} shadow={got} {'OK' if match else 'MISMATCH'}")
    lines.append(f"\nVerdict: {'PASS' if ok else 'FAIL'}")
    pathlib.Path(args.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(lines[-1])
    return 0 if ok else 1

if __name__ == "__main__":
    raise SystemExit(main())
