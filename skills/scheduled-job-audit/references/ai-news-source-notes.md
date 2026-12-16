# AI 新闻类日报的源与返回结构（本机实测）

只记「拿数据要用什么姿势、失败长什么样」。判读口径见 SKILL.md。

## aihot.news

```bash
curl -s --compressed -m 30 \
  "https://aihot.news/api/v1/items?window=24h&mode=all&limit=100" -o /tmp/a24.json
curl -s --compressed -m 30 \
  "https://aihot.news/api/v1/items?window=7d&mode=all&limit=100" -o /tmp/a7d.json
curl -s --compressed -m 30 "https://aihot.news/api/v1/codex-resets" -o /tmp/cr.json
```

- **必须压缩**：不带 `Accept-Encoding: gzip|br` 的请求回
  `406 /problems/compression-required`，body 是
  `{"type":"/problems/compression-required",...,"code":"compression_required"}`——
  **没有 items 键**。把它读成「零条目」就是假阴性。`curl --compressed` 或
  `web_extract` 即可。
- `limit` 上限 100：传 200 回 `400 /problems/invalid-request`（`limit must be an
  integer from 1 to 100`），一样没有 items 键。
- 正常返回：`{schemaVersion, query, items[], page{count,hasMore,nextCursor}}`，
  单页最多 100 条，24h 窗口一般 80-90 条。
- `items[]` 字段：`publishedAt`（UTC，带 Z）、`category`、`title`、`id`。
  `category` 取值实测：`ai-models` / `ai-products` / `industry` / `opinion` / `tip` / `paper`。
  **只有 `ai-models` 才是新模型口径**，`ai-products` 是产品功能、`paper` 是论文。
- CST 换算：`publishedAt + 8h`。窗口边界一律先换算再比较。
- `codex-resets` 给的是「额度重置」台账：`{checkedAt, events[{at, status}]}`，
  `status=confirmed` 才算数；`checkedAt` 只证明它查过，不证明有新事件。

## RSS / 官网清单

| 源 | 备注 |
|---|---|
| `https://www.ithome.com/rss/` | 单次约 60 条，`pubDate` 是 GMT（+8h 得 CST），中文 AI 消息最全 |
| `https://the-decoder.com/feed/` | 英文，发布类报道较准 |
| `https://openai.com/news/rss.xml` | 官方发布 |
| `https://deepmind.google/blog/rss.xml` | 官方发布 |
| `https://www.anthropic.com/news/rss.xml` | 官方发布 |
| `https://qbitai.com/feed` | 会 301，`curl -L` 跟上 |
| `https://github.blog/changelog/feed/` | 只作「下线/预告」类备查 |

聚合日报（AGI Hunt `agihunt.info/daily/<日期>`、getai 类日报）只能当索引：条目多为
二次复述，判新不新要回到原始源头。

## 本机取数坑

- **HuggingFace 别当新模型流水线**：本机 `huggingface.co` 解析到
  `157.240.x`（无关网段）、`curl` 回 `000` 超时——但那常常只是**主人没开 VPN**，
  开了就正常。所以别把「被污染」写成结论，用前先
  `curl -m 10 -o /dev/null -w '%{http_code}' https://huggingface.co/api/models?limit=1`
  探一次：200 就用，000 就把这一轮记成「HF 通道未覆盖」并换 aihot `ai-models` /
  ModelScope / IT之家兜，不要在 prompt 里写死依赖它。
- **ModelScope**：`model?name=` 页面里 `CreatedTime` 是判断「今天发布的」唯一硬证据，
  聚合站转载稿的日期常被改成当天。
- **改日期旧闻**：每年都会有人把 Qwen / MiMo / ERNIE 这类老模型以「今日发布」重贴。
  核对三处——官方 blog 的年份、ModelScope `CreatedTime`、当天 IT之家/量子位有无当日稿；
  三者都不支持就写进备查而不是条目。

## 归档去重

报之前先查那天归档里有没有：「这条是不是已经报过了」。

```bash
cd ~/Desktop/Hermes/协作/小鲸鱼日报 && grep -rln '<关键词1>\|<关键词2>' *.md | tail -5
grep -rn '<关键词>' *.md | head
```

`write_file` 是整文件覆盖：追加一期前先 `read_file` 取回全文再拼，否则会抹掉当天
前几期。
