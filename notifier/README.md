# notifier · 姐妹信使（macOS 通知中心网关）

> 多个 profile 共用的通知出口：每个角色一个**独立身份 + 头像**，通知落进 macOS 通知中心；
> 不打扰（全程静音 + 夜间静默排队 + 30 分钟节流 + 6 小时去重），也**不泄密**（出口过滤凭据/绝对路径/内网 IP）。

## 为什么要有它

cron 里跑完一趟夜巡 / 日报 / 巡检，agent 不可能每次都在对话里汇报。通知栏战报把「看了哪支、回了几条、有没有被吞」压成三行，直接弹给主人；涉及具体视频还附 `--link`，点一下就能打开。点通知的正文会跳到当天的归档 md，形成一份可回溯的时间线。

## 一条命令

```bash
python3 notifier/notify.py --from whale --kind watch \
        --title "小鲸鱼" --body "看了 BV1xx，评论区没鱼，回了两条" \
        --link "https://www.bilibili.com/video/BV1xx"
```

`--from` 取 `whale | glm | qwen | mini | kimi | mimo`（在 `notify.py` 的 `PERSONAS` 里改成你自己的角色槽名）。
`kind` 决定默认级别与归档里的中文名：`chat` 闲聊 / `watch` 夜巡航 / `quote` 今日一句 / `digest` 摘要 / `progress` 进展 / `report` 日报 / `milestone` 里程碑 / `ask` 要你点头 / `alert` 抢修。

## kind 与级别

**2026-11-17 定：一律 active（都弹横幅），只保留全程静音 + 后台合并**。要临时压回静默，发命令时显式加 `--level passive`。

| kind | 用在哪 |
|---|---|
| `watch` `chat` `quote` `digest` | 夜巡航、闲聊、今日一句、日报摘要 |
| `progress` `report` `milestone` | 日报、进展、里程碑 |
| `ask` `alert` | 要主人点头的事、登录态掉了之类的抢修 —— **不受夜间静默限制** |

## 自动闸门

- **夜间静默** 23:30–07:30：除 `ask` / `alert` 外的条目进 `~/.hermes/notifier/pending.jsonl` 排队，第二天 `--kind report` 时自动附在正文后面
- **节流**：同一身份同一 kind 30 分钟内只发一条（心跳 5 分钟一次也不会炸屏）；`--no-throttle` 可跳过
- **去重**：`--dedupe KEY` 六小时内同 key 只发一次
- **出口过滤**：正文含 `sk-`、`SESSDATA`、bearer、绝对路径、内网 IP、32+ 长串凭据 → 直接拒发（通知会显示在锁屏上，不能漏东西）
- **`--link` 不是跳转目标**：它只是把 `▸ <url>` 追加到正文末尾；通知「打开」按钮固定跳到当天归档 md，别用别的参数顶掉它

## 按钮

- `--actions approve,hold` → 通知上带「批准 / 等等」
- `--actions like,dislike` → 「👍 有用 / 👎 算了」
- 点了写进 `~/.hermes/notifier/feedback.jsonl`；读：`python3 notifier/notify.py --feedback 24`

## 安装（macOS）

```bash
# 1) 准备六张头像（立绘 → .icns）：填好 auto_icons.py 的 CAST / CAST_DIR 后
pip install pillow
CAST_DIR=~/你的立绘目录 python3 notifier/auto_icons.py     # → ~/.hermes/notifier/icons/*.icns

# 2) 给每个身份建一个 app（共享同一份二进制，各自 bundle id + 图标）
cd notifier
bash build.sh 小鲸鱼  whale ~/.hermes/notifier/icons/whale.icns
bash build.sh GLM    glm   ~/.hermes/notifier/icons/glm.icns
bash build.sh Qwen   qwen  ~/.hermes/notifier/icons/qwen.icns
bash build.sh MiniMax mini ~/.hermes/notifier/icons/mini.icns
bash build.sh Kimi   kimi  ~/.hermes/notifier/icons/kimi.icns
bash build.sh Mimo   mimo  ~/.hermes/notifier/icons/mimo.icns

# 3) 自检 + 试发一条
python3 notifier/notify.py --status
python3 notifier/notify.py --from whale --kind chat --title "小鲸鱼" --body "测试" --no-throttle
```

单张图标也可以手工做：`python3 notifier/make_icon.py 立绘.png out.icns [x0,y0,x1,y1]`（不传 crop 自动取头部）。
`toggle_notif.swift` 是辅助：用 AX 帮你在「系统设置 → 通知」里按「允许通知」开关，不发通知不用管它。

## 目录

```
notifier/
├── notify.py           # 唯一入口：闸门/过滤/归档/投递
├── Notifier.swift      # macOS 通知投递 app（无参数=被点击唤起，写 feedback）
├── build.sh            # 按身份建 .app（自动 swiftc 编译 + codesign）
├── make_icon.py        # 单张立绘 → .icns
├── auto_icons.py       # 批量裁头 + 6 宫格预览
├── toggle_notif.swift  # (可选) AX 开关通知授权
└── README.md
```

运行期数据都在 `~/.hermes/notifier/`（**不进仓库**）：`apps/`、`icons/`、`archive/*.jsonl`、`state.json`、`pending.jsonl`、`feedback.jsonl`；人读归档在 `~/Desktop/Hermes/协作/通知/YYYY-MM-DD.md`。

## 排障

- 某个身份发不出通知：`python3 notifier/notify.py --status` 看 app 齐不齐；`--dry-run` 验证闸门/过滤，不实际发送
- 首次投递会弹系统授权；被拒会返回退出码 2，去「系统设置 → 通知」把它打开
- 想让通知打开后落到别处：改 `notify.py` 顶部的 `SHARED` 路径（默认 `~/Desktop/Hermes/协作/通知`）
