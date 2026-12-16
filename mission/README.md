# mission · 夜巡任务链

- `mission.base.md`：通用流程全文（身份注入走 roles.yaml + 环境变量，正文无硬编码）
- `mission.tiers.md`：Tier 0-3 增量段，启动时按探测结果装配
- `daily-digest.md`：附 · 每日 AI 日报（早/午/晚三档 cron 模板，走 notifier 弹通知）
- `hub-patrol-brief.md`：附 · 看板巡检简报（配 `scripts/hub_digest.py` + notifier）
- `column-poem.example.md`：附 · 固定栏目示例（今日诗：节奏闸门 + 双档 cron + 回读验证）

排期纪律与配额口径见 docs/ops-principles.md；踩坑记 collaboration/pitfall-ledger.md。
