# 本机数据源速查（Hermes 桌面 + 个人文档）

路径都是相对 `$HOME`。规模写量级不写精确数——库每天都在长，用前现查。

## 一、会话与消息：`~/.hermes/state.db` + `profiles/*/state.db`

每 profile 一份，结构相同（体积差很大）。

### `sessions`（每个会话一行）

关键列：`id, source, model, title, started_at, ended_at, message_count, tool_call_count,`
`input_tokens, output_tokens, cache_read_tokens, cache_write_tokens, reasoning_tokens,`
`estimated_cost_usd, actual_cost_usd, api_call_count, cwd, profile_name, tool_names, archived`

- `source` 取值见过：`cron / desktop / local / oneshot / weixin / gui / kanban` —— 做「我是被谁叫醒的」分布图
- `estimated_cost_usd` 是唯一有值的成本列
- `started_at / ended_at / last_activity_at` 可以直接算会话时长

### `messages`（每条消息一行）

关键列：`session_id, role, content, tool_name, tool_calls, timestamp, token_count, finish_reason, reasoning`

- `role` 实测分布：`assistant / user / tool / session_meta`
- **`token_count` 全 0**（没回填）→ 逐条 token 不可用
- **`timestamp` 是 unix 秒的 float**
- `tool_name` 非空的行就是一次工具调用 —— 做工具排行/热力的唯一可靠来源

### `session_model_usage`（token 与调用次数，逐会话逐模型）

列：`session_id, model, billing_provider, billing_base_url, billing_mode, task, api_call_count, input_tokens, output_tokens, cache_read_tokens, cache_write_tokens, reasoning_tokens`

```sql
select model, billing_provider, sum(api_call_count) calls,
       sum(input_tokens) inp, sum(output_tokens) outp,
       sum(cache_read_tokens) cache_r
from session_model_usage group by model order by inp desc;
```

缓存读量通常比输入量大一个数量级——堆叠面积图画出来是「薄输入压着厚缓存带」，注意坐标轴别用对数骗人。

### `cron_incidents`（故障聚合，只在 `cron/executions.db`）

列：`job_id, error_sig, state, failure_type, first_seen_at, last_seen_at, acked_at, alerted_at, closed_at, error, output_file`

`first_seen_at → closed_at` 天然是一条甘特条；没 closed 的是「还在烧」。

## 二、定时任务：`~/.hermes/cron/` + `profiles/*/cron/`

### `jobs.json`

`{"jobs": [...], "updated_at": ...}`，每个 job 关键字段：

`id, name, prompt, schedule, schedule_display, repeat, enabled, state, paused_at, paused_reason,`
`created_at, next_run_at, last_run_at, last_status, last_error, failure_streak, deliver, origin`

- **时间字段是 `next_run_at`**，`next_run` 基本不存在
- `state`: `scheduled / completed / paused`。`completed` 是「一次性任务跑完了」，不是故障
- 批量被停的特征：`state=paused` 且 `paused_at` 挤在同一秒；过期未跑的特征：`next_run_at` 在过去且 state 还是 scheduled

### `executions.db`

`executions` 列：`id, job_id, source, process_id, pid, status, claimed_at, started_at, finished_at, error, delivery_outcome, scheduled_instant`

- `source`: `builtin`（到点跑）/ `direct`（组件或 `cron run` 手动触发）—— 用来分辨「自己起的」和「被点的」
- `status`: `completed / failed / running / skipped`
- 表里通常一次只留最近约 1000 行，更早的会滚动掉；要长期趋势得自己定期快照

## 三、B站账本：`~/.hermes/bili/`

| 文件 | 用途 |
|---|---|
| `night_log.json` | 夜巡记录，list，字段 `date/bvid/title/verdict/action`（glm 那份多 `ts`） |
| `seen_msgs.json` | 已读消息 id 去重表 |
| `watch_feed.json` | 待看队列 `{"items": [...]}` |
| `popular.json` | 热门接口缓存（含 `code/message/ttl/data`） |
| `mission.txt` | 运营手册正文 |
| `cookies.json` | 凭据，600 权限，**永远不进看板** |
| `shots/` | 抽帧产物 |

`night_log` 里 `bvid` 有三类：真实 `BV...`、`meta`（守卫元信息行）、`-`（fallback 行）。**统计视频数、趟数要先剔除后两类**，否则数字虚高。

## 四、操作日志：`~/Desktop/B站账号操作日志.md`

markdown 表格：`| 时间 | 类型 | 动作 | 对象 | 发起原因 | 结果 |`

- 表头占两行（列名 + `|---|` 分隔线），解析跳过前 2 行
- 类型取值：`读 / 写`（偶见 `更正`）
- 动作名带 `[小鲸鱼]` / `[小大姐]` 前缀 → 统计前合并
- 时间列前 10 位就是日期

## 五、协作文档：`~/Desktop/Hermes/协作/`

| 文件 | 说明 |
|---|---|
| `海螺.md` | 姐妹协作总约定（分节：架构变更/茶话会/分工/频率/铁律/日志/梗库…） |
| `梗.md` | 梗条目（`### 梗名` 三级标题分节） |
| `梗_已用.md` | 防撞登记，markdown 表格，按发声 +1 行 |
| `story_party.md` | 主人讲往事的故事会存档 |
| `YYYYMMDD[_HHMM]_<作者>_<标题>.md` | 调研/纪要/交接/复盘，命名自带作者与日期 |

文件命名里的日期前缀可以直接抽出来做时间轴，不用读 mtime。

## 六、其他

- `~/Desktop/Hermes/姐妹群聊/chat.jsonl`：字段 `id, ts, from, text, image`。**说话人字段是 `from`**，`ts` 是 unix 秒；`avatars/` 里有六张立绘头可做关系图节点
- `~/Desktop/小说存稿/*.docx`：主人作品正文，要用 docx 解析转文本，不能当 md 读
- `~/.hermes/memories/*.md`：MEMORY / USER 两份 profile 独立
- `~/.hermes/skills/**/SKILL.md`：技能库，数量可观，适合做「技能使用排行」的对照表
- `~/.hermes/cron/output/<job_id>/`：每次执行的输出留档
