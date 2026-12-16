---
name: scheduled-job-audit
description: "Use when 用户质疑定时任务产出是真无事还是失败。"
version: 1.0.0
author: Hermes Agent (小鲸鱼)
license: MIT
metadata:
  hermes:
    tags: [cron, digest, observability, sqlite, verification]
    category: autonomous-ai-agents
    related_skills: [agent-session-inspection, competitor-news-monitor, hermes-agent]
---

# Auditing a scheduled job's output

## When to Use

主人指着某个定时任务的产出问「是真没新闻，还是出 bug 了」——日报连着两期空白、
看板没变化、心跳一直静默、周检没告警。也用于你自己在动手重跑之前先判断上一趟
到底跑没跑、抓没抓到东西。

不适用：任务是**根本没跑**（pause / next_run 冻结 / gateway 未启动）——那先按
`hermes cron list` + `cron_health.py` 判活，不需要审计内容。

## Hard rules

1. **归档与汇报是被告的证词，不是证据。** 定时任务写进归档的那句「无新增」是它
   自己的声明。判决必须来自两处二手证据：它在会话里真实调用工具拿回的原始返回，
   以及你现在自己去源站重抓一遍。
2. **「源失败」与「零条目」是两种事实。** 报错码、超时、JSON 里没有 items 键、
   返回体是 problem+json——都只能记作覆盖缺口。把它们算成「无新闻」是最严重的
   假阴性，写错一次用户就再也不信整个通道。
3. **窗口算对再判漏报。** 源站时间戳常是 UTC（`2026-12-14T02:09:42Z`），
   换算 +8h 才是 CST；「这趟有没有漏」只在它声明的窗口内比较，窗口之后冒出来的
   条目不是漏报。
4. **结论必须带证据链**：跑了多少个工具调用、抓了哪几个源、源站返回多少条、
   窗口内命中几条；以及哪些通道当时是瞎的。只给「是真的」四个字等于没查。
5. **要修的是产出侧的成因，不是归档。** 查出是 prompt/脚本缺了某个请求头、某源
   不可用，先报告并列出要改的 prompt 原文，等主人点头再改 cron（本地配置不擅自
   动）；改完回读 `~/.hermes/cron/jobs.json` 确认落地。

## Procedure

### 1. 确认这趟确实跑了

```bash
hermes cron list | grep -A8 '<任务名>'
```

看 `state`、`Last run`、`Dispatch`（`on time` / `catch-up after missed fire (32m late)`）、
`Execution: completed <id>`。`paused` 且 `next_run` 冻结在过去 = 静默停摆，
不是内容问题，直接转去判活。

### 2. 读产出：prompt 契约 + 它自己的复述

```bash
ls -t ~/.hermes/cron/output/<job_id>/ | head -3
```

`<job_id>/<timestamp>.md` 里同时有**完整 prompt**（这趟该查哪几类、无新增该怎么写）
和最终 response。先读 prompt 建立判据，再读 response 里列的「备查 / 已验证」清单——
**备查清单出现具体条目是它真读到数据的强信号；清单空而结论是「零条目」，就是红灯**。

### 3. 打开那趟会话，看它到底拿到了什么

Hermes 的 cron 会话与工具返回都在 `~/.hermes/state.db`：

```python
import sqlite3, datetime
c = sqlite3.connect('~/.hermes/state.db'); c.row_factory = sqlite3.Row
for r in c.execute("select id,profile_name,source,started_at,title,tool_call_count "
                   "from sessions where source='cron' order by started_at desc limit 8"):
    print(datetime.datetime.fromtimestamp(r['started_at']), r['tool_call_count'], r['title'])
```

`started_at` 是 **epoch 浮点**（不是 ISO 字符串、不是毫秒），列名是 `profile_name`
不是 `profile`。然后按 `rowid` 顺序导出这趟的工具调用与返回：

