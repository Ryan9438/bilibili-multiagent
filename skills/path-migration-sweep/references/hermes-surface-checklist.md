# 本机 Hermes 体系里要扫的引用面

按「改漏了会让什么坏」排序。搬迁/改名任何被这些地方引用的目录时，照这张表逐面过一遍。

## 一、运行时会真的坏（最优先）

| 面 | 典型路径 | 怎么验 |
|---|---|---|
| 生成/服务脚本 | `~/.hermes/scripts/*.py`（看板生成器、摘要器、账号工具链） | `python3 -m py_compile`，再真跑一次；服务型要重启后打业务探针端点 |
| 通知器 | `~/.hermes/notifier/notify.py`（归档目录常量） | `python3 -c "import notify; print(notify.<CONST>)"` + `os.path.isdir()`，**别真发** |
| LaunchAgent plist | `~/Library/LaunchAgents/com.hermes.*.plist`（ProgramArguments + WorkingDirectory 两处） | `plutil -lint` 逐个；改完必须 bootout → bootstrap，只 kickstart 仍用旧值 |
| 编译型菜单栏组件 | `~/.hermes/<comp>/X.swift` → `/Applications/X.app` | 重编到临时路径 → 备份旧二进制 → 换入 → `codesign -f -s -` → 重启 → 调只读 CLI 探针 |
| cron 任务 prompt | `~/.hermes/cron/jobs.json`、`~/.hermes/profiles/*/cron/jobs.json` | `json.load` + `hermes cron list`（后者能查出字段语义错） |
| 插件 | `~/.hermes/plugins/*/` | grep；有硬编码路径的工具要重新 enable 才生效 |
| 项目内脚本 | 被搬迁目录里的 `*.sh` / `*.mjs` / `.command` / 服务守护脚本 | 真跑（带 timeout） |

## 二、会让人设/行为悄悄变歪

| 面 | 典型路径 | 备注 |
|---|---|---|
| `SOUL.md` | `~/.hermes/SOUL.md` + `~/.hermes/profiles/<p>/SOUL.md`（每 profile 一份，内容各不同） | 编了群聊时不加载 skill，只有 SOUL 生效 → 这里的路径必须对。**注意空壳 profile 的 SOUL.md 可能是 0~1 字节**，那是没写人设，不是改漏了 |
| `memories/MEMORY.md` | 同上，每 profile 一份 | 长条目里常嵌启动命令与端口，要连同命令一起核。**先确认这份记忆是它自己攒的**：与别的 profile 逐字相同的部分是克隆来的，不代表它知道这些事 |
| mission 文件 | `~/.hermes/bili/mission.txt`、`profiles/<p>/bili/*.txt` | 定时任务每次整段读它 |
| skills | `~/.hermes/skills/` + `profiles/<p>/skills/`（多份拷贝，含 `.archive`） | 只改活的那几份，`.archive`/`.bak` 是历史 |

## 三、人读的活文档

| 面 | 典型路径 |
|---|---|
| 跨 profile 协作协议 | 共享目录里的「海螺」类文件（分工、铁律、频率都写在这） |
| 踩坑单 / 梗库 / 梗库防撞表 | 共享目录里的 `.md` |
| 看板方案/验收标准类历史方案书 | 只在正文里引用路径，改了不影响运行，但读起来要对 |
| 交付包 README | 被搬迁目录内部的 `README.md`，含 `cd "$HOME/Desktop/<旧名>"` 这类命令 |

## 四、明确不改（是历史事实）

- `~/.hermes/logs/`、`~/.hermes/profiles/*/logs/`
- `~/.hermes/cron/output/`、`process-results/`
- `~/.hermes/sessions/`、`profiles/*/sessions/`
- 脚本生成物里的历史归档：日报 `YYYY-MM-DD.md`、聊天 `archive/*.jsonl`
- 账号操作审计流水（一行一次已发生的事，改了等于伪造审计）
- 冻结快照目录（开源准备用的 `reference/` 一类）

## 五、容易忘的三类

1. **分段字面量**：`HOME / 'Desktop' / 'x'`、`os.path.join(HOME, "Desktop/x")`、`NSHomeDirectory() + "/Desktop/x"` —— 任何「整条路径」正则都抓不到，必须单写规则。
2. **不含路径的位置描述**：「桌面 X 文件夹」「隔壁那个目录」。挪了位置它就失效，而正则永远抓不到。典型出现在受出口过滤限制的对外文案里（不能写绝对路径，于是只能描述位置）。
3. **人格知不知道架构变过**：字符串改完、文件里没旧路径了，不代表下次它在闲聊里说得出新位置。这类「常识」只能靠让它本人写一条事件记录（做法见主 SKILL.md 第 8 步），批量替换永远做不到。
