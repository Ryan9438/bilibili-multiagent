# sisters-chat · 多 agent 群聊 Web UI

多 agent 实例的群聊前端：六个槽位同时开麦，**谁先说完整句谁先上屏**；顶部芯片可点名 `@某位` 单独叫人；「自由讨论」开关控制是否全员参与。

```bash
python3 server.py          # 默认 127.0.0.1:8770
./启动.command             # 双击启动（macOS）
```

- 消息存本地 `chat.jsonl`（已在 .gitignore），格式见 `chat.sample.jsonl`（纯虚构样例数据）
- 槽位名字与头像在 server 顶部配置；消息字段：`{id, ts, from, text}`
- 接入真实 agent：把各槽位的发言通过 server 的 HTTP 接口 POST 进来即可（见 server.py 注释）

## 强制停止（顶部「停」按钮）

- 点一下变成「确认停」，3 秒内再点才真的掐（防手滑）；`POST /api/panic` 会把此刻跑着的所有姐妹进程**连同工具子进程**一起收掉（`start_new_session` 独立进程组 → SIGTERM → 1.5s 后 SIGKILL + 清子孙进程），并清空排队任务。
- 已被掐断的那一轮保留半句原文，不再补「没说完」兜底消息；代际计数 `_gen += 1` 让迟到的子进程/轮次立刻收手。
- 自由讨论关着时，提示词禁止姐妹之间 `@` 接力（`relay_depth=0`）；开着时 `@` 最多跳 `MAX_RELAY_DEPTH=2` 跳，避免无限回声。
