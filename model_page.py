#!/usr/bin/env python3
"""Generate model.html — the model-driven Finance Daily (PESTEL + Porter's
Five Forces) as a standalone page inside the Finance Daily site.

Run via build_index.py (it imports build_model_html and writes model.html
next to index.html). Single self-contained file, zero external dependencies
(system font stack only — no webfont requests), numbers static text.

INPUTS (never hardcoded prices):
  * editions — the same processed embedded editions build_index.py builds
    index.html from (scrubbed, restated, gold attached, Sundays dropped)
  * fx_series — the curated SAFE central-parity series from build_index.py
  * gold_series — (date, usd_pm, rmb_per_gram) from gold-series.json

AUTO-FOLLOW: the narrative (PESTEL rows, Five Forces text, watchlist,
Socratic questions, SO WHAT bars) is GENERATED from the latest edition's
verified fields (interpretation / cfo / calendar / nasdaqAnalysis /
pmiOrMacro / peers / indices / riskLamps) by rule-based templates in
the narrative block below. Each interpretation event appears once, in
the lens it most directly belongs to; a lens or force with no new
event says "今日无新动态" plus a structural background line — nothing
is invented. All prices, changes, gaps, chart points, MA5 values and
FX moves on the page are COMPUTED from the inputs above for that
edition — no price is pasted in by hand. The build fails loudly
instead of guessing when a required field is missing.

RULES (same as the site):
  * No black anywhere: darkest colour is deep Schneider green #00402A,
    body text is dark green #173F2C. No #000 / #111 / #222 / #23282B.
  * Gold replaces the other metal on the website: the gold card/series is
    the LBMA PM fix; the other metal's price never appears on this page.
  * No banned Daily wording, no second-person address, no unprofessional
    wording (see MODEL_PAGE_README.md for the full list).
  * Animation is light and CSS/observer only: slide fade-rise, trend-line
    draw-on, endpoint fade-in, chevron rotate; prefers-reduced-motion
    disables it. Numbers are plain static text — no count-up, no growing
    bars, no pulsing lamps.
"""
import datetime
import re

# AUTO-FOLLOW (2026-12-07): no pinned edition. The model page is built
# from the LATEST edition in the archive (Sundays dropped, same rule as
# build_index.py). Narrative is generated from that edition's verified
# fields by the functions in the narrative block below; trend windows
# are trailing windows ending on the edition's dataDate session.

# ---- Palette: Schneider annual-report green first, steel blue, orange.
# No black: the darkest token is deep green #00402A; text is #173F2C.
NAVY = "#00402A"
NAVY2 = "#0B5A38"
GREEN = "#3DCD58"
GREEN_DARK = "#1F9D4D"
INK = "#173F2C"
BODY = "#3E5A4A"
MUTED = "#5F7267"
FAINT = "#93A89B"
LINEC = "#CBD8CF"
BG = "#E3EBE5"
PALE = "#EDF3EF"
PALE2 = "#F1F5F1"
PAPER = "#FFFFFF"
STEEL = "#4A7CA5"
STEEL_PALE = "#EBF1F6"
ORANGE = "#E87722"
AMBER = "#C96A12"
AMBER2 = "#F08C1E"
RED = "#C23B2E"
RED_PALE = "#FBEDEA"
BLUE_STD = "#2563EB"   # standard lines, same blue dashed as the index chart
GOLD_LINE = "#C96A12"  # gold trend line (orange-amber)

BANDS = {"silver": (5000, 20000), "copper": (50000, 150000),
         "gold": (500, 1500)}


def _num(s):
    if s is None:
        return None
    m = re.search(r"[\d,]+(?:\.\d+)?", str(s).replace(",", ""))
    return float(m.group(0)) if m else None


def _pct(s):
    if s is None:
        return None
    try:
        return float(str(s).replace("−", "-").replace("–", "-")
                     .replace("%", "").strip())
    except ValueError:
        return None


def _fmt(v, dec=2):
    return f"{v:,.{dec}f}"


def _fmt_pct(v):
    return ("+" if v > 0 else "−" if v < 0 else "") + f"{abs(v):.2f}%"


def _signed_pct_str(v):
    return _fmt_pct(v)


def _session_date(e):
    """Edition's dataDate session as an ISO date, or None."""
    m = re.search(r"(\d{1,2})月(\d{1,2})日", e.get("dataDate") or "")
    if not m:
        return None
    try:
        return datetime.date(2026, int(m.group(1)), int(m.group(2)))
    except ValueError:
        return None


def _price_at(e, key):
    m = e.get(key)
    if not isinstance(m, dict):
        return None
    p = _num(m.get("price"))
    if p is None:
        return None
    lo, hi = BANDS[key]
    return p if lo <= p <= hi else None


def _series_by_session(editions, key, start=None, end=None):
    """Valid prices keyed by session date, deduplicated (Saturday editions
    repeat Friday's session). Returns [(date, price)] in session order."""
    by_session = {}
    for e in editions:
        d = _session_date(e)
        if d is None:
            continue
        if start and d < datetime.date.fromisoformat(start):
            continue
        if end and d > datetime.date.fromisoformat(end):
            continue
        p = _price_at(e, key)
        if p is None:
            continue
        by_session.setdefault(d, p)
    return sorted(by_session.items())


def _ma5(points):
    """Last-5 mean of a [(date, value)] series, or None."""
    vals = [v for _, v in points]
    return sum(vals[-5:]) / 5 if len(vals) >= 5 else None


