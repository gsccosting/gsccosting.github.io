#!/usr/bin/env python3
"""Compare shadow fetch/build against the published (manual-flow) edition.
Writes a markdown row for repo-auto-validation.md. Any mismatch or missing
shadow number = FAIL for that day (never silently pass)."""
import argparse, json, os, pathlib

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prices", required=True); ap.add_argument("--out", required=True)
    args = ap.parse_args()
    shadow = json.loads(pathlib.Path(args.prices).read_text(encoding="utf-8"))
    arch = json.loads(pathlib.Path(os.environ["FINANCE_DAILY_ARCHIVE"]).read_text(encoding="utf-8"))
    ed = arch["editions"][-1]
    lines = [f"## shadow compare — published edition {ed['date']} (data {ed.get('dataDate')})", ""]
    ok = True
    for key in ("silver", "copper", "aluminium"):
        pub = (ed.get(key) or {}).get("price")
        got = shadow.get("prices_ex_vat", {}).get(key)
        match = got is not None and str(got) in str(pub).replace(",", "")
        ok = ok and bool(match)
        lines.append(f"- {key}: published={pub} shadow={got} {'OK' if match else 'MISMATCH/MISSING'}")
    if shadow.get("errors"):
        ok = False
        lines.append(f"- fetch errors: {'; '.join(shadow['errors'])}")
    lines.append(f"\nVerdict: {'PASS' if ok else 'FAIL'}")
    pathlib.Path(args.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(lines[-1])
    return 0 if ok else 1

if __name__ == "__main__":
    raise SystemExit(main())