```python
rows = c.execute("select role,tool_name,content,tool_calls from messages "
                 "where session_id=? order by rowid", (sid,)).fetchall()
for r in rows:
    if r['role'] == 'assistant' and r['tool_calls']:
        for tc in json.loads(r['tool_calls']):
            fn = tc['function']; print('CALL', fn['name'], fn['arguments'][:160])
    elif r['role'] == 'tool':
        print('  ->', r['tool_name'], len(r['content'] or ''), (r['content'] or '')[:160])
```

判读三件事：①**源返回体积**（几十字节的返回是报错/空，几千字节才是数据）；
②**返回里有没有 problem+json / 4xx / `000` / 超时**；③它据以写「零条目」的是
真数据还是失败返回。用 `content` 里的事件关键字反查（`window`/`limit`/源域名）。

### 4. 自己重抓，独立复核那句「无新增」

拿第 2 步读到的源与窗口，现抓一遍，按窗口切片：

```bash
curl -s --compressed -m 30 "<源 URL>" -o /tmp/x.json
```

只统计**落在窗口内**的条目，并按该任务的分类标准（例如新闻类只看「新模型 / 调价 /
额度 / 传闻」四类）逐条判它是否该进条目。第三方评测、行业观点、产品小功能、
改日期的旧闻都不算——但这些要写进回答当「它跳过的理由」，让主人能自己复核。

### 5. 三种判决，措辞不同

| 证据 | 结论 |
|---|---|
| 会话里源都有数据 + 你重抓窗口内同样空 | **真的静水**；顺带报「窗外已有新条目，下一趟会吃到」 |
| 会话里出现 4xx/406/000/空 items，而汇报写「零条目」 | **静默源失败** = bug；指出是哪次调用、哪种错 |
| 会话里没有对应调用，归档却写了细节 | **编造**，最严重；立刻停掉该任务并报主人 |

另外必报：**当时瞎掉的通道**（超时、解析被污染、RSS 空返回），以及**下一趟能否自愈**。

## Pitfalls

- **别用 `started_at like '2026-12-14%'` 过滤会话**——它是 epoch 数字，条件恒为假、
  返回空表，容易误判「这趟根本没跑」。用 `datetime.fromtimestamp` 打印后人工挑。
- **`sessions` 没有 `profile` 列**，是 `profile_name`；写错直接 OperationalError。
- **curl 少 `--compressed` 会让源看起来「零条目」**：有的源只发压缩内容，不带头
  就返回 406 + problem+json。若汇报引用了该源的具体条目说明它当时带对了头，
  反之就是可疑点。
- **只看归档下结论会被归档骗**：归档是任务自己写的，正文里的「已抓 X 源」也可能是
  它复述给自己的幻觉，必须回到 `messages` 里的原始 tool 返回。
- **一次性任务被提前触发/连触** 时，两趟可能各自读到同一份状态并各报一次；
  审计时先看那天的 executions 里到底有几条 `completed`，别把一趟当成两趟。
- **别把「四类之外」当漏报**：内容农场会把旧闻改上今天的日期，模型/参数/定价要回到
  官方 blog、ModelScope `CreatedTime`、官方 changelog 核对年份，再追加进备查清单。
- **审计完顺手查 prompt 的缺口**：今天的错常来自 prompt 缺硬约束（没写请求头、没写
  某源不可用时怎么办）。把要加的原文列出来给主人看，而不是只报告一个个案。

## References

- `references/ai-news-source-notes.md` — AI 新闻类日报用到的源、返回结构与实测坑
  （aihot 压缩要求与 limit 上限、codex-resets、RSS 清单、改日期旧闻的核对法）。
- `references/prompt-hardening-snippet.md` — 判完「真静水」后仍要给 prompt 补的那段
  取数硬约束（源失败 ≠ 零条目、`--compressed`、时区换算、未覆盖通道记账），可直接复制。
- `agent-session-inspection` — 当被告是**别的 agent 工具**（Z Code / Codex 等）的
  会话时，那套 DB 读法与判活方法在那份技能里。
- `competitor-news-monitor` — 产出侧的分类、去重、发布 vs 已上架口径。
