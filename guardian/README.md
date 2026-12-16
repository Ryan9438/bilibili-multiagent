# guardian · 放行门禁

「机器醒着 ≠ 人醒着」——看片消耗配额前先确认人真的在。三种模式（GUARDIAN_MODE）：

- `manual`：用户点菜单栏鲸鱼 🐋 显式放行（AwakeWindow.app，源码 AwakeWindow.swift + WhaleIcon.swift，swiftc 编译）；窗口剩余时长决定 level（watch/comments/reply）
- `time_window`：按配置时段判断，非 macOS 等价可用
- `none`：Tier 0 只读模式不需要

- `awake_gate.py watch`：本趟第一件事，按返回 level 走，别自己估
- 窗口是**机器属性**，多号共用；提前开干 = 窗口就是授权

## 文件

| 文件 | 作用 |
|---|---|
| `AwakeWindow.swift` | 菜单栏组件：左键弹时长菜单（10/20/30/60 分钟）/ 右键 +10 并触发夜巡；写 `~/.hermes/awake/window.json` + `history.log`；菜单里带今日看片配额、文档后台/群聊入口、QQ 通道切换、**B 站任务状态** |
| `WhaleIcon.swift` | 菜单栏鲸鱼模板图（内嵌 PNG，深浅色自动反色），`swiftc` 与主文件一起编译 |
| `build.sh` | 一步重建：编译两文件 → ad-hoc 签名 → 备份旧二进制 → 替换 → 重启（`--no-restart` 只编译） |
| `awake_gate.py` | 唯一仲裁口：`watch` / `reply` / `--json` / `--check` |
| `awake_window.py` | 读/写窗口登记；`--open 30` / `--close` / `--quiet` |

## 关窗 = B 站线一键刹车（可选，默认随源码）

主动关闭窗口（`user_cancel` / `remote_close`，**`expired` 到期不算**）时，对两个 profile 的 B 站 cron 任务（按名字关键词 `夜巡 / B站收信心跳 / 补漏守卫 / 今日诗`）先 `cancel` 再 `pause`；暂停名单落盘到 `~/.hermes/awake/bili_paused.json`，**下次开窗只恢复名单里的那几条** —— 主人手动停掉的任务不在名单里，绝不被重新拉起。日报、看板、周检等非账号任务不碰。

命令行入口（测试 / 脚本也能用）：

```bash
AwakeWindow.app/Contents/MacOS/AwakeWindow --bili-status   # JSON：jobs + 被关窗暂停的名单
AwakeWindow.app/Contents/MacOS/AwakeWindow --bili-pause    # 同步执行 cancel + pause
AwakeWindow.app/Contents/MacOS/AwakeWindow --bili-resume   # 恢复名单里的任务
```

构建（需要 Xcode Command Line Tools 里的 `swiftc`）：

```bash
bash guardian/build.sh              # 编译 + 替换 /Applications/AwakeWindow.app + 重启
bash guardian/build.sh --no-restart # 只编译到 ~/.hermes/awake/AwakeWindow.new
```

> 两个 profile 的 jobs.json 路径、`HERMES_BIN`（默认 `~/.hermes/hermes-agent/.hermes/bin/hermes`）写死在 `AwakeWindow.swift` 顶部，按你的安装位置改。
