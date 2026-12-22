#!/usr/bin/env python3
"""Electronic-materials (电子料) view for the Finance Daily homepage.

Content is a faithful port of the approved Demo artifact
(dian-zi-liao-jia-ge-qu-shi-mian-ban-demo, data snapshot 2026-12-08),
for Schneider Wuxi Pro-face (普洛菲斯) HMI management. Every number
below is copied from that Demo's own data tables — nothing here is a
verified Daily price and nothing is mixed with the Daily's
silver/copper/gold series.

Honesty rules (do not weaken):
- The trend index, BOM weights and scenario rises are DEMO
  ASSUMPTIONS, labelled as such on the page, not internal purchase
  prices and not the real BOM.
- Public signals keep their source links.
- Two Demo wording fixes applied on port (see inspection
  eabc7f7a-5aa6-463d-be24-ce9cd24e3783):
  (a) the base-scenario sub-copy said "约六成" for panel+MCU+storage
      share of the base shock; recomputed it is 2.58 / 4.88 = 52.9%,
      so the port says "约五成";
  (b) KPI 4 sub-text uses the source version
      "DRAM、NAND、MLCC、PCB/CCL 需提前动作".
- No banned wording, no second person, no black anywhere in this
  module's HTML/JS; numbers are static text (no count-up).

Daily auto-update mechanism (Robert 2026-12-08: 电子料也要每日
自动更新). State lives in elec-state.json next to this file; the
checker is check_elec.py (run it before every build).
- Cadence honesty: NO category has a reliable DAILY public price.
  The daily build CHECKS every day, but a category only changes
  when a new verified signal lands: DRAM/NAND weekly (TrendForce
  contract/spot), MLCC / MCU / PCB-CCL / panel / power monthly,
  price letters event-driven, connectors monthly. A category with
  no new signal keeps its value and its as_of date — never
  extrapolated, never smoothed.
- What counts as a new signal: a dated, published item from the
  category's recorded source (TrendForce release/bulletin, vendor
  price letter, CCL/cloth price rise confirmed by press, panel
  price book/forecast, distributor Greensheet). Search-result
  snippets alone do not count until the underlying item is read.
- Trend index rule (write it in code, not just in prose): a new
  monthly index point is added ONLY from a published REALISED
  price change for that category. A forecast for a future quarter
  (e.g. DRAM 1Q27 +3~8%) is NEVER chained into the index. The
  Dec 2026 point is the Demo anchor, a demonstration assumption.
- KPI / risk / BOM follow the signals: a KPI value, lead time or
  shortage window changes only from a verified signal; the risk
  level is recomputed by rule (hi = confirmed price rise +
  lead >= 26 weeks + stated shortage; a distributor-only report
  cannot lift a category to hi on its own); BOM scenario totals
  are always weight x rise recomputed, and the base sub-copy band
  ("约五成"/"约六成") is recomputed from the same numbers —
  check_elec.py and audit_index.py both verify it.
- Manual-only fields (no public source can derive them):
  BOM weights, BOM scenario rise bands, and any part-number-level
  price. They stay labelled as demo assumptions until internal
  PO prices and the real BOM replace them.
- The page shows the check date and per-category as_of dates, so
  management can see at a glance what moved today and what did not.
"""
import json
import pathlib

_HERE = pathlib.Path(__file__).resolve().parent


