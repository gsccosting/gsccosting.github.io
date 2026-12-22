# Finance Daily 仓库自动更新（影子模式）

## 架构
- `.github/workflows/finance-daily-shadow.yml`：每天 07:00（Asia/Shanghai）+ 手动触发；`permissions: contents: read`，无 commit/push/发布步骤，产物只存 Actions artifact（90 天）。
- 构建套件进仓库：`build_index.py`、`audit_index.py`、`model_page.py`、`electronics.py`、`elec-state.json`、`gold-series.json`、`schneider-fundamentals-2026-12-03.md`、`industries/`、`data/finance-daily-archive-2026.json`。存档路径由环境变量 `FINANCE_DAILY_ARCHIVE` 指定（本地默认路径不变，2026-12-20 已改并实测）。
- `scripts/fetch_prices.py`：SMM 铜/铝均价（smm.com.cn/price）、1#银区间价（smm.cn/smm_price）、LBMA 金下午定盘；不含税 ÷1.13；fail-closed，取不到就失败、绝不编数。备用源 qualify 前不进 job。
- `scripts/compare_shadow.py`：与现流程已发布版次逐项比对，产出比对报告。

## 影子验证 SOP
1. 现流程照常 07:00 出日报、发布网站（唯一对外通道不变）。
2. 仓库 job 同期影子跑：取数 → 构建 → 审计 21/21 → 比对报告（artifact）。
3. 08:10 自查时把当日比对结果记入 `../repo-auto-validation.md`（铜银铝金汇率、版次、审计）。
4. FAIL：记录根源、修代码、连续一致计时重置；线上不受影响。
5. 连续 1 年一致（Robert 2026-12-22 延长，原 3 个月） → 向 Robert 申请上线；他确认后才切换发布步骤。

## 上线后兜底
- 08:10 自查覆盖仓库发布结果；仓库失败先手动补齐数据发布、再修仓库代码；每天 08:00 前数据完美上线。
- 每日快照 `archive/index-YYYY-MM-DD.html` 回滚预案保留；可随时切回现流程手动发布。

## 当前状态（2026-12-20 kickoff）
- 本地隔离干跑：自包含构建审计 21/21，产出与线上 index.html 逐字节一致。
- 未推仓库（本地 gh 未登录；且 schedule 需 workflow 在默认分支，需 Robert 确认推送方式）。
- 取价解析器待钉版（影子第 1 周逐日比对调通）；正式 3 个月计时自 workflow 首次在仓库跑通比对起算。
