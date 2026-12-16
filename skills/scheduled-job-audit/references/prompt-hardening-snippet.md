# 给「新闻类日报」prompt 补的取数硬约束（可直接复用）

判决为「真静水」时仍要补的一段。成因几乎总是：prompt 只写了「无新增怎么措辞」，
没写「源失败怎么办」，于是源一挂，模型顺手写成「还没有新闻呢」。

插在「一、搜集」之后、「二、去重」之前，三份日报（早/午/晚）各一份，逐字一致：

```
一·五、取数硬约束（违反就会把「源挂了」写成「没新闻」）：
- 抓 aihot.news 与任何 RSS / JSON：一律 `curl -s --compressed -m 30`（或 web_extract）。
  不带压缩头回 406 /problems/compression-required，返回体里没有 items 键；
  aihot 的 limit 上限是 100，传 200 回 400 /invalid-request。
- 任何源出现 4xx、000、超时、空 items、problem+json：只记作「本轮该通道未覆盖」，
  写进归档的「未覆盖通道」一行，绝不许当成「零条目」。四类里任一类完全没取到数据时，
  本期不许写「无新增」——正文写「这期有源没取到，先报已知的 N 条」，
  并在末尾列出瞎掉的通道。
- 判窗口先换算时区：aihot 的 publishedAt 是 UTC，+8 小时才是北京时间。
- 归档末尾固定加一行「未覆盖通道：…」（全正常就写「无」），便于次日补。
```

落地姿势：长 prompt 别在 shell 里拼引号，用 `execute_code` 里
`subprocess.run(['hermes','cron','edit',jid,'--prompt',newp], capture_output=True, text=True)`
传列表参数最稳。改完回读 `~/.hermes/cron/jobs.json` 用关键字断言
（如 `'未覆盖通道' in prompt`），不要只看 CLI 回显的 `Updated job:`。