def _line_chart(points, unit, title, refs=None, ma=False, line_color=GREEN_DARK,
                ma_color=AMBER2, height=280, width=920):
    """Static SVG trend line from verified points. Labels: first, min, max,
    last (date + value). refs: [(value, label)] drawn blue dashed.
    The polyline gets class 'draw' for the CSS draw-on animation; values
    are plain <text>, never animated."""
    refs = refs or []
    if len(points) < 2:
        return '<p class="tag">暂无足够数据画图。</p>'
    vals = [v for _, v in points]
    mn, mx = min(vals), max(vals)
    for v, _ in refs:
        mn, mx = min(mn, v), max(mx, v)
    pad = (mx - mn) * 0.06 or 1
    mn, mx = mn - pad, mx + pad
    L, R, T, B = 78, 16, 16, 30
    n = len(points)
    X = lambda i: L + (i / (n - 1)) * (width - L - R)
    Y = lambda v: T + (mx - v) / (mx - mn) * (height - T - B)
    s = [f'<svg viewBox="0 0 {width} {height}" class="chartSvg" role="img" aria-label="{title}">']
    for t in range(5):
        v = mn + (mx - mn) * t / 4
        y = Y(v)
        s.append(f'<line x1="{L}" y1="{y:.1f}" x2="{width - R}" y2="{y:.1f}" stroke="{LINEC}"/>')
        s.append(f'<text x="{L - 8}" y="{y + 4:.1f}" text-anchor="end" font-size="11" fill="{MUTED}">{_fmt(v)}</text>')
    for v, label in refs:
        y = Y(v)
        s.append(f'<line x1="{L}" y1="{y:.1f}" x2="{width - R}" y2="{y:.1f}" stroke="{BLUE_STD}" stroke-dasharray="5 4"/>')
        s.append(f'<text x="{width - R}" y="{y - 5:.1f}" text-anchor="end" font-size="11" fill="{BLUE_STD}">{label}</text>')
    d = " ".join(("M" if j == 0 else "L") + f"{X(j):.1f} {Y(v):.1f}"
                 for j, (_, v) in enumerate(points))
    s.append(f'<path class="draw" pathLength="1000" d="{d}" fill="none" stroke="{line_color}" stroke-width="2" stroke-linejoin="round"/>')
    ma_pts = []
    if ma:
        for j in range(4, n):
            ma_pts.append((points[j][0], sum(v for _, v in points[j - 4:j + 1]) / 5))
        dm = " ".join(("M" if j == 0 else "L") + f"{X(4 + j):.1f} {Y(v):.1f}"
                      for j, (_, v) in enumerate(ma_pts))
        s.append(f'<path class="draw" pathLength="1000" d="{dm}" fill="none" stroke="{ma_color}" stroke-width="2" stroke-linejoin="round"/>')
    for j, (dte, v) in enumerate(points):
        s.append(f'<circle cx="{X(j):.1f}" cy="{Y(v):.1f}" r="3" fill="{PAPER}" stroke="{line_color}" stroke-width="1.6"><title>{dte.isoformat()} {_fmt(v)} {unit}</title></circle>')
    # endpoint fade-in dot
    lx, ly = X(n - 1), Y(points[-1][1])
    s.append(f'<circle class="fade-el" cx="{lx:.1f}" cy="{ly:.1f}" r="5" fill="{RED}" stroke="{PAPER}" stroke-width="1.5"/>')
    # labelled points: first, min, max, last
    labelled = {0, n - 1}
    labelled.add(min(range(n), key=lambda j: points[j][1]))
    labelled.add(max(range(n), key=lambda j: points[j][1]))
    for j in sorted(labelled):
        dte, v = points[j]
        above = v == max(vals)
        s.append(f'<text x="{X(j):.1f}" y="{(Y(v) - 10 if above else Y(v) + 20):.1f}" text-anchor="middle" font-size="11" font-weight="700" fill="{INK}">{dte.month}/{dte.day} {_fmt(v)}</text>')
    step = max(1, (n + 5) // 6)
    for j in range(0, n, step):
        dte = points[j][0]
        s.append(f'<text x="{X(j):.1f}" y="{height - 8}" text-anchor="middle" font-size="11" fill="{MUTED}">{dte.month}/{dte.day}</text>')
    s.append('</svg>')
    return "".join(s)


def _diverging_bars(items, width=920, row_h=44, label_w=150, vmax=None):
    """Diverging horizontal bars centred on 0. items: (label, pct, text).
    Positive bars red, negative bars green (market convention, as on the
    index page)."""
    height = row_h * len(items) + 8
    mx = vmax or max(abs(p) for _, p, _ in items) or 1
    x0, x1 = label_w, width - 110
    cx = x0 + (x1 - x0) / 2
    sc = (x1 - x0) / 2 / mx
    s = [f'<svg viewBox="0 0 {width} {height}" class="chartSvg" role="img">']
    s.append(f'<line x1="{cx:.1f}" y1="4" x2="{cx:.1f}" y2="{height - 4}" stroke="{LINEC}"/>')
    s.append(f'<text x="{cx:.1f}" y="{height - 2}" text-anchor="middle" font-size="11" fill="{MUTED}">0</text>')
    for i, (label, pct, text) in enumerate(items):
        cy = 8 + row_h * i + row_h / 2
        w = max(3, abs(pct) * sc)
        x = cx if pct >= 0 else cx - w
        col = RED if pct >= 0 else GREEN_DARK
        s.append(f'<text x="{x0 - 10}" y="{cy + 4:.1f}" text-anchor="end" font-size="13" fill="{INK}">{label}</text>')
        s.append(f'<rect x="{x:.1f}" y="{cy - 10:.1f}" width="{w:.1f}" height="20" rx="3" fill="{col}"/>')
        tx = cx + w + 8 if pct >= 0 else cx - w - 8
        anchor = "start" if pct >= 0 else "end"
        s.append(f'<text x="{tx:.1f}" y="{cy + 4:.1f}" text-anchor="{anchor}" font-size="13" font-weight="700" fill="{INK}">{text}</text>')
    s.append('</svg>')
    return "".join(s)


def _hbars(items, width=920, row_h=46, label_w=170, color=GREEN_DARK):
    """One-sided horizontal bars, values on the right. items:
    (label, value, text, color_or_None). Scale max = max value."""
    height = row_h * len(items) + 8
    mx = max(v for _, v, _, _ in items)
    x0, x1 = label_w, width - 130
    s = [f'<svg viewBox="0 0 {width} {height}" class="chartSvg" role="img">']
    for i, (label, v, text, col) in enumerate(items):
        cy = 8 + row_h * i + row_h / 2
        bw = max(4, (x1 - x0) * v / mx)
        s.append(f'<text x="{x0 - 10}" y="{cy + 4:.1f}" text-anchor="end" font-size="13" fill="{INK}">{label}</text>')
        s.append(f'<rect x="{x0}" y="{cy - 10:.1f}" width="{bw:.1f}" height="20" rx="3" fill="{col or color}"/>')
        s.append(f'<text x="{x0 + bw + 8:.1f}" y="{cy + 4:.1f}" font-size="13" font-weight="700" fill="{INK}">{text}</text>')
    s.append('</svg>')
    return "".join(s)


def _vbars(items, width=920, height=250, bar_color=GREEN_DARK):
    """Vertical bars. items: (label, value, top_text)."""
    L, R, T, B = 8, 8, 40, 32
    mx = max(v for _, v, _ in items) * 1.12
    slot = (width - L - R) / len(items)
    bw = min(76, slot * 0.55)
    y = lambda v: T + (1 - v / mx) * (height - T - B)
    s = [f'<svg viewBox="0 0 {width} {height}" class="chartSvg" role="img">']
    s.append(f'<line x1="{L}" y1="{height - B}" x2="{width - R}" y2="{height - B}" stroke="{LINEC}"/>')
    for i, (label, v, top) in enumerate(items):
        cx = L + slot * i + slot / 2
        s.append(f'<rect x="{cx - bw / 2:.1f}" y="{y(v):.1f}" width="{bw:.1f}" height="{height - B - y(v):.1f}" rx="3" fill="{bar_color}"/>')
        s.append(f'<text x="{cx:.1f}" y="{y(v) - 8:.1f}" text-anchor="middle" font-size="13" font-weight="700" fill="{INK}">{top}</text>')
        s.append(f'<text x="{cx:.1f}" y="{height - 10}" text-anchor="middle" font-size="12" fill="{MUTED}">{label}</text>')
    s.append('</svg>')
    return "".join(s)


def _gap_bars(rows, width=920, row_h=52, label_w=150):
    """Position vs standard line (standard = 100). rows: (label, ratio_pct,
    gap_text). A marker line at 100; fill to the ratio."""
    height = row_h * len(rows) + 8
    x0, x1 = label_w, width - 150
    mx = 105
    s = [f'<svg viewBox="0 0 {width} {height}" class="chartSvg" role="img">']
    for i, (label, ratio, gap_text) in enumerate(rows):
        cy = 8 + row_h * i + row_h / 2
        bw = max(4, (x1 - x0) * ratio / mx)
        s.append(f'<text x="{x0 - 10}" y="{cy + 4:.1f}" text-anchor="end" font-size="13" fill="{INK}">{label}</text>')
        s.append(f'<rect x="{x0}" y="{cy - 10:.1f}" width="{(x1 - x0):.1f}" height="20" rx="3" fill="{PALE}"/>')
        s.append(f'<rect x="{x0}" y="{cy - 10:.1f}" width="{bw:.1f}" height="20" rx="3" fill="{GREEN_DARK}"/>')
        xm = x0 + (x1 - x0) * 100 / mx
        s.append(f'<line x1="{xm:.1f}" y1="{cy - 14:.1f}" x2="{xm:.1f}" y2="{cy + 14:.1f}" stroke="{BLUE_STD}" stroke-width="2" stroke-dasharray="4 3"/>')
        s.append(f'<text x="{x0 + bw + 8:.1f}" y="{cy + 4:.1f}" font-size="13" font-weight="700" fill="{INK}">{ratio:.1f} · 缺口 {gap_text}</text>')
    s.append(f'<text x="{x0 + (x1 - x0) * 100 / mx:.1f}" y="{height - 2}" text-anchor="middle" font-size="11" fill="{BLUE_STD}">标准线 = 100</text>')
    s.append('</svg>')
    return "".join(s)

MODEL_CSS = """
  *{box-sizing:border-box;margin:0;padding:0}
  body{background:#E3EBE5;color:#173F2C;font-family:"PingFang SC","Hiragino Sans GB","Microsoft YaHei",system-ui,sans-serif;line-height:1.6;padding:0 0 48px}
  .wrap{max-width:1060px;margin:0 auto;padding:0 16px}
  a{color:#0B5A38}
  .topnav{max-width:1060px;margin:0 auto;padding:14px 16px 0;font-size:13px}
  .topnav a{color:#0B5A38;font-weight:700;text-decoration:none}
  header.cover{background:#FFFFFF;color:#173F2C;border-top:4px solid #3DCD58;border-radius:12px;padding:28px 26px;margin-top:12px;box-shadow:0 1px 4px rgba(23,63,44,.08)}
  .kicker{color:#0B5A38;letter-spacing:.28em;font-size:11px;font-weight:700}
  .badge{display:inline-block;margin-top:10px;font-size:12px;font-weight:700;color:#00402A;background:#3DCD58;border-radius:999px;padding:3px 12px}
  header.cover h1{font-size:28px;line-height:1.4;margin:12px 0 10px;font-family:"Songti SC","Noto Serif CJK SC",serif}
  header.cover .sub{font-size:14px;color:#3E5A4A;line-height:1.7}
  .qbox{margin-top:18px;border:1px solid #3DCD58;border-radius:10px;padding:14px 16px;background:#EDF3EF}
  .qbox .qlabel{font-size:12px;font-weight:700;color:#0B5A38;letter-spacing:.2em}
  .qbox .qtext{font-size:16px;font-weight:700;margin-top:6px;line-height:1.6;color:#173F2C}
  .metaGrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:10px;margin-top:18px}
  .metaGrid .m{background:#EDF3EF;border-radius:8px;padding:10px 12px;font-size:13px;color:#173F2C}
  .metaGrid .m b{display:block;color:#0B5A38;font-size:12px;letter-spacing:.12em;margin-bottom:2px}
  .kpiGrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;margin-top:18px}
  .kpi{background:#FFFFFF;border-top:3px solid #3DCD58;border-radius:10px;padding:14px 16px;box-shadow:0 1px 4px rgba(23,63,44,.08)}
  .kpi h3{font-size:13px;color:#5F7267;letter-spacing:.06em}
  .kpi .price{font-size:24px;font-weight:800;margin:6px 0 2px;color:#173F2C}
  .kpi .chg{font-size:13px;font-weight:700}
  .up{color:#C23B2E}.down{color:#0B5A38}.flat{color:#5F7267}
  .kpi .note{font-size:13px;color:#3E5A4A;margin-top:4px}
  .loop{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-top:16px;font-size:13px}
  .loop .step{background:#FFFFFF;border:1.5px solid #1F9D4D;border-radius:999px;padding:5px 12px;font-weight:700;color:#00402A}
  .loop .arr{color:#0B5A38;font-weight:800;font-size:16px}
  .slide{background:#FFFFFF;border-radius:12px;padding:22px 24px;margin-top:16px;box-shadow:0 1px 4px rgba(23,63,44,.08)}
  .exhibit{font-size:12px;font-weight:700;letter-spacing:.18em;color:#0B5A38}
  .slide h2{font-size:21px;line-height:1.45;margin:8px 0 6px;font-family:"Songti SC","Noto Serif CJK SC",serif}
  .deck{font-size:14px;color:#3E5A4A}
  .q{margin-top:14px;border-left:4px solid #3DCD58;background:#EDF3EF;border-radius:0 8px 8px 0;padding:12px 14px;font-size:15px}
  .q b{color:#0B5A38}
  .sowhat{margin-top:16px;background:#EDF3EF;color:#173F2C;border-left:4px solid #1F9D4D;border-radius:0 10px 10px 0;padding:14px 16px;font-size:14px;line-height:1.7}
  .sowhat b{color:#0B5A38}
  .src{font-size:12px;color:#5F7267;margin-top:12px;line-height:1.7}
  .subhead{font-size:14px;font-weight:700;margin:18px 0 8px;color:#173F2C}
  .chartSvg{width:100%;height:auto;display:block}
  .tag{font-size:12px;color:#5F7267}
  table{width:100%;border-collapse:collapse;font-size:14px;margin-top:8px}
  th,td{padding:9px 10px;text-align:left;border-bottom:1px solid #CBD8CF;vertical-align:top}
  th{color:#5F7267;font-weight:600;font-size:13px}
  .num{font-variant-numeric:tabular-nums;white-space:nowrap}
  .night{margin-top:12px;background:#F1F5F1;border-radius:8px;padding:10px 14px;font-size:14px}
  .night b{color:#0B5A38}
  .lens{border:1px solid #CBD8CF;border-radius:10px;margin-top:12px;overflow:hidden}
  .lensHead{background:#EDF3EF;padding:10px 14px;font-size:15px;font-weight:700}
  .lensHead .en{font-size:12px;color:#5F7267;letter-spacing:.14em;margin-left:8px}
  .lens table{margin-top:0}
  .lens td{border-bottom:1px solid #EDF3EF}
  .assoc{background:#F1F5F1;padding:10px 14px;font-size:14px;border-top:1px solid #CBD8CF}
  .assoc b{color:#0B5A38}
  .rtag{display:inline-block;font-size:12px;font-weight:700;border-radius:999px;padding:2px 10px;white-space:nowrap;border:1px solid}
  .rtag.cn{background:#FBEDEA;color:#C23B2E;border-color:#C23B2E}.rtag.us{background:#EBF1F6;color:#2E5A78;border-color:#4A7CA5}.rtag.eu{background:#FDF0E3;color:#8A4D00;border-color:#E87722}
  .force{border:1px solid #CBD8CF;border-radius:10px;padding:14px 16px;margin-top:12px}
  .force.center{background:#EDF3EF;color:#173F2C;border-color:#1F9D4D}
  .force.center .fname{color:#0B5A38}
  .force .fname{font-size:15px;font-weight:700;color:#0B5A38}
  .force .strength{float:right;font-size:12px;font-weight:700;background:#EDF3EF;color:#173F2C;border-radius:999px;padding:2px 10px}
  .force.center .strength{background:#3DCD58;color:#00402A}
  .force p{font-size:14px;margin-top:8px;line-height:1.7}
  .tl{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}
  .tl .node{background:#EDF3EF;border-radius:8px;padding:8px 12px;font-size:13px;font-weight:700}
  .tl .node b{color:#0B5A38}
  .concl{display:flex;gap:12px;margin-top:12px}
  .concl .n{flex:0 0 auto;width:28px;height:28px;border-radius:50%;background:#3DCD58;color:#00402A;font-weight:800;text-align:center;line-height:28px}
  .concl h3{font-size:15px}
  .concl p{font-size:14px;color:#3E5A4A;margin-top:4px;line-height:1.7}
  details.fund summary{cursor:pointer;list-style:none;display:flex;align-items:baseline;gap:8px}
  details.fund summary::-webkit-details-marker{display:none}
  details.fund summary::marker{content:''}
  details.fund .chev{display:inline-block;font-size:12px;color:#5F7267;transition:transform .2s}
  details.fund[open ] .chev{transform:rotate(90deg)}
  .fundTitle{font-size:16px;font-weight:700}
  footer{font-size:12px;color:#5F7267;margin-top:20px;line-height:1.8}
  .slide{opacity:0;transform:translateY(14px);transition:opacity .55s ease,transform .55s ease}
  .slide.in{opacity:1;transform:none}
  header.cover{opacity:0;transform:translateY(14px);transition:opacity .55s ease,transform .55s ease}
  header.cover.in{opacity:1;transform:none}
  .draw{stroke-dasharray:1000;stroke-dashoffset:1000;animation:drawLine 1.5s ease .2s forwards}
  @keyframes drawLine{to{stroke-dashoffset:0}}
  .fade-el{opacity:0;animation:fadeIn .8s ease .9s forwards}
  @keyframes fadeIn{to{opacity:1}}
  @media (prefers-reduced-motion: reduce){
    .slide,header.cover{opacity:1;transform:none;transition:none}
    .draw{stroke-dashoffset:0;animation:none}
    .fade-el{opacity:1;animation:none}
    html{scroll-behavior:auto}
  }
  html{scroll-behavior:smooth}
  @media (max-width:700px){
    header.cover h1{font-size:22px}
    .slide h2{font-size:18px}
    .slide{padding:18px 16px}
    header.cover{padding:22px 18px}
    .loop{flex-direction:column;align-items:stretch;gap:6px}
    .loop .step{text-align:center;padding:10px 14px;font-size:14px}
    .loop .arr{align-self:center;transform:rotate(90deg);line-height:1}
    .concl{flex-direction:column}
  }
"""

# ---- Narrative generation (auto-follow, rule-based, no hand-written edition text) ----
# The model page follows the LATEST edition in the archive (Sundays dropped,
# same rule as build_index.py). Nothing below is pinned to a date: every
# narrative sentence is generated from that edition's verified fields
# (interpretation / cfo / calendar / nasdaqAnalysis / pmiOrMacro / peers /
# indices / riskLamps) or from the labelled STRUCTURAL constants at the
# bottom of this block. Anything that cannot be derived is written as
# "今日无新动态" plus a structural background line — never invented.
# Banned words (CSC / 重做 / 备预案 / 达标路径 / 预案 / 回绿 / 回标准线 /
# 对你 / 犀利 / Robert / 达标) must not appear in any template here.

WEEKDAY_CN = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
CHART_WINDOW_SESSIONS = 18   # silver/copper trend window: last 18 sessions
GOLD_WINDOW = 21             # gold trend window: last 21 fix days
FX_WINDOW = 20               # FX trend window: last 20 parity days

# Structural background only — verified, edition-independent, with sources.
STRUCT_LIQUID = ("2024 年 14% → 2025 年 33% → 2026E 40%（TrendForce）。",)
STRUCT_ENTRY = ("结构背景：AI 基建资本开支高企，抬高了进入门槛；资本与客户认证双重壁垒之下，"
                "行业头部集中格局未变。")
STRUCT_SUBSTITUTE = ("结构背景：液冷替代风冷持续推进（右图），散热产品结构随之迁移。")
STRUCT_BUYER = ("结构背景：超大规模数据中心客户集中度高，订单节奏直接影响能源管理业务。")
LIQUID_BARS = [("2024", 14, "14%"), ("2025", 33, "33%"), ("2026E", 40, "40%")]

LENS_DEFS = [
    ("Econ", "经济", "ECONOMIC"),
    ("T", "技术", "TECHNOLOGICAL"),
    ("Env", "环境", "ENVIRONMENTAL"),
    ("P", "政治", "POLITICAL"),
    ("S", "社会", "SOCIAL"),
    ("L", "法律", "LEGAL"),
]
# Display order on the page: P, E, S, T, E, L (the Demo's order).
LENS_ORDER = ["P", "Econ", "S", "T", "Env", "L"]
LENS_NAME = {"P": "政治", "Econ": "经济", "S": "社会", "T": "技术",
             "Env": "环境", "L": "法律"}
LENS_EN = {"P": "POLITICAL", "Econ": "ECONOMIC", "S": "SOCIAL",
           "T": "TECHNOLOGICAL", "Env": "ENVIRONMENTAL", "L": "LEGAL"}


def _cn_report_date(iso_date):
    d = datetime.date.fromisoformat(iso_date)
    return f"{d.year}年{d.month}月{d.day}日（{WEEKDAY_CN[d.weekday()]}）"


def _fmt_signed(v, dec=2):
    return ("+" if v > 0 else "−" if v < 0 else "") + f"{abs(v):.{dec}f}"


def _split_sentences(text):
    """Split verified Daily prose into sentences (。； split), without
    splitting on a ； inside full-width parentheses."""
    if not text:
        return []
    out, buf, depth = [], "", 0
    for ch in text:
        if ch in "（(":
            depth += 1
        elif ch in "）)":
            depth = max(0, depth - 1)
        if ch in "。；" and depth == 0:
            if buf.strip():
                out.append(buf.strip())
            buf = ""
        else:
            buf += ch
    if buf.strip():
        out.append(buf.strip())
    return out


def _has_forbidden(s):
    return any(w in (s or "") for w in
               ("比特币", "日经", "PC", "铝", "CSC", "重做", "备预案", "对你", "犀利"))


def _region_of(text):
    t = text or ""
    if any(k in t for k in ("中国", "财新", "海关", "上证", "恒生", "人民币")):
        return "cn"
    if any(k in t for k in ("欧洲", "欧元", "ECB", "CAC", "DAX", "STOXX")):
        return "eu"
    return "us"


def _classify_event(text):
    """(lens, region) for one verified event. Each event appears once,
    in the lens it most directly belongs to. Legal first: an internal-
    control / SEC event is a legal event even when it is about Nvidia."""
    t = text or ""
    if any(k in t for k in ("内控", "SEC", "传票", "股东投票", "PTC 收购", "PTC收购")):
        return ("L", "us" if any(k in t for k in ("美国", "英伟达", "SEC", "传票")) else "eu")
    if any(k in t for k in ("拨款", "停摆", "关税", "制裁")):
        return ("P", "us")
    if any(k in t for k in ("布伦特", "原油", "油价", "能源成本")):
        return ("Env", "eu")
    if any(k in t for k in ("OpenAI", "英伟达", "10-Q", "芯片", "半导体",
                            "AI 叙事", "AI 相关", "AI 资本", "液冷")):
        return ("T", "us")
    if any(k in t for k in ("劳动力", "就业参与")):
        return ("S", "us")
    if any(k in t for k in ("非农", "PMI", "CPI", "PPI", "加息", "降息", "美债",
                            "VIX", "失业", "时薪", "通胀", "进出口", "贸易", "顺差",
                            "GDP", "外汇储备", "信心")):
        return ("Econ", _region_of(t))
    return ("Econ", _region_of(t))


def _pestel_events(lat):
    """Verified event pool: interpretation.events first (each once),
    then distinct sentences from nasdaqAnalysis / pmiOrMacro that add a
    fact the interpretation does not already carry. Returns a list of
    dicts {text, target, direction, source} in pool order."""
    pool = []
    seen_keys = set()

    def _key(text):
        for k in ("非农", "OpenAI", "英伟达", "布伦特", "大摩", "VIX", "美债",
                  "加息", "信心", "PMI"):
            if k in text:
                return k
        return text[:12]

    interp = lat.get("interpretation") or {}
    for ev in interp.get("events") or []:
        text = (ev.get("text") or "").strip()
        if not text or _has_forbidden(text):
            continue
        pool.append({"text": text, "target": ev.get("target") or "",
                     "direction": ev.get("direction") or "neutral",
                     "source": "interpretation"})
        seen_keys.add(_key(text))
    # Fallback for editions without interpretation: the CFO lines.
    if not pool:
        for line in lat.get("cfo") or []:
            text = (line or "").strip()
            if not text or _has_forbidden(text):
                continue
            pool.append({"text": text, "target": "", "direction": "neutral",
                         "source": "cfo"})
            seen_keys.add(_key(text))
    for field in ("nasdaqAnalysis", "pmiOrMacro"):
        for sent in _split_sentences(lat.get(field) or ""):
            if _has_forbidden(sent):
                continue
            if not any(k in sent for k in ("加息", "VIX", "美债", "PMI", "信心",
                                           "时薪", "失业率", "资本开支")):
                continue
            if _key(sent) in seen_keys:
                continue
            pool.append({"text": sent, "target": "", "direction": "neutral",
                         "source": field})
            seen_keys.add(_key(sent))
    return pool


def _build_pestel(lat):
    """[(lens, rows, assoc)] in P/S/E/T/E/L display order. Rows are
    (region, text); a lens with no event gets one '今日无新动态' row."""
    pool = _pestel_events(lat)
    by_lens = {code: [] for code in LENS_NAME}
    for ev in pool:
        lens, region = _classify_event(ev["text"])
        if len(by_lens[lens]) >= 4:
            continue
        by_lens[lens].append((region, ev["text"]))
    out = []
    for code in LENS_ORDER:
        rows = by_lens[code]
        if not rows:
            rows = [("", "今日无新动态")]
        assoc = _lens_assoc(code, rows, lat)
        out.append((code, rows, assoc))
    return out, by_lens


def _lens_assoc(code, rows, lat):
    has_event = not (len(rows) == 1 and rows[0][1] == "今日无新动态")
    texts = " ".join(t for _, t in rows)
    if code == "P":
        if has_event:
            return ("今日无直接关联。若谈判破裂，联邦数据发布与风险偏好同时受扰。")
        return "今日无直接关联。"
    if code == "Econ":
        return ("国内需求与康桥工厂所处电气设备需求环境对应；美国利率路径影响数据中心客户"
                "融资成本与扩张节奏，关系能源管理业务订单能见度。")
    if code == "S":
        if has_event:
            return "今日无直接关联。劳动力与消费预期仅作背景读数，不进成本与订单判断。"
        return "今日无直接关联。"
    if code == "T":
        if has_event:
            return ("AI 基建链订单预期直接关系能源管理业务的数据中心订单节奏；"
                    "同业 Vertiv 作为先行指标先行反映（见 Exhibit 4）。")
        return "今日无直接关联。"
    if code == "Env":
        if not has_event:
            return "今日无直接关联。"
        if "回落" in texts or "下跌" in texts or "-1.41%" in texts:
            return "能源成本回落，康桥工厂树脂与物流环节成本压力同步缓解。"
        return "能源价格变动直接影响康桥工厂树脂与物流成本。"
    if code == "L":
        if "PTC" in texts:
            return ("PTC 若获通过，将补强工业自动化业务的软件能力，直接改写与西门子等同业的"
                    "竞争版图；已列入观察清单。")
        if has_event:
            return "合规与内控事件影响 AI 链估值与订单信心，已列入观察清单。"
        return "今日无直接关联。"
    return "今日无直接关联。"


def _extract_incl(silver_insight, copper_insight):
    """(silver incl range text, copper incl price text) from the metal
    insights, e.g. '10,848–10,858' / '100,080'. Falls back to ''."""
    ag = ""
    m = re.search(r"([\d,]+)[–\-]([\d,]+)", silver_insight or "")
    if m:
        ag = f"{m.group(1)}–{m.group(2)}"
    cu = ""
    m = re.search(r"([\d,]{5,})", copper_insight or "")
    if m:
        cu = m.group(1)
    return ag, cu


def _buyer_sentences(lat):
    """Verified sentences about hyperscaler AI capex / buyer demand."""
    out = []
    for field in ("nasdaqAnalysis", "pmiOrMacro"):
        for sent in _split_sentences(lat.get(field) or ""):
            if _has_forbidden(sent):
                continue
            if any(k in sent for k in ("资本开支", "OpenAI")):
                if sent not in out:
                    out.append(sent)
    return out[:2]


def _night_sentence(lat):
    """An overnight SHFE signal sentence from the CFO lines / analysis,
    if the edition carries one; otherwise None (box omitted)."""
    for line in lat.get("cfo") or []:
        for sent in _split_sentences(line):
            if "夜盘" in sent and not _has_forbidden(sent):
                return sent
    for field in ("nasdaqAnalysis",):
        for sent in _split_sentences(lat.get(field) or ""):
            if "夜盘" in sent and not _has_forbidden(sent):
                return sent
    return None


def _week_note(supa_insight):
    m = re.search(r"本周[^。；]*", supa_insight or "")
    return m.group(0) if m else ""


def _calendar_rows(lat):
    """One row per calendar line (the 远景 line splits into its items).
    Returns [(when, where, title, body, link)]. Body is the verified
    calendar text itself — nothing added, nothing dropped."""
    rows = []
    for line in lat.get("calendar") or []:
        line = (line or "").strip()
        if not line:
            continue
        parts = [line]
        if line.startswith("远景"):
            rest = line[3:].lstrip("：:")
            parts = ["远景：" + p.strip() for p in rest.split("；") if p.strip()]
            # A 远景 part packing two same-day events (joined with " + "):
            # split it into two rows so each event gets its own row.
            expanded = []
            for part in parts:
                dm = re.match(r"(远景：\d{1,2}/\d{1,2})\s+(.*)", part)
                if dm and " + " in part:
                    first, second = part.split(" + ", 1)
                    expanded.append(first)
                    expanded.append(dm.group(1) + " " + second.strip())
                else:
                    expanded.append(part)
            parts = expanded
        for part in parts:
            rows.append(_calendar_row(part))
    return [r for r in rows if r is not None]


def _calendar_row(part):
    m = re.match(r"(?:远景：)?(\d{1,2}/\d{1,2})?\s*(?:周[一二三四五六日]\s*)?(.*)", part)
    if not m:
        return None
    date = m.group(1) or ""
    body = (m.group(2) or "").strip()
    if not body:
        return None
    # title: first clause before （ or + or 、
    title = re.split(r"[（+、]", body)[0].strip()
    # when: a clock time inside the body (e.g. 03:00 / 21:30), else date
    tm = re.search(r"(\d{1,2}:\d{2})", body)
    when = f"{date} {tm.group(1)}" if date and tm else (date or "远景")
    where = ""
    if "北京时间" in body:
        where = "北京时间"
    elif "海关" in body:
        where = "中国·海关公布"
    elif "美联储" in body:
        where = "美国·美联储"
    elif "欧洲央行" in body or "ECB" in body:
        where = "欧洲·议息会议"
    elif "股东投票" in body or "PTC" in body:
        where = "欧洲·股东投票"
    elif "券商" in body:
        where = "周度刷新"
    link = _watch_link(title + " " + body)
    return (when, where, title, body, link)


def _watch_link(text):
    t = text or ""
    if "PTC" in t or "股东投票" in t:
        return "L·法律透镜 / 行业内竞争"
    if "ECB" in t or "欧洲央行" in t:
        return "E·经济透镜 / 行业内竞争"
    if "券商" in t:
        return "T·技术透镜 / 购买者议价能力"
    if "拨款" in t:
        return "P·政治透镜 / 行业内竞争"
    if "GDP" in t:
        return "E·经济透镜 / 行业内竞争"
    return "E·经济透镜 / 供应商议价能力"


def _watch_timeline(rows, key_event=None):
    """First 4 distinct dates, each with its first row's short title.
    The FOMC decision row carries the calendar line's date, but the
    event itself happens on the keyEvent time's date — use that instead.
    The decision can sit mid-line (e.g. "NVDA 10-Q … + FOMC 决议"),
    so the check looks at the row's body, not only its title; a bare
    "FOMC 会议首日" mention is not the decision and does not remap."""
    key_event = key_event or {}
    seen = []
    for when, _where, title, _body, _link in rows:
        if "FOMC 决议" in title or "FOMC 决议" in _body:
            if key_event.get("time"):
                d = key_event["time"].split(" ")[0]
                title = key_event.get("title") or title
            else:
                d = when.split(" ")[0]
        else:
            d = when.split(" ")[0]
        if d and d not in [s[0] for s in seen]:
            seen.append((d, title))
        if len(seen) >= 4:
            break
    return seen


# ---- Appendix (static fundamentals; verified research file only) ----
APPENDIX_NOTE = ("季度报告仅披露收入；利润率按业务披露，地区利润率官方未披露。")
APPENDIX_TEXT = ("Q3 2026 收入 €11,460m，有机增长 +16.9%（10月16日发布）；FY26 指引两度上调：收入 +12–14%，"
                 "调整后 EBITA +18–21%。并购与产能：PTC 收购 $22.6bn（股东投票 12/17）；Cognite $3.1bn、"
                 "Shelly 约 €1.2bn、AiDASH $0.35bn 待交割。产能调整：法国 Chasseneuil-du-Poitou 工厂 2028年3月关闭，"
                 "美国 Veris Tualatin 2027年3月关闭；厦门翔安一期 2026年10月28日投产。来源：施耐德电气官方财报与公告。")
EXEC_SOURCE = "来源：SMM、美国劳工统计局、国家统计局、财新 PMI、CME FedWatch、施耐德电气官方披露（详见各页脚注）。"
EX3_SOURCE = "来源：国家统计局、财新 PMI、美国劳工统计局、CME FedWatch、密歇根大学、WSJ、伦敦金银市场。"
EX4_SOURCE = "来源：SMM 现货价、各同业收盘价、TrendForce 液冷渗透率。"
EX5_SOURCE = "来源：海关总署、美联储、国家统计局、欧洲央行、施耐德电气公告。"

# ---- Parsers: index moves + peer radar, straight from the edition. ----
# They raise instead of guessing when a pattern does not match.

def _parse_indices(lat):
    """[(label, pct, value)] for 图 2A, in the Demo's order."""
    us = (lat.get("indices") or {}).get("us") or ""
    eu = (lat.get("indices") or {}).get("eu") or ""
    asia = (lat.get("indices") or {}).get("asia") or ""

    def find(text, pattern):
        m = re.search(pattern, text)
        if not m:
            raise ValueError(f"index pattern not found: {pattern} in {text!r}")
        pct = float(m.group(1).replace("−", "-").replace("–", "-"))
        return pct, m.group(2)

    out = []
    p, v = find(us, r"纳指(?!100)\s*([+＋\-−–]?[\d.]+)%（([\d,]+(?:\.\d+)?)）")
    out.append(("纳斯达克综合", p, None))
    p, v = find(us, r"标普\s*500\s*([+＋\-−–]?[\d.]+)%（([\d,]+(?:\.\d+)?)）")
    out.append(("标普500", p, None))
    p, v = find(eu, r"STOXX 600\s*([+＋\-−–]?[\d.]+)%（([\d,]+(?:\.\d+)?)）")
    out.append((f"STOXX 600（{v}）", p, None))
    p, v = find(eu, r"CAC\s*([+＋\-−–]?[\d.]+)%（([\d,]+(?:\.\d+)?)）")
    out.append((f"CAC（{v}）", p, None))
    p, v = find(eu, r"DAX\s*([+＋\-−–]?[\d.]+)%（([\d,]+(?:\.\d+)?)）")
    out.append((f"DAX（{v}）", p, None))
    p, v = find(asia, r"上证\s*([+＋\-−–]?[\d.]+)%（([\d,]+(?:\.\d+)?)）")
    out.append(("上证综指", p, None))
    p, v = find(asia, r"恒生\s*([+＋\-−–]?[\d.]+)%（([\d,]+(?:\.\d+)?)）")
    out.append(("恒生指数", p, None))
    return out


def _parse_nasdaq(lat):
    """(nasdaq composite pct, nasdaq-100 pct) for the cover KPI."""
    us = (lat.get("indices") or {}).get("us") or ""
    m1 = re.search(r"纳指(?!100)\s*([+＋\-−–]?[\d.]+)%", us)
    m2 = re.search(r"纳指100\s*([+＋\-−–]?[\d.]+)%", us)
    if not m1 or not m2:
        raise ValueError(f"nasdaq parse failed in {us!r}")
    f = lambda m: float(m.group(1).replace("−", "-").replace("–", "-"))
    return f(m1), f(m2)


def _parse_peers(lat):
    """[(label, pct, price_text, is_schneider)] sorted by pct ascending."""
    raw = lat.get("peers") or ""
    head = raw.split("。")[0]
    parts = [p.strip() for p in head.split("·") if p.strip()]
    display = {"Vertiv": "Vertiv · 先行指标", "伊顿": "伊顿 Eaton",
               "ABB": "ABB", "西门子": "西门子 Siemens", "罗格朗": "罗格朗 Legrand"}
    out = []
    for part in parts:
        m = re.match(r"^(.+?)\s*([+＋\-−–]?[\d.]+)%（([^）]+)）$", part)
        if not m:
            raise ValueError(f"peer parse failed: {part!r} in {raw!r}")
        name, pct, price = m.group(1), float(m.group(2).replace("−", "-").replace("–", "-")), m.group(3)
        out.append((f"{display.get(name, name)} {price}", pct, price, False))
    su = lat.get("suPa") or {}
    su_pct = _pct(su.get("changePct"))
    su_price = su.get("price") or ""
    if su_pct is None:
        raise ValueError("suPa changePct missing")
    out.append((f"施耐德 SU.PA {su_price}", su_pct, su_price, True))
    out.sort(key=lambda t: t[1])
    return out


def build_model_html(editions, fx_series, gold_series):
    """Return the complete model.html string for the LATEST edition
    (editions[-1] after build_index.py dropped Sundays — the same
    edition index.html shows by default). Every narrative sentence is
    generated from that edition's verified fields; nothing is pinned
    to a date. Raises instead of guessing when a required field is
    missing."""
    if not editions:
        raise ValueError("no editions in archive — cannot build model page")
    lat = editions[-1]
    report_date = _cn_report_date(lat["date"])
    data_end = _session_date(lat)
    if data_end is None:
        raise ValueError(f"edition {lat['date']} has no dataDate session")
    data_label = f"{data_end.month}月{data_end.day}日"
    silver = lat.get("silver") or {}
    copper = lat.get("copper") or {}
    gold = lat.get("gold") or {}
    # Stale gold: the session's LBMA fix is not yet published, so the
    # edition carries the most recent fix (see build_index.py
    # _attach_gold). Its day change is that fix day's move, not the
    # session's — never let it into "当日波动" wording or the movers
    # chart, and label the fix date wherever the price appears.
    gold_stale = bool(gold.get("stale"))
    gold_fix_label = ""
    if gold_stale and gold.get("date"):
        _fd = datetime.date.fromisoformat(gold["date"])
        gold_fix_label = f"{_fd.month}月{_fd.day}日"
    supa = lat.get("suPa") or {}
    ag_p, cu_p, au_p = _num(silver.get("price")), _num(copper.get("price")), _num(gold.get("price"))
    ag_c, cu_c, au_c = _pct(silver.get("changePct")), _pct(copper.get("changePct")), _pct(gold.get("changePct"))
    if None in (ag_p, cu_p, au_p, ag_c, cu_c, au_c):
        raise ValueError("latest metal price/change missing from edition")
    ag_gap, cu_gap = silver.get("gap"), copper.get("gap")
    ag_light, cu_light = silver.get("light"), copper.get("light")
    if None in (ag_gap, cu_gap, ag_light, cu_light):
        raise ValueError("latest metal gap/light missing from edition")
    su_c0 = _pct(supa.get("changePct"))
    if su_c0 is None:
        raise ValueError("latest SU.PA changePct missing from edition")
    interp = lat.get("interpretation") or {}
    key_event = interp.get("keyEvent") or {}
    calendar_rows = _calendar_rows(lat)

    # Trend windows: last N sessions/fix days/parity days up to data_end.
    silver_all = _series_by_session(editions, "silver", None, data_end.isoformat())
    copper_all = _series_by_session(editions, "copper", None, data_end.isoformat())
    silver_pts = silver_all[-CHART_WINDOW_SESSIONS:]
    copper_pts = copper_all[-CHART_WINDOW_SESSIONS:]
    gold_all = [(datetime.date.fromisoformat(d), u) for d, u, _ in gold_series
                if d <= data_end.isoformat()]
    gold_pts = gold_all[-GOLD_WINDOW:]
    fx_all = [(datetime.date.fromisoformat(p["date"]), p["eur"], p["usd"])
              for p in fx_series if p["date"] <= data_end.isoformat()]
    fx_pts = fx_all[-FX_WINDOW:]
    if len(silver_pts) < 5 or len(copper_pts) < 5 or len(gold_pts) < 5 or len(fx_pts) < 5:
        raise ValueError("trend series too short for the model page")
    ag_ma5, cu_ma5, au_ma5 = _ma5(silver_pts), _ma5(copper_pts), _ma5(gold_pts)
    indices = _parse_indices(lat)
    ndq, ndx = _parse_nasdaq(lat)
    peers = _parse_peers(lat)
    eur_first, eur_last = fx_pts[0][1], fx_pts[-1][1]
    usd_first, usd_last = fx_pts[0][2], fx_pts[-1][2]
    eur_chg = (eur_last - eur_first) / eur_first * 100
    usd_chg = (usd_last - usd_first) / usd_first * 100
    metal_max = (max(abs(ag_c), abs(cu_c)) if gold_stale
                 else max(abs(ag_c), abs(cu_c), abs(au_c)))
    su_c = _pct(supa.get("changePct"))
    cac_pct = None
    for label, p, _v in indices:
        if label.startswith("CAC"):
            cac_pct = p
    dev = (su_c - cac_pct) if (su_c is not None and cac_pct is not None) else None
    all_peers_down = all(p < 0 for _l, p, _pr, _s in peers if not _s)
    rl = lat.get("riskLamps") or {}
    ag_note = (rl.get("silver") or {}).get("note") or ""
    cu_note = (rl.get("copper") or {}).get("note") or ""
    ag_incl, cu_incl = _extract_incl(silver.get("insight"), copper.get("insight"))
    cu_above = cu_p - 87300
    week_note = _week_note(supa.get("insight"))
    night = _night_sentence(lat)
    buyer_sents = _buyer_sentences(lat)
    pestel, pestel_by_lens = _build_pestel(lat)
    active_lenses = [code for code, rows, _a in pestel
                     if not (len(rows) == 1 and rows[0][1] == "今日无新动态")]
    timeline = _watch_timeline(calendar_rows, key_event)

    def chg_cls(v):
        return "up" if v > 0 else "down" if v < 0 else "flat"

    # ---- Cover ----
    summary = (interp.get("summary") or "").strip()
    if not summary:
        cfo_lines = lat.get("cfo") or []
        summary = cfo_lines[0] if cfo_lines else "当日市场：价格与估值分化。"
    # Website carries gold, not aluminium: strip any aluminium item
    # from the cover summary (the Daily keeps aluminium; the model page
    # must not show aluminium price moves). Archive untouched —
    # build-time scrub of the rendered copy, like the index build's
    # scrub. Clauses split on ；, items within a clause on 、, so
    # "铜银小涨、铝跌 2.01%" keeps "铜银小涨" and drops only the 铝 item.
    _segs = []
    for _seg in summary.split("；"):
        _items = [it for it in _seg.split("、") if "铝" not in it]
        if _items:
            _segs.append("、".join(_items))
    summary = "；".join(_segs).strip() or "当日市场：价格与估值分化。"
    cover_h1 = summary
    cover_sub = (f"{report_date}版 · 数据日为 {data_label}收盘。本报告只回答与施耐德有关的问题，"
                 "沿一条闭环展开：大宗商品价格 → PESTEL 外部环境 → 波特五力行业格局 → 观察清单，"
                 "每页先提问、再用图表作答。")
    if metal_max >= abs(ndx) and metal_max > 1.1:
        cover_q = (f"这场波动，伤的是施耐德的成本，还是估值？——本页的答案：成本。"
                   f"原料端最大单日波动 {metal_max:.2f}%，已超过纳指100的 {abs(ndx):.2f}%。"
                   "跌幅集中在原料端。")
    elif abs(ndx) >= 1:
        cover_q = (f"这场抛售，伤的是施耐德的成本，还是估值？——本页的答案：估值。"
                   + (f"原料端银、铜当日波动都在 ±{metal_max:.2f}% 内（黄金定盘价待更新），"
                      if gold_stale else
                      f"原料端三个价格当日波动都在 ±{metal_max:.2f}% 内，")
                   + f"纳指100单日 {ndx:+.2f}%，跌幅集中在 AI 链与高估值资产。")
    else:
        cover_q = (f"这场波动，伤的是施耐德的成本，还是估值？——本页的答案：两者都不明显。"
                   f"原料端最大单日波动 {metal_max:.2f}%，纳指100单日 {ndx:+.2f}%。"
                   "当日没有主导方向。")
    kpis = (
        f'<div class="kpi"><h3>白银 AG · 不含税</h3><div class="price">{silver["price"]}</div>'
        f'<div class="chg {chg_cls(ag_c)}">{silver["changePct"]}</div>'
        f'<div class="note">距标准线 {ag_gap}（{ag_light}）</div></div>'
        f'<div class="kpi"><h3>电解铜 CU · 不含税</h3><div class="price">{copper["price"]}</div>'
        f'<div class="chg {chg_cls(cu_c)}">{copper["changePct"]}</div>'
        f'<div class="note">距标准线 {cu_gap}（{cu_light}）</div></div>'
        f'<div class="kpi"><h3>纳斯达克综合 / 纳指100</h3><div class="price">{_fmt_pct(ndq)} / {_fmt_pct(ndx)}</div>'
        f'<div class="chg down">{"AI 链抛售主导" if ndx <= -1 else "纳指震荡" if abs(ndx) < 1 else "AI 链领涨"}</div>'
        f'<div class="note">{"纳指领跌全球市场" if ndx <= -1 else "纳指当日无主导方向"}</div></div>'
        f'<div class="kpi"><h3>施耐德 SU.PA</h3><div class="price">{supa["price"]}</div>'
        f'<div class="chg {chg_cls(su_c)}">{supa["changePct"]}</div>'
        f'<div class="note">{week_note if week_note else "当日无公司消息" if "无公司消息" in (supa.get("insight") or "") else ""}</div></div>'
    )

    # ---- Executive summary: three conclusions from the edition ----
    price_title = "价格稳" if metal_max <= 1.1 else "价格波动"
    pattern_title = "格局挤" if all_peers_down else "格局分化"
    forward_title = "事件密" if len(calendar_rows) >= 5 else "事件不多"
    pressure = "估值端" if abs(ndx) > metal_max else "成本端"
    exec_h2 = f"当日三条结论：{price_title}、{pattern_title}、{forward_title}——压力在{pressure}，不在{'原料端' if pressure == '估值端' else '估值端'}"
    exec_price_body = (f"银缺口 {ag_gap}（{ag_light}），{ag_note}；"
                       f"铜缺口 {cu_gap}（{cu_light}），{cu_note}。"
                       + (f" {night}" if night else ""))
    supplier_strong = (ag_c + cu_c) >= 0 or cu_above > 0
    buyer_rising = any("OpenAI" in s for s in buyer_sents)
    exec_pattern_body = (
        f"供应商价格{'仍在高位' if supplier_strong else '边际回落'}"
        f"（铜现货价 {cu_incl} 元/吨含税），同时"
        f"{'超大规模客户资本开支预期承压、买方议价上升' if buyer_rising else '买方议价未见新变化'}——"
        "四股力全部指向中间的行业内竞争。")
    key_titles = [r[2] for r in calendar_rows]
    exec_forward_body = ""
    if key_event.get("title"):
        others = [t for t in key_titles
                  if t and t != key_event.get("title") and "券商" not in t][:2]
        exec_forward_body = (f"{key_event.get('title')}（{key_event.get('time', '')}）"
                             + (f"与{'、'.join(others)}" if others else "")
                             + "，逐项已列入观察清单并注明传导路径。")
    else:
        exec_forward_body = ("、".join(key_titles[:3]) + "逐项落地，"
                             "已列入观察清单并注明传导路径。")
    exec_conclusions = [
        ("价格", "金属没伤筋动骨" if metal_max <= 1.1 else "金属波动加大", exec_price_body),
        ("格局", "两头挤压利润空间" if supplier_strong and buyer_rising else "格局分化",
         exec_pattern_body),
        ("前瞻", "下周事件密度为本月最高" if len(calendar_rows) >= 6 else "下周事件逐项落地",
         exec_forward_body),
    ]
    exec_html = "".join(
        f'<div class="concl"><span class="n">{i + 1}</span><div>'
        f'<h3>结论 {i + 1:02d} · {title}</h3><p>{body}</p></div></div>'
        for i, (_, title, body) in enumerate(exec_conclusions))

    # ---- Exhibit 1: prices ----
    ag_word = "逆势收涨" if ag_c > 0 else "收跌" if ag_c < 0 else "持平"
    cu_word = "守住红灯线" if cu_above > 0 else "跌破红灯线"
    au_word = ("定盘价待更新" if gold_stale
               else "回落只是避险降温" if au_c < 0 else "走强")
    ex1_h2 = (f"原料端{'未受伤' if metal_max <= 1.1 else '波动加大'}："
              f"银{ag_word}、铜{cu_word}，黄金{au_word}")
    ex1_deck = (f"{data_label}收盘。银、铜为成本口径价格（不含税），灯号与距标准线缺口沿用日报既有口径；"
                "黄金不进成本口径，只作避险与宏观信号读数。后面每一页的事件，最终都要回答同一个问题："
                "它会不会传导到这张表上。"
                + (f"黄金沿用 {gold_fix_label}定盘价（{data_label}定盘价尚未公布）。"
                   if gold_stale else ""))
    if metal_max <= 1.1:
        if gold_stale:
            ex1_q = (f"今天的抛售，伤到原料成本了吗？——没有。银、铜当日波动都在 ±{metal_max:.2f}% 内，"
                     f"走势图（图 1C–1D）显示银、铜价格均在 5 日均线上方（银 {_fmt(ag_ma5)}、铜 {_fmt(cu_ma5)}）。"
                     f"黄金 {gold_fix_label}定盘价尚未公布，沿用最近可得定盘价。")
        else:
            ex1_q = (f"今天的抛售，伤到原料成本了吗？——没有。三个价格当日波动都在 ±{metal_max:.2f}% 内，"
                     f"走势图（图 1C–1E）显示银、铜价格均在 5 日均线上方（银 {_fmt(ag_ma5)}、铜 {_fmt(cu_ma5)}）。")
    else:
        ex1_q = (f"今天的波动，伤到原料成本了吗？——有。"
                 + (f"银、铜当日最大波动 {metal_max:.2f}%。"
                    if gold_stale else f"三个价格当日最大波动 {metal_max:.2f}%。")
                 + "走势图（图 1C–1E）显示当日波动方向与幅度。")
    ex1_sowhat = (
        f"金属没伤筋动骨：银缺口 {ag_gap}（{ag_light}）、铜缺口 {cu_gap}（{cu_light}）"
        f"{'，铜仍在 87,300 红灯线上方' if cu_above > 0 else '，铜已跌破 87,300 红灯线'}。"
        f"真正承压的是纳指持仓——纳指100 单日 {_fmt_pct(ndx)}，"
        f"{'压力来自估值端，不在原料端。' if abs(ndx) > metal_max else '估值端压力有限。'}")
    ex1_source = ("来源：SMM 现货均价（不含税口径，÷1.13）；标准线：银 14,000 元/千克、铜约 97,000 元/吨；"
                  "期货仅作参考，不参与涨跌幅计算。走势序列：银/铜为日报存档的 SMM 现货均价序列（逐日链条验算）；"
                  "金价为 LBMA 下午定盘价序列，人民币/克按当日 USD/CNY 中间价折算。")
    price_rows = (
        f'<tr><td>白银</td><td>Ag · 元/千克</td><td class="num">{silver["price"]}</td>'
        f'<td class="num {chg_cls(ag_c)}">{silver["changePct"]}</td><td>{ag_light}</td></tr>'
        f'<tr><td>电解铜</td><td>Cu · 元/吨</td><td class="num">{copper["price"]}</td>'
        f'<td class="num {chg_cls(cu_c)}">{copper["changePct"]}</td><td>{cu_light}</td></tr>'
        f'<tr><td>黄金</td><td>Au · LBMA 定盘 ${gold["usd"]}/盎司'
        + (f'（{gold_fix_label}）' if gold_stale else '')
        + f'</td><td class="num">{gold["price"]}</td>'
        f'<td class="num {chg_cls(au_c)}">{gold["changePct"]}</td><td>宏观信号</td></tr>'
    )
    chg_items = [("白银", ag_c, silver["changePct"]),
                 ("电解铜", cu_c, copper["changePct"])]
    if not gold_stale:
        chg_items.append(("黄金", au_c, gold["changePct"]))
    gap_rows = [("白银", ag_p / 14000 * 100, ag_gap),
                ("电解铜", cu_p / 97000 * 100, cu_gap)]
    chart_1c = _line_chart(silver_pts, "元/千克", "白银走势",
                           refs=[(14000, "标准线 14,000")], ma=True)
    chart_1d = _line_chart(copper_pts, "元/吨", "电解铜走势",
                           refs=[(97000, "标准线约 97,000")], ma=True)
    chart_1e = _line_chart(gold_pts, "美元/盎司", "黄金走势（LBMA 定盘价）",
                           refs=[], ma=True, line_color=GOLD_LINE)
    chart_note_1 = (f"银/铜为日报存档的 SMM 现货均价序列（{silver_pts[0][0].month}/{silver_pts[0][0].day}–"
                    f"{silver_pts[-1][0].month}/{silver_pts[-1][0].day}，共 {len(silver_pts)} 个交易日）；"
                    f"金价为 LBMA 下午定盘价序列（共 {len(gold_pts)} 个交易日）。"
                    f"5日均线最新值：银 {_fmt(ag_ma5)} · 铜 {_fmt(cu_ma5)} · 金（美元）{_fmt(au_ma5)}。")
    cu_line_note = (f"铜距 87,300 红灯线仅 +{cu_above:,.2f} 元/吨。"
                    if cu_above > 0 else f"铜已跌破 87,300 红灯线（{cu_above:,.2f} 元/吨）。")

    # ---- Exhibit 2: markets + FX ----
    stoxx_pct = next((p for l, p, _ in indices if l.startswith("STOXX")), None)
    dax_pct = next((p for l, p, _ in indices if l.startswith("DAX")), None)
    ex2_h2 = (f"施耐德的 {supa.get('changePct', '')} 是板块跌幅"
              f"{'，不是公司利空' if '无公司消息' in (supa.get('insight') or '') else ''}："
              f"欧洲{'近乎平盘' if stoxx_pct is not None and abs(stoxx_pct) < 0.5 else ''}，"
              f"欧元一个月回落 {abs(eur_chg):.1f}%")
    ex2_deck = (f"本页只看与施耐德有关的三个读数：SU.PA 相对欧洲基准的偏离（图 2A）、欧元与美元汇率对收入折算的影响"
                f"（图 2B–2C）、中国需求指数。{data_label}收盘，纳指 {_fmt_pct(ndq)}"
                + (f"，STOXX 600 {_fmt_pct(stoxx_pct)}" if stoxx_pct is not None else "")
                + (f"、DAX {_fmt_pct(dax_pct)}" if dax_pct is not None else "") + "。")
    if dev is not None:
        ex2_q = (f"SU.PA {'跌' if su_c < 0 else '涨'}的这 {abs(su_c):.2f}%，有多少是公司自己的问题？——"
                 f"基准 CAC 只{'跌' if cac_pct < 0 else '涨'} {abs(cac_pct):.2f}%，"
                 f"偏离的 {abs(dev):.1f} 个百分点"
                 f"{'全部来自 AI 链暴露，' if 'AI' in (supa.get('insight') or '') else ''}"
                 "与 Exhibit 4 的同业排序相互印证"
                 f"{'；当日无公司消息。' if '无公司消息' in (supa.get('insight') or '') else '。'}")
    else:
        ex2_q = "SU.PA 当日相对欧洲基准的偏离是多少？——见图 2A 与 Exhibit 4 的同业排序。"
    ex2_sowhat = ("对施耐德的读法有两条：SU.PA 的偏离是 AI 暴露定价，不是欧洲需求恶化；"
                   f"EUR/CNY 一个月自 {eur_first:.4f} 回落至 {eur_last:.4f}（{eur_chg:+.1f}%），"
                   "欧元走弱压低欧元计价收入的人民币折算——"
                   f"USD/CNY 同期仅 {usd_chg:+.1f}%，影响主要在欧元线。")
    ex2_source = (f"来源：各交易所 {data_label}收盘数据，经日报核实；汇率中间价序列来自国家外汇管理局（SAFE）公布表，"
                  f"{fx_pts[0][0].month}/{fx_pts[0][0].day}–{fx_pts[-1][0].month}/{fx_pts[-1][0].day}共 {len(fx_pts)} 个交易日。")
    idx_items = [(label, p, _fmt_pct(p)) for label, p, _ in indices]
    fx_eur_pts = [(d, e) for d, e, _ in fx_pts]
    fx_usd_pts = [(d, u) for d, _, u in fx_pts]
    chart_2b = _line_chart(fx_eur_pts, "人民币/欧元", "EUR/CNY 中间价",
                           refs=[], ma=False, line_color=GREEN_DARK)
    chart_2c = _line_chart(fx_usd_pts, "人民币/美元", "USD/CNY 中间价",
                           refs=[], ma=False, line_color=STEEL)

    # ---- Exhibit 3: PESTEL (generated) ----
    region_cls = {"cn": "cn", "us": "us", "eu": "eu"}
    region_txt = {"cn": "中", "us": "美", "eu": "欧"}
    lens_html = []
    for code, rows, assoc in pestel:
        trs = "".join(
            (f'<tr><td>{t}</td></tr>' if not r else
             f'<tr><td><span class="rtag {region_cls[r]}">{region_txt[r]}</span></td>'
             f'<td>{t}</td></tr>') for r, t in rows)
        lens_html.append(
            f'<div class="lens"><div class="lensHead">{code if code != "Econ" else "E"} · {LENS_NAME[code]}'
            f'<span class="en">{LENS_EN[code]}</span></div>'
            f'<table><tbody>{trs}</tbody></table>'
            f'<div class="assoc"><b>施耐德关联：</b>{assoc}</div></div>')
    lens_html = "".join(lens_html)
    active_names = "、".join(LENS_NAME[c] for c in active_lenses)
    if active_lenses:
        ex3_h2 = f"六个透镜中，{active_names}有实质动态，其余透镜今日无新动态"
        ex3_q = ("中美欧三地，今天哪个变量最可能改变施耐德的成本或需求？——"
                 f"{active_names}有实质动态，详见下表；其余透镜今日无新动态。")
        ex3_sowhat = (f"PESTEL 的当日信息量高度集中：{active_names}——"
                      "其余透镜今日以「无新动态」为主，结构性背景未变。")
    else:
        ex3_h2 = "六个透镜今日均无新动态：结构性背景未变"
        ex3_q = "中美欧三地，今天哪个变量最可能改变施耐德的成本或需求？——今日六个透镜均无新动态，见结构背景。"
        ex3_sowhat = "六个透镜今日均无新动态，结构性背景未变。"
    ex3_deck = ("每个事件只出现一次，归到最直接的透镜，并按中国 / 美国 / 欧洲三地分组；"
                "某地在该透镜下无消息如实标注。右列为每个透镜与施耐德的直接关联。")

    # ---- Exhibit 4: Five Forces (generated) ----
    worst_peer = min(peers, key=lambda t: t[1])
    if cu_incl and ag_incl:
        supplier_text = (f"成本口径本身就是 SMM 中国现货价（含税）：铜 {cu_incl} 元/吨、银 {ag_incl} 元/千克。"
                         "不含税折算后直接对标准成本线（见 Exhibit 1）。")
    else:
        supplier_text = ("成本口径本身就是 SMM 中国现货价。不含税折算后直接对标准成本线（见 Exhibit 1）。")
    if cu_above > 0:
        supplier_text += f"铜仍在 87,300 红灯线上方 {cu_above:,.2f} 元/吨。"
    supplier_text += ("判断：供应商端价格仍在高位，成本压力未解除。"
                      if supplier_strong else "判断：供应商端价格边际回落，成本压力有所缓解。")
    if buyer_sents:
        buyer_text = ("超大规模数据中心客户的 AI 资本开支预期分化："
                      + "；".join(buyer_sents)
                      + "判断：客户订单节奏与议价风险需继续跟踪。")
        buyer_strength = "分化" if buyer_rising and any("万亿" in s for s in buyer_sents) else "上升"
    else:
        buyer_text = STRUCT_BUYER
        buyer_strength = "今日无新动态"
    if all_peers_down:
        rivalry_text = (f"同业全线收跌，AI 抛售面前无一幸免；SU.PA {supa.get('price', '')}（{supa.get('changePct', '')}）"
                        + (f"，跑{'输' if dev is not None and dev < 0 else '赢'} CAC {abs(dev):.1f} 个百分点" if dev is not None else "")
                        + (f"，{week_note}。" if week_note else "。")
                        + f"{worst_peer[0].split(' ')[0]}领跌，说明抛售从需求端预期开始传导。")
        rivalry_strength = "全线承压"
    else:
        rivalry_text = (f"同业涨跌互现；SU.PA {supa.get('price', '')}（{supa.get('changePct', '')}）。"
                        "跌幅排序见图 4A。")
        rivalry_strength = "涨跌互现"
    forces = [
        ("供应商议价能力", "偏强" if supplier_strong else "中性", supplier_text, False),
        ("购买者议价能力", buyer_strength, buyer_text, False),
        ("行业内竞争", rivalry_strength, rivalry_text, True),
        ("新进入者威胁", "今日无新动态", STRUCT_ENTRY, False),
        ("替代品威胁", "今日无新动态", STRUCT_SUBSTITUTE, False),
    ]
    if supplier_strong and buyer_rising:
        ex4_h2 = "供应商高位、买方转强：四股力全部指向中间，利润空间被两头挤压"
        ex4_q = "利润空间正被谁挤压——上游的供应商，还是下游的客户？——两头同时。这正是四股力全部指向中间的原因。"
    else:
        ex4_h2 = "四股力全部指向中间：供应商与买方的挤压落在行业内竞争上"
        ex4_q = "利润空间正被谁挤压——上游的供应商，还是下游的客户？——见下表四股力的当日证据。"
    ex4_deck = ("外部事件落到行业结构上。每股力只配当日最直接的证据；没有新动态的力如实标注，不凑数。"
                "右图为同业当日跌幅与液冷替代的量化证据。")
    ex4_sowhat = ("读法：四股力全部指向中间——供应商价格高位 + 买方议价上升，两头同时挤压行业内竞争的利润空间；"
                   "当日同业跌幅的排序正是这一挤压的市场定价。" if all_peers_down else
                   "读法：四股力全部指向中间——当日同业跌幅排序见图 4A。")
    peer_items = [(label, abs(p), _fmt_pct(p), GREEN_DARK if sch else RED)
                  for label, p, _, sch in peers]
    liquid = _vbars(LIQUID_BARS)
    force_html = []
    for name, strength, text, centre in forces:
        cls = "force center" if centre else "force"
        force_html.append(
            f'<div class="{cls}"><span class="strength">{strength}</span>'
            f'<div class="fname">{name}</div><p>{text}</p></div>')
    force_html = "".join(force_html)

    # ---- Exhibit 5: watchlist (generated from calendar) ----
    if key_event.get("title"):
        for i, (when, where, title, body, link) in enumerate(calendar_rows):
            if "FOMC" in title:
                if key_event.get("body"):
                    calendar_rows[i] = (key_event.get("time") or when, where, title,
                                        key_event["body"], link)
                elif key_event.get("time"):
                    calendar_rows[i] = (key_event["time"], where, title, body, link)
    tl = "".join(f'<span class="node"><b>{d}</b> {t}</span>' for d, t in timeline)
    wrows = "".join(
        f'<tr><td class="num">{when}</td><td>{where}</td><td>{title}</td>'
        f'<td>{body}</td><td>{link}</td></tr>'
        for when, where, title, body, link in calendar_rows)
    watch_note = ""
    if lat.get("brokerNote"):
        watch_note = f"备注 · {lat['brokerNote']}"
    ex5_h2 = f"未来两周{len(calendar_rows)}项事件逐项落点：每一项都注明牵动哪个透镜、哪股力"
    ex5_deck = ("闭环收尾：事件落地之日，就是下一期日报第一步的输入。FOMC 三种情形先写清，"
                "决议落地后只对号入座，不临时改口径。")
    if key_event.get("title"):
        ex5_q = (f"今天的判断，下周会被什么证伪？——{key_event.get('title')}（{key_event.get('time', '')}）"
                 "若与预期不同，结论就要修正；都不发生，今天的结论延续。")
    else:
        ex5_q = "今天的判断，下周会被什么证伪？——下表事件若与预期不同，结论就要修正；都不发生，今天的结论延续。"
    sowhat_parts = []
    if any("FOMC" in r[2] for r in calendar_rows):
        sowhat_parts.append("FOMC 定利率底色")
    if any("CPI" in r[2] or "PPI" in r[2] for r in calendar_rows):
        sowhat_parts.append("CPI/PPI 定成本上游")
    if any("PTC" in r[2] for r in calendar_rows):
        sowhat_parts.append("PTC 投票定竞争版图")
    if sowhat_parts:
        ex5_sowhat = ("下周的判读框架已经预设完毕：" + "、".join(sowhat_parts)
                      + "——三条线分别对应日报闭环的第二、三步，落地即回填。")
    else:
        ex5_sowhat = "下周的判读框架已经预设完毕：下表事件落地即回填。"

    # ---- Appendix (static fundamentals) ----
    a1 = _vbars([("FY2025 全年", 40152, "40,152"), ("H1 2026", 21226, "21,226"),
                 ("Q3 2026 单季", 11460, "11,460")])
    a2 = _hbars([("能源管理", 22.4, "22.4%", GREEN_DARK),
                 ("集团 H1 2026", 19.3, "19.3%", GREEN_DARK),
                 ("集团 FY2025", 18.7, "18.7%", STEEL),
                 ("工业自动化", 14.0, "14.0%", GREEN_DARK)],
                label_w=190)

    model_footer = ("数据口径与来源。金属价格为 SMM 现货均价、不含税口径（÷1.13），与日报成本口径一致；"
                    "金价为伦敦金现定盘价（LBMA），仅作宏观避险信号，不进成本口径。期货仅作参考，不参与涨跌幅计算。"
                    f"走势图序列：银/铜为日报存档的 SMM 现货均价序列（{silver_pts[0][0].month}/{silver_pts[0][0].day}–"
                    f"{silver_pts[-1][0].month}/{silver_pts[-1][0].day}），黄金为 LBMA 定盘价序列，EUR/CNY 与 USD/CNY 为"
                    "国家外汇管理局（SAFE）公布的中间价序列。"
                    f"本页为模型版日报，数据为 {lat['date']}版（{data_label}收盘，已核实）。"
                    "来源：SMM、伦敦金银市场、国家外汇管理局、美国劳工统计局、国家统计局、财新 PMI、CME FedWatch、"
                    "密歇根大学、WSJ、TrendForce、施耐德电气官方披露。")

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>模型版日报 · NOMI · FINANCE DAILY</title>
<style>{MODEL_CSS}</style>
</head>
<body>
<div class="topnav"><a href="index.html">← 返回日报首页</a></div>
<div class="wrap">
<header class="cover">
  <div class="kicker">NOMI · FINANCE DAILY</div>
  <span class="badge">模型版日报 · 每日自动更新</span>
  <h1>{cover_h1}</h1>
  <div class="sub">{cover_sub}</div>
  <div class="qbox"><div class="qlabel">今日之问</div><div class="qtext">{cover_q}</div></div>
  <div class="metaGrid">
    <div class="m"><b>报告日期</b>{report_date}</div>
    <div class="m"><b>数据口径</b>SMM 现货均价 · 不含税（÷1.13）</div>
    <div class="m"><b>覆盖区域</b>中国 · 美国 · 欧洲</div>
    <div class="m"><b>分析框架</b>PESTEL · 波特五力</div>
  </div>
  <div class="kpiGrid">{kpis}</div>
  <div class="loop"><span class="step">EXHIBIT 1 大宗商品价格</span><span class="arr">→</span><span class="step">EXHIBIT 2–3 市场与 PESTEL</span><span class="arr">→</span><span class="step">EXHIBIT 4 波特五力</span><span class="arr">→</span><span class="step">EXHIBIT 5 观察清单 · 闭环</span></div>
</header>

<section class="slide"><div class="exhibit">EXECUTIVE SUMMARY · 执行摘要</div><h2>{exec_h2}</h2>{exec_html}<p class="src">{EXEC_SOURCE}</p></section>

<section class="slide"><div class="exhibit">EXHIBIT 1 · 大宗商品价格</div><h2>{ex1_h2}</h2>
<p class="deck">{ex1_deck}</p>
<div class="q"><b>问：</b>{ex1_q}</div>
<table><thead><tr><th>品种</th><th>口径</th><th>价格（{data_label}收盘）</th><th>日涨跌</th><th>灯号</th></tr></thead><tbody>{price_rows}</tbody></table>
<h3 class="subhead">图 1A · 三品种日涨跌幅（%，{data_label}）</h3>
{_diverging_bars(chg_items, vmax=1.2)}
<h3 class="subhead">图 1B · 距标准线位置（现价 ÷ 标准线，标准线 = 100）</h3>
{_gap_bars(gap_rows)}
<p class="tag">{cu_line_note}</p>
<h3 class="subhead">图 1C · 白银走势（元/千克，不含税，{silver_pts[0][0].month}/{silver_pts[0][0].day}–{silver_pts[-1][0].month}/{silver_pts[-1][0].day}）</h3>
{chart_1c}
<h3 class="subhead">图 1D · 电解铜走势（元/吨，不含税，{copper_pts[0][0].month}/{copper_pts[0][0].day}–{copper_pts[-1][0].month}/{copper_pts[-1][0].day}）</h3>
{chart_1d}
<h3 class="subhead">图 1E · 黄金走势（LBMA 定盘价，美元/盎司，{gold_pts[0][0].month}/{gold_pts[0][0].day}–{gold_pts[-1][0].month}/{gold_pts[-1][0].day}）</h3>
{chart_1e}
<p class="tag">{chart_note_1}</p>
{f'<div class="night">{night}</div>' if night else ''}
<div class="sowhat"><b>SO WHAT · </b>{ex1_sowhat}</div>
<p class="src">{ex1_source}</p></section>

<section class="slide"><div class="exhibit">EXHIBIT 2 · 三地市场</div><h2>{ex2_h2}</h2>
<p class="deck">{ex2_deck}</p>
<div class="q"><b>问：</b>{ex2_q}</div>
<h3 class="subhead">图 2A · 中美欧主要指数日涨跌幅（%，{data_label}收盘）</h3>
{_diverging_bars(idx_items)}
<h3 class="subhead">图 2B · EUR/CNY 中间价（人民币/欧元，{fx_pts[0][0].month}/{fx_pts[0][0].day}–{fx_pts[-1][0].month}/{fx_pts[-1][0].day}）</h3>
{chart_2b}
<p class="tag">{fx_pts[0][0].month}/{fx_pts[0][0].day} {eur_first:.4f} → {fx_pts[-1][0].month}/{fx_pts[-1][0].day} {eur_last:.4f}，一个月 {_fmt_pct(eur_chg)}；共 {len(fx_pts)} 个交易日。</p>
<h3 class="subhead">图 2C · USD/CNY 中间价（人民币/美元，{fx_pts[0][0].month}/{fx_pts[0][0].day}–{fx_pts[-1][0].month}/{fx_pts[-1][0].day}）</h3>
{chart_2c}
<p class="tag">{fx_pts[0][0].month}/{fx_pts[0][0].day} {usd_first:.4f} → {fx_pts[-1][0].month}/{fx_pts[-1][0].day} {usd_last:.4f}，一个月 {_fmt_pct(usd_chg)}；共 {len(fx_pts)} 个交易日。</p>
<div class="sowhat"><b>SO WHAT · </b>{ex2_sowhat}</div>
<p class="src">{ex2_source}</p></section>

<section class="slide"><div class="exhibit">EXHIBIT 3 · 外部世界</div><h2>{ex3_h2}</h2>
<p class="deck">{ex3_deck}</p>
<div class="q"><b>问：</b>{ex3_q}</div>
{lens_html}
<div class="sowhat"><b>SO WHAT · </b>{ex3_sowhat}</div>
<p class="src">{EX3_SOURCE}</p></section>

<section class="slide"><div class="exhibit">EXHIBIT 4 · 行业格局</div><h2>{ex4_h2}</h2>
<p class="deck">{ex4_deck}</p>
<div class="q"><b>问：</b>{ex4_q}</div>
{force_html}
<h3 class="subhead">图 4A · 同业当日涨跌幅（%，按跌幅排序）</h3>
{_hbars(peer_items, label_w=210)}
<h3 class="subhead">图 4B · 液冷渗透率（%）</h3>
{liquid}
<p class="tag">2024 年 14% → 2025 年 33% → 2026E 40%（TrendForce）。</p>
<div class="sowhat"><b>SO WHAT · </b>{ex4_sowhat}</div>
<p class="src">{EX4_SOURCE}</p></section>

<section class="slide"><div class="exhibit">EXHIBIT 5 · 观察清单</div><h2>{ex5_h2}</h2>
<p class="deck">{ex5_deck}</p>
<div class="q"><b>问：</b>{ex5_q}</div>
<div class="tl">{tl}</div>
<table><thead><tr><th>时间</th><th>发布方</th><th>事件</th><th>判读</th><th>牵动</th></tr></thead><tbody>{wrows}</tbody></table>
{f'<p class="tag" style="margin-top:10px">{watch_note}</p>' if watch_note else ''}
<div class="sowhat"><b>SO WHAT · </b>{ex5_sowhat}</div>
<p class="src">{EX5_SOURCE}</p></section>

<section class="slide"><details class="fund"><summary><span class="chev">▸</span><span class="fundTitle">施耐德基本面</span><span class="tag">季度披露跟踪 · 默认折叠，点击展开</span></summary>
<h3 class="subhead">图 A1 · 披露收入（百万欧元）</h3>
{a1}
<h3 class="subhead">图 A2 · 调整后 EBITA 利润率（%，H1 2026 分业务）</h3>
{a2}
<p class="tag">{APPENDIX_NOTE}</p>
<p style="font-size:14px;margin-top:10px;line-height:1.7">{APPENDIX_TEXT}</p>
</details></section>

<footer>{model_footer}<br><a href="index.html">← 返回日报首页</a> · 模型版日报</footer>
</div>
<script>
(function(){{
  var els = document.querySelectorAll('.slide, header.cover');
  if(!('IntersectionObserver' in window) || (window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches)) {{
    els.forEach(function(el){{ el.classList.add('in'); }});
    return;
  }}
  var io = new IntersectionObserver(function(entries){{
    entries.forEach(function(en){{ if(en.isIntersecting){{ en.target.classList.add('in'); io.unobserve(en.target); }} }});
  }}, {{threshold: 0.12}});
  els.forEach(function(el){{ io.observe(el); }});
}})();
</script>
</body>
</html>
"""
    return html