def _load_elec_state():
    """elec-state.json, or a snapshot-shaped fallback if it is absent."""
    try:
        with open(_HERE / "elec-state.json", encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return {"checked_date": "2026-12-08", "categories": {}}


ELEC_STATE = _load_elec_state()
ELEC_CHECKED_DATE = ELEC_STATE.get("checked_date", "2026-12-08")
ELEC_CATEGORIES = ELEC_STATE.get("categories", {})


def elec_status_line():
    """One-line update status for the hero: what moved today."""
    updated, quiet = [], []
    for cid, name in (("dram", "DRAM"), ("nand", "NAND"),
                      ("mlcc", "MLCC"), ("pcb", "PCB/CCL"),
                      ("mcu", "MCU"), ("panel", "面板"),
                      ("power", "电源/模拟"), ("conn", "连接器")):
        (updated if (ELEC_CATEGORIES.get(cid) or {}).get("status")
         == "updated" else quiet).append(name)
    d = ELEC_CHECKED_DATE
    zh = f"{d[0:4]} 年 {int(d[5:7])} 月 {int(d[8:10])} 日"
    if updated:
        return (f"数据截至 {zh} · 今日检查：{len(updated)} 类有新信号"
                f"（{'、'.join(updated)}），{len(quiet)} 类无新信号"
                f"（{'、'.join(quiet)}）")
    return f"数据截至 {zh} · 今日检查：无新信号，沿用上期数据"

# 8 categories, 2026 Jan-Dec price-trend index (Jan = 100). Demo data.
ELEC_SERIES = [
    {"id": "dram", "name": "DRAM 存储", "color": "#b3402f",
     "data": [100, 140, 195, 260, 320, 351, 420, 460, 491, 520, 545, 560]},
    {"id": "nand", "name": "NAND / eMMC", "color": "#d96c00",
     "data": [100, 115, 155, 195, 240, 275, 310, 340, 365, 385, 395, 405]},
    {"id": "pcb", "name": "PCB / 覆铜板", "color": "#009530",
     "data": [100, 115, 140, 175, 195, 210, 225, 240, 255, 270, 282, 292]},
    {"id": "mlcc", "name": "MLCC 被动", "color": "#7b3fb3",
     "data": [100, 101, 103, 108, 112, 116, 122, 130, 134, 138, 143, 148]},
    {"id": "power", "name": "电源 / 模拟 IC", "color": "#0e8a7b",
     "data": [100, 101, 102, 105, 107, 108, 110, 112, 113, 115, 116, 118]},
    {"id": "mcu", "name": "MCU / 主控 SoC", "color": "#1b6ac9",
     "data": [100, 100, 102, 104, 105, 107, 108, 110, 111, 113, 114, 116]},
    {"id": "conn", "name": "连接器 / 线束", "color": "#8a6d00",
     "data": [100, 100, 101, 102, 103, 104, 105, 106, 107, 108, 109, 110]},
    {"id": "panel", "name": "TFT 面板 + 触控", "color": "#c2187a",
     "data": [100, 101, 100, 99, 99, 100, 100, 101, 101, 102, 104, 105]},
]

# (big value, label, small note) — Demo KPI cards, verbatim.
ELEC_KPIS = [
    ("+10~15%", "DRAM 合约价 · 2026 Q4 环比",
     "TrendForce 9/30 预测；Q1 已涨约 93~98%"),
    ("至 27H1", "高端 MLCC 短缺持续期",
     "最紧在 2027 Q1–Q2，Q1 谈价 11 月已启动"),
    ("30–55+ 周", "MCU 交期（行业区间）",
     "NXP、瑞萨 2027/1/1 起新一轮调价函已发"),
    ("4 / 8", "高压品类占比",
     "DRAM、NAND、MLCC、PCB/CCL 需提前动作"),
]

# Risk heat table, Demo order (by cost/delivery impact on HMI).
# risk: hi = 高压, mid = 关注, lo = 平稳.
# as_of: date of the latest VERIFIED signal for that category
# (elec-state.json is the authority; keep the two in sync).
# Signals below are the 2026-12-08 daily check results.
ELEC_RISKS = [
    {"cat": "DRAM 存储", "color": "#b3402f", "risk": "hi", "riskTxt": "高压",
     "sig": "现货周跌：DDR4 1Gx8 $40.80（12/8，−1.85% 周环比）；三星 4Q 合约价据报 +20% 环比，服务器 DRAM 合约价仍上行（TrendForce 12/9）",
     "lead": "26–52 周", "as_of": "2026-12-09",
     "mean": "HMI 内存配额被 HBM/服务器挤占，价格与供货双紧；现货与合约价背离扩大",
     "act": "锁框架价 + 配额，评估降规格方案"},
    {"cat": "NAND / eMMC", "color": "#d96c00", "risk": "hi", "riskTxt": "高压",
     "sig": "512Gb TLC 晶圆现货 −20.46% 至约 $10.07（12/7 周，TrendForce 12/9）；Q1 2027 合约价转 0~−5% 预测不变",
     "lead": "24–52 周", "as_of": "2026-12-09",
     "mean": "企业级 SSD 仍加速，工业级 eMMC 跟随合约价；现货与合约价背离，2027 年供需转向宽松",
     "act": "Q1 转势前不追高，谈判留降价条款"},
    {"cat": "MLCC 被动", "color": "#7b3fb3", "risk": "hi", "riskTxt": "高压",
     "sig": "1Q27 合约价继续上涨，AI 料短缺扩至 CPU 供电与通信级（TrendForce 11/30）；交期约 40 周",
     "lead": "12–45 周", "as_of": "2026-11-30",
     "mean": "高容值料最紧，消费级订单 Q4 环比 −20~25%，普通料现货价 10 月曾回落约 5%",
     "act": "高容值料提前下单，普通料竞价采购"},
    {"cat": "PCB / 覆铜板", "color": "#009530", "risk": "hi", "riskTxt": "高压",
     "sig": "玻纤布仍紧：薄布缺口 15~20%，紧至 2027 Q2 后（Ventec 11/13）；LME 铜 11 月 −15% 但板料报价未跟跌（MPBxChange 12/5）",
     "lead": "8–12 周+", "as_of": "2026-12-05",
     "mean": "铜、电子布、树脂三线齐涨，FR-4 价格翻倍级上行；LME 铜 11 月跌近 15%，但板料报价未跟跌",
     "act": "板材锁价周期拉长，拼板利用率优化"},
    {"cat": "MCU / 主控 SoC", "color": "#1b6ac9", "risk": "mid", "riskTxt": "关注",
     "sig": "NXP、瑞萨、ST 三家 2027/1/1 调价函已发（ST 为年内第四次）",
     "lead": "30–55+ 周", "as_of": "2026-11-12",
     "mean": "价格温和但交期最长，停产/EOL 风险并存",
     "act": "长单覆盖 + 生命周期预警清单"},
    {"cat": "TFT 面板 + 触控", "color": "#c2187a", "risk": "mid", "riskTxt": "关注",
     "sig": "55 英寸以上面板 12 月预计涨 $2~5（Runto 11 月预测）；三大面板厂 Q4 同步提价沟通，玻璃基板 +15%+",
     "lead": "8–16 周", "as_of": "2026-11-30",
     "mean": "公开报价暂稳，10 月价格持平，涨价意愿与落地之间仍有距离",
     "act": "主力尺寸双供，谈判锚定公开报价"},
    {"cat": "电源 / 模拟 IC", "color": "#0e8a7b", "risk": "mid", "riskTxt": "关注",
     "sig": "Semtech 12/1 已涨价生效，Altera 1/17 起、PI 2027 Q1（12/10 报道）；ADI 交期 60–70 周，TI 26–52–70+ 周",
     "lead": "26–70+ 周", "as_of": "2026-12-10",
     "mean": "24V 电源链路料号集中，替代需过安规；涨价潮已扩至电源/模拟，暂未升高压",
     "act": "关键料号二供认证先行"},
    {"cat": "连接器 / 线束", "color": "#8a6d00", "risk": "lo", "riskTxt": "平稳",
     "sig": "价格随铜价温和上行，供应基本稳定",
     "lead": "8–32 周", "as_of": "2026-12-08",
     "mean": "成本弹性小，主要风险在铜价波动",
     "act": "常规竞价，铜价联动条款"},
]

# BOM shock simulator (Demo weights sum to 100; shock = scenario rise %).
# Totals recomputed: base 4.88 -> +4.9%, stress 10.50 -> +10.5%,
# extreme 18.05 -> +18.1%.
ELEC_BOM = [
    {"name": "面板+触控", "w": 28, "color": "#c2187a",
     "shock": {"base": 3, "stress": 6, "extreme": 10}},
    {"name": "主控/MCU", "w": 18, "color": "#1b6ac9",
     "shock": {"base": 5, "stress": 10, "extreme": 15}},
    {"name": "存储", "w": 14, "color": "#b3402f",
     "shock": {"base": 6, "stress": 18, "extreme": 35}},
    {"name": "PCB", "w": 10, "color": "#009530",
     "shock": {"base": 8, "stress": 15, "extreme": 25}},
    {"name": "被动元件", "w": 8, "color": "#7b3fb3",
     "shock": {"base": 10, "stress": 20, "extreme": 35}},
    {"name": "电源/模拟", "w": 7, "color": "#0e8a7b",
     "shock": {"base": 5, "stress": 10, "extreme": 15}},
    {"name": "连接器", "w": 5, "color": "#8a6d00",
     "shock": {"base": 3, "stress": 6, "extreme": 10}},
    {"name": "其他电子料", "w": 10, "color": "#5a6f61",
     "shock": {"base": 2, "stress": 4, "extreme": 8}},
]
ELEC_BOM_SUBS = {
    "base": "基准情景下，面板、主控与存储三项贡献约五成冲击。",
    "stress": "压力情景下，存储与被动元件成为最大变量，锁价优先级最高。",
    "extreme": "极端情景下冲击接近两成，需同步启动定价传导与设计降本。",
}

ELEC_TIMELINE = [
    ("2026 Q4（现在）",
     ["DRAM 合约价 +10~15% 环比，PC DRAM +13~18%",
      "面板厂 Q4 调价沟通中，玻璃基板已涨 15%+",
      "MLCC 2027 Q1 谈价启动，高端料最紧",
      "电子布 12 月涨价落地，MLCC 1Q27 合约价继续上涨（12 月新信号）",
      "存储现货与合约背离：NAND 晶圆现货周跌 20.46%，DRAM 合约价仍涨（TrendForce 12/9）"]),
    ("2027 年 1 月 1 日",
     ["NXP、瑞萨、ST 三家 MCU 新价生效（调价函已发，ST 为年内第四次）",
      "春节前备货与物流窗口收紧",
      "年度框架协议谈判截止点"]),
    ("2027 Q1",
     ["DRAM 涨幅收窄至 +3~8%，仍为上涨",
      "NAND 转为 0~−5%，存储内部分化",
      "Semtech 12/1 已生效；Altera 1/17、PI 2027 Q1 加入涨价潮（12/10）",
      "高端 MLCC 短缺进入最紧阶段"]),
    ("2027 Q2 – H2",
     ["MLCC 短缺预计延续至 2027 H1 末",
      "DRAM 涨势预计 H2 趋于平稳",
      "新产能释放前，替代料认证是主要对冲"]),
]

# 管理动作：2026-12-08 用户指令删除 ACTION 04「成本传导提前测算」
# （财务 FP&A），3 项保留，编号不重排补位。
ELEC_ACTIONS = [
    ("ACTION 01", "存储与 MLCC 先锁价", "采购",
     "DRAM Q1 仍涨、高端 MLCC 紧到 27H1，Q1 谈价窗口内锁定框架价与配额，避免现货溢价。"),
    ("ACTION 02", "长交期料拉长备货", "供应链 / 计划",
     "MCU 交期 30–55+ 周、存储 26–52 周，安全库存按交期上限而非均值设定，覆盖春节窗口。"),
    ("ACTION 03", "第二料源加速认证", "工程 / 质量",
     "被动、连接器、电源 IC 推进国产/二供认证，把单源料占比降下来，换取谈判筹码。"),
]

ELEC_SOURCES = [
    ("NextPCB 2026 元器件供应风险追踪（11/12 更新）",
     "https://www.nextpcb.com/electronic-component-shortage-tracker-2026"),
    ("ASSELEMS Q3 2026 交期与价格总览",
     "https://asselems.com/en/electronics-component-market-in-q4-2026"),
    ("MarketStory DRAM/NAND 价格（引 TrendForce）",
     "https://marketstory.com/data/dram-prices"),
    ("网易：覆铜板年内第八轮调价",
     "https://www.163.com/dy/article/L9EGS1000519B3D7.html"),
    ("东方财富：面板厂集体提价",
     "https://caifuhao.eastmoney.com/news/20261016195932630610730"),
    ("TrendForce：MLCC 1Q27 合约价继续上涨（2026-11-30）",
     "https://www.trendforce.com/presscenter/news/20261130-13330.html"),
    ("MPBxChange：PCB 材料 2026 年 12 月（铜跌、电子布紧）",
     "https://www.mpbxchange.com/research/pcb-materials-december-2026-copper-glass-cloth"),
    ("ODK：2027 涨价函梳理，NXP/ST/瑞萨（2026-12-07）",
     "https://www.odk.hk/blog/2027-price-hikes-real-shortage-vs-channel-stocking"),
    ("Fusion Greensheet：TI/ADI 交期（2026-11）",
     "https://www.fusionww.com/insights/the-greensheet-november-2026"),
    ("Creative IT 转述 TrendForce 12/9 现货周报（NAND 晶圆 −20.46%、DDR4 −1.85%）",
     "https://www.creativeit.uk/news/flash-prices-tumble-dram-climbs/"),
    ("Chip Dispatch：电源/模拟涨价潮，Semtech/Altera/PI（2026-12-10）",
     "https://chipdispatch.com/articles/power-management-chips-join-price-hike-wave-through"),
]


def elec_section_html():
    """Static HTML for the electronics view (hidden until the filter
    picks it). Numbers are static text; interaction lives in ELEC_JS."""
    kpis = "".join(
        '<div class="elecKpi"><div class="elecKpiV">' + v + "</div>"
        '<div class="elecKpiL">' + label + "</div>"
        '<div class="elecKpiN">' + note + "</div></div>"
        for v, label, note in ELEC_KPIS)
    risks = "".join(
        '<tr data-risk="' + r["risk"] + '">'
        '<td class="cat"><span class="dot" style="background:' + r["color"]
        + '"></span>' + r["cat"] + "</td>"
        '<td data-l="最新公开信号" class="sig">' + r["sig"] + "</td>"
        '<td data-l="交期" class="lead num">' + r["lead"] + "</td>"
        '<td data-l="信号截至" class="num">' + r["as_of"] + "</td>"
        '<td data-l="风险"><span class="elecPill ' + r["risk"] + '">'
        + r["riskTxt"] + "</span></td>"
        '<td data-l="对 HMI 的含义">' + r["mean"] + "</td>"
        '<td data-l="建议动作">' + r["act"] + "</td></tr>"
        for r in ELEC_RISKS)
    timeline = "".join(
        '<div class="elecTl"><div class="elecTlDate">' + d + "</div><ul>"
        + "".join("<li>" + item + "</li>" for item in items)
        + "</ul></div>"
        for d, items in ELEC_TIMELINE)
    actions = "".join(
        '<div class="elecAct"><div class="elecActNo">' + no + "</div>"
        '<div class="elecActT">' + title + '</div>'
        '<div class="elecActD">' + dept + "</div>"
        '<p>' + body + "</p></div>"
        for no, title, dept, body in ELEC_ACTIONS)
    sources = " · ".join(
        '<a href="' + url + '" target="_blank" rel="noopener">' + label + "</a>"
        for label, url in ELEC_SOURCES)
    return (
        '<div id="viewElec" hidden>'
        '<div class="elecHero"><span class="elecBadge">DEMO · 演示版</span>'
        '<div class="elecEyebrow">电子料价格趋势 · 无锡普洛菲斯（Pro-face）HMI</div>'
        '<h2>电子料涨价已从存储扩散到被动、PCB 与面板，2027 年一季度是锁价谈判窗口</h2>'
        '<p>面向无锡普洛菲斯（Pro-face）人机界面产线的电子料价格面板：把公开市场信号翻译成 HMI 的 BOM 成本语言——哪类料在涨、涨多快、交期多长、对整机成本冲击多大。</p>'
        '<p class="tag">' + elec_status_line() + ' · 口径：公开市场信号（TrendForce 等），非内部采购价 · '
        '指数与 BOM 权重为演示假设，正式版替换为内部口径；各品类信号截至日期见热力表</p></div>'
        '<div class="elecKpiGrid">' + kpis + "</div>"
        '<div class="section"><h2>价格趋势指数（2026 年 1 月 = 100）</h2>'
        '<p class="tag">点选品类开关曲线；存储涨幅过大时切到对数轴看其余品类。悬停/点按查看当月指数。</p>'
        '<div class="elecChartCtl"><div id="elecChips" class="elecChips"></div>'
        '<div class="elecSeg"><button type="button" id="elecSegLin" class="on">线性轴</button>'
        '<button type="button" id="elecSegLog">对数轴</button></div></div>'
        '<div class="elecChartWrap"><svg id="elecChart" viewBox="0 0 1000 420" class="chartSvg" role="img" aria-label="电子料价格趋势指数"></svg>'
        '<div id="elecTip" class="elecTip"></div></div>'
        '<p class="tag">注：演示指数，方向与量级锚定公开涨幅（如 DRAM Q1 +93~98%、Q4 +10~15%；CCL 年内多轮调价），非任何具体料号的采购价。'
        '正式版建议接入：TrendForce 合约价、供应商调价函台账、内部 PO 价格指数三条线对照。</p></div>'
        '<div class="section"><h2>品类风险热力表</h2>'
        '<p class="tag">按对 HMI 整机的成本与交付影响排序，信号均标注公开来源。</p>'
        '<div class="elecFbtns">'
        '<button type="button" class="elecFbtn on" data-f="all">全部</button>'
        '<button type="button" class="elecFbtn" data-f="hi">高压</button>'
        '<button type="button" class="elecFbtn" data-f="mid">关注</button>'
        '<button type="button" class="elecFbtn" data-f="lo">平稳</button></div>'
        '<div class="elecTableWrap"><table class="elecTable"><thead><tr>'
        '<th>品类</th><th>最新公开信号</th><th>交期</th><th>信号截至</th><th>风险</th><th>对 HMI 的含义</th><th>建议动作</th>'
        '</tr></thead><tbody id="elecRiskBody">' + risks + "</tbody></table></div></div>"
        '<div class="section"><h2>BOM 成本冲击模拟（演示权重）</h2>'
        '<p>假设一台中尺寸 HMI 的电子料 BOM 结构，测算未来两个季度各品类涨价对整机电子料成本的传导。权重为演示假设，正式版替换为内部 BOM 后即为真实测算。</p>'
        '<div class="elecSim">'
        '<button type="button" class="on" data-s="base">基准 · 涨幅按公开预测中枢</button>'
        '<button type="button" data-s="stress">压力 · 调价函全额落地</button>'
        '<button type="button" data-s="extreme">极端 · 短缺扩散 + 抢料溢价</button></div>'
        '<div class="elecImpact"><span id="elecImpactVal">+4.9<small>%</small></span>'
        '<span class="elecImpactL">整机电子料成本冲击（未来两季）</span></div>'
        '<p class="tag" id="elecImpactSub">' + ELEC_BOM_SUBS["base"] + "</p>"
        '<p class="tag">读法：条形为各品类对总冲击的贡献（权重 × 涨幅），右侧为「权重 · 情景涨幅」。管理层只需看总冲击与前三大贡献项，即可决定锁价与备货的优先级。</p>'
        '<div id="elecBars"></div></div>'
        '<div class="section"><h2>未来两季关键节点</h2>'
        '<p class="tag">把涨价函、谈价窗口与短缺峰值排到同一条时间线上，提前排采购与工程动作。</p>'
        + timeline + "</div>"
        '<div class="section"><h2>建议管理动作</h2>'
        '<p class="tag">三项动作分别对应锁价、备货与替代，可直接拆到责任部门。</p>'
        '<div class="elecActGrid">' + actions + "</div></div>"
        '<div class="section"><h2>数据来源（公开）</h2><p class="tag">' + sources + "</p>"
        '<p class="tag">本页为演示版：趋势指数、BOM 权重与情景涨幅均为示意假设，不代表无锡普洛菲斯的实际采购价格或成本结构。'
        '正式版接入内部 PO 指数与调价函台账后，口径以内部数据为准。</p></div>'
        "</div>"
    )


# Interactive JS for the electronics view (trend chart, risk filter,
# BOM simulator). Ported from the Demo; numbers come from the data
# tables above, rendered via JSON so the audit can recompute them.
ELEC_JS = """
(function(){
  var MONTHS=["1月","2月","3月","4月","5月","6月","7月","8月","9月","10月","11月","12月"];
  var SERIES=""" + json.dumps(ELEC_SERIES, ensure_ascii=False) + """;
  var active={}; SERIES.forEach(function(s){active[s.id]=true;});
  var logScale=false;
  var chipsEl=document.getElementById("elecChips");
  SERIES.forEach(function(s){
    var b=document.createElement("button");
    b.type="button"; b.className="elecChip on"; b.style.setProperty("--dc",s.color);
    b.setAttribute("aria-pressed","true");
    b.innerHTML='<span class="dot"></span>'+s.name+' <b class="num">'+s.data[11]+'</b>';
    b.addEventListener("click",function(){active[s.id]=!active[s.id];b.classList.toggle("on",active[s.id]);b.setAttribute("aria-pressed",String(active[s.id]));draw();});
    chipsEl.appendChild(b);
  });
  var segLin=document.getElementById("elecSegLin"), segLog=document.getElementById("elecSegLog");
  segLin.addEventListener("click",function(){logScale=false;segLin.classList.add("on");segLog.classList.remove("on");draw();});
  segLog.addEventListener("click",function(){logScale=true;segLog.classList.add("on");segLin.classList.remove("on");draw();});
  var svg=document.getElementById("elecChart"), tip=document.getElementById("elecTip");
  var W=1000,H=420,PL=56,PR=86,PT=18,PB=38;
  function x(i){return PL+(W-PL-PR)*i/11;}
  function draw(){
    var vis=SERIES.filter(function(s){return active[s.id];});
    var maxV=120;
    vis.forEach(function(s){s.data.forEach(function(v){if(v>maxV)maxV=v;});});
    var ticks,yOf;
    if(logScale){
      var lo=Math.log10(90), hi=Math.log10(Math.max(120,maxV*1.08));
      yOf=function(v){return PT+(H-PT-PB)*(1-(Math.log10(v)-lo)/(hi-lo));};
      ticks=[100,150,200,300,400,600].filter(function(t){return t<=maxV*1.08;});
      if(ticks.indexOf(100)<0)ticks.unshift(100);
    }else{
      var top=Math.ceil(maxV*1.06/100)*100;
      yOf=function(v){return PT+(H-PT-PB)*(1-(v-80)/(top-80));};
      ticks=[]; for(var t=100;t<=top;t+=(top>400?100:50))ticks.push(t);
    }
    var g="";
    ticks.forEach(function(t){var y=yOf(t);g+='<line class="grid-line" x1="'+PL+'" x2="'+(W-PR)+'" y1="'+y+'" y2="'+y+'"/>';g+='<text class="axis-txt" x="'+(PL-8)+'" y="'+(y+4)+'" text-anchor="end">'+t+'</text>';});
    MONTHS.forEach(function(m,i){g+='<text class="axis-txt" x="'+x(i)+'" y="'+(H-12)+'" text-anchor="middle">'+m+'</text>';});
    g+='<line x1="'+PL+'" x2="'+(W-PR)+'" y1="'+yOf(100)+'" y2="'+yOf(100)+'" stroke="#8a8f98" stroke-width="1" stroke-dasharray="4 4" opacity=".55"/>';
    vis.forEach(function(s){
      var pts=s.data.map(function(v,i){return x(i).toFixed(1)+","+yOf(v).toFixed(1);}).join(" ");
      g+='<polyline points="'+pts+'" fill="none" stroke="'+s.color+'" stroke-width="2.6" stroke-linejoin="round" stroke-linecap="round"/>';
      var lx=x(11), ly=yOf(s.data[11]);
      g+='<circle cx="'+lx+'" cy="'+ly+'" r="4" fill="'+s.color+'"/>';
      g+='<text x="'+(lx+9)+'" y="'+(ly+4)+'" font-size="13" font-weight="700" fill="'+s.color+'">'+s.data[11]+'</text>';
    });
    for(var i=0;i<12;i++){g+='<rect class="hov" data-i="'+i+'" x="'+(x(i)-32)+'" y="'+PT+'" width="64" height="'+(H-PT-PB)+'" fill="transparent"/>';}
    svg.innerHTML=g;
    svg.querySelectorAll(".hov").forEach(function(r){
      function show(ev){
        var i=+r.getAttribute("data-i");
        var rows=vis.slice().sort(function(a,b){return b.data[i]-a.data[i];}).map(function(s){return '<span style="color:'+s.color+'">●</span> '+s.name+' <b>'+s.data[i]+'</b>';}).join("<br>");
        tip.innerHTML="<b>2026 年 "+MONTHS[i]+"</b><br>"+rows;
        var box=svg.getBoundingClientRect();
        var px=(ev.clientX-box.left), py=(ev.clientY-box.top);
        tip.style.opacity="1";
        var tw=tip.offsetWidth;
        tip.style.left=Math.min(Math.max(4,px+14),box.width-tw-4)+"px";
        tip.style.top=Math.max(4,py-10)+"px";
      }
      r.addEventListener("pointermove",show);
      r.addEventListener("pointerdown",show);
      r.addEventListener("pointerleave",function(){tip.style.opacity="0";});
    });
  }
  draw();
  document.querySelectorAll(".elecFbtn").forEach(function(b){
    b.addEventListener("click",function(){
      document.querySelectorAll(".elecFbtn").forEach(function(o){o.classList.remove("on");});
      b.classList.add("on");
      var f=b.getAttribute("data-f");
      document.querySelectorAll("#elecRiskBody tr").forEach(function(tr){
        tr.style.display=(f==="all"||tr.getAttribute("data-risk")===f)?"":"none";
      });
    });
  });
  var BOM=""" + json.dumps(ELEC_BOM, ensure_ascii=False) + """;
  var SUBS=""" + json.dumps(ELEC_BOM_SUBS, ensure_ascii=False) + """;
  var barsEl=document.getElementById("elecBars"),
      impactEl=document.getElementById("elecImpactVal"),
      subEl=document.getElementById("elecImpactSub");
  function renderSim(scen){
    var rows=BOM.map(function(b){return {name:b.name,w:b.w,color:b.color,shock:b.shock[scen],contrib:b.w*b.shock[scen]/100};}).sort(function(a,b){return b.contrib-a.contrib;});
    var total=rows.reduce(function(a,r){return a+r.contrib;},0);
    var maxC=rows[0].contrib;
    impactEl.innerHTML="+"+total.toFixed(1)+"<small>%</small>";
    subEl.textContent=SUBS[scen];
    barsEl.innerHTML=rows.map(function(r){
      return '<div class="elecBarRow"><div class="nm">'+r.name+'</div><div class="bar-track"><div class="bar-fill" style="background:'+r.color+';width:'+(r.contrib/maxC*100).toFixed(1)+'%"></div></div><div class="vl num">权重 '+r.w+'% · 涨 <b>+'+r.shock+'%</b></div></div>';
    }).join("");
  }
  renderSim("base");
  document.querySelectorAll(".elecSim button").forEach(function(b){
    b.addEventListener("click",function(){
      document.querySelectorAll(".elecSim button").forEach(function(o){o.classList.remove("on");});
      b.classList.add("on"); renderSim(b.getAttribute("data-s"));
    });
  });
})();
"""
