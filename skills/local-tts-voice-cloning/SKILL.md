---
name: local-tts-voice-cloning
description: "Use when 本地文字转语音/零样本音色克隆：起工作台、选参考、验听、发音频。"
version: 1.0.0
author: Hermes Agent (小鲸鱼)
license: MIT
platforms: [macos]
metadata:
  hermes:
    tags: [tts, voice-cloning, audio, mlx, qwen3-tts]
    category: media
    related_skills: [songsee, bilibili-automation]
---

# 本地 TTS / 音色克隆（Qwen3-TTS + MLX）

本机唯一一套真的能跑的中文/日文 TTS 是主人的「诗歌剧音色工作台」：Qwen3-TTS 1.7B 的 MLX 8bit 量化版，零样本克隆（给一段参考音频 + 它的文字，就能用那个音色说话），带一个只监听本地的前端。

## When to Use

- 主人问「之前下的文字转音频模型还在吗」「用的哪个声音」。
- 要合成一条语音试听、给视频配音、验证某个音色像不像。
- 要判断「这条合成音频是用哪条参考克隆的」。

## 位置与启动

```
~/Documents/Qoder/2026-11-06/038bb542/tts-lab/     # 项目根（Qoder 的按日期工作目录，路径里的日期是它的一部分）
  models/Qwen3-TTS-1.7B-Base-8bit/   # 主权重 ~2.42 GB + speech_tokenizer ~651 MB（**2026-11-28 起真身已挪到 `~/Models/tts/`，这里只剩符号链接**）
  models/whisper-large-v3-turbo/     # ~1.5 GB，做合成后的 ASR 自检（CER）（同样已挪到 `~/Models/tts/`）
  ref/line1-8.mp3                    # 日配原声参考（赛马娘「待兼诗歌剧」官方台词，抓自 biligame patchwiki）
  ref_cn/refs_web.json               # 中文 AI 配音参考清单（B 站切片 + 一条 RVC「我是诗歌剧」演示）
  out/web/*.wav                      # 网页合成的产物，文件名 = 秒级时间戳
  web/index.html                     # 前端（FastAPI 内联渲染）
  app.py                             # /api/status /api/refs /api/synth
  .venv/                             # mlx-audio 0.6.4 + mlx 0.32.4
```

启动：`cd` 到项目根执行 `./serve.sh` → 打开 `http://127.0.0.1:8765/`。脚本自己查 8765 端口，已在跑就只提示 pid，不会起重。

首页响应慢不是坏了：`app.py` 在后台线程里加载模型，`/api/status` 先回 `ready:false`，页面每 1.5 s 轮询。

## 选参考音色的硬规则

1. **说中文就选「中文 AI 配音」组，说日语选「日配原声」组。** 前端每组标题上写着这条；跨组用会带重口音。
2. **默认选中项是代码行为，不是随机的**：`web/index.html` 里 `let lang='japanese'`，加载后 `pickRefFor(lang)` 取该组**第一条**。所以没动过页面时，用的就是 `ref/line1.mp3`；切到中文则是 `ref_cn/seg/bv1f4rd_00.wav`（中文组第一条）。
3. **合成不落参考文件名元数据**：`/api/synth` 的返回里只有 `ref_group`（组名），没有具体文件。事后想确证「这条是哪个音色」只能靠在场的操作记忆或下面的声学比对，别把推断说成事实。
4. **说中文优先中文参考**：日语参考说中文能出声，但音色会漂、口音重，主人一听就是「不像」。要判断像不像，就用两种参考各合一条 A/B 对照发给他挑，别用统计量替他下结论。
5. **当前默认音色是 `cn:rvc_demo1_24k`**（中文组那条 RVC「我是诗歌剧」演示）：主人 2026-11-28 A/B 听完选了它，理由是「日语音频样本转中文简直是地狱」。这只是一个 config 键，不是硬编码——主人要换角色，改 `tts.providers.local-tts.voice` 即可；新角色的样本要先进 `ref_cn/refs_web.json`（或 `ref/candidates.json`）才会有 id 可用。

## 参考音从哪儿来（换音色时）

主人说「想换个更喜欢的声音」时，不要凭空推荐。选型表、许可差异与挑选标准在 `references/open-voice-datasets.md`（含 Emilia / AISHELL-3 / WenetSpeech / KeSpeech / MagicData / Common Voice / VCTK / LibriTTS-R、角色语音包的非官方提取清单，以及「3–10 秒、最佳 6–8 秒、绝对干声」这套零样本克隆的硬门槛）。

- **他要的是「中文动漫感」，真正可用的就是国配游戏语音包**（原神 / 星穹铁道 / 绝区零）：正式授权的语料里没有角色配音，所以别为了「那不算动漫」先去纠正他，直接拿这批包挑给他听。他要日漫原声，才走 `references/cross-lingual-cloning.md` 的两步法。
- **给完网址就顺势报「我先挑几个你听」**：他要的是网址加样本，不是一份要他研究的目录。清单发完立刻接一句「要我直接挑几个合出来吗」——实测他会直接答应，比自己翻半天数据集省事。
- **他喜欢的是日配、要的却是中文**：不要拿日语参考音硬合中文——本机实测就是「日本人学中文」，Qwen3-TTS 上主人直接判「地狱」。走两步法：先把台词译成中文、用中文母语音色合成干声，再做音色转换换成角色嗓子。工具、Mac 支持与体积见 `references/cross-lingual-cloning.md`。

- 挑好了就落盘：新 wav 放 `ref_cn/`（或 `ref/`），登记进 `refs_web.json` / `ref/candidates.json`（壳脚本只读这两份 JSON），再把 `tts.providers.local-tts.voice` 指过去——**不用重装、不改代码**。
- 报许可时以**下载时接受的那份条款**为准，不信数据集卡上的标签（两者经常不一致）。

## 换音色的交付：盲听候选

主人说「帮我随便找几个候选我听听」时，不要再给清单让他自己研究——直接把候选做出来。

1. **一批 4–6 个，全部用同一句台词**（20–30 字、带一点起伏）。同一句才只比音色，也方便和当前默认嗓音直接对照。
   他要是说明「我们一共 6 姐妹、肯定要筛掉一些」，那就是要**分配**而不是挑选：直接做到 12–16 个，分几组拉开区分度（童声 / 少女 / 御姐各留几个），并且**边下边合成**——已下齐的角色先出候选给他听，别等整批包下完再一起给。
2. **只报编号（c1…c6）＋气质粗判**（偏高/偏低、语速、有没有笑意），**绝不报来源角色与作品**——他明确要求过「不用告知我音频的来源角色」，报了盲听就废了。气质靠声线设定与台词推，别声称「我听过了」。
3. 每个候选报真实合成时长（`ffmpeg -i` 读 Duration），wav 另存一份到 `~/Desktop/Hermes/tts候选/`，他常反复听。
4. 挑完只问「几号」，再把 `tts.providers.local-tts.voice` 改成对应 `cn:cN`；改配置仍等他点头。
5. 批次成本先估：本机下行约 0.3 MB/s，6 个候选 ≈ 5–6 个角色包 ≈ 100 MB ≈ 10 分钟。所以优先 40–90 条的小包，curl 并行下。

## 合成（API 方式，比点页面稳）

```bash
curl -s -X POST http://127.0.0.1:8765/api/synth \
  -H 'Content-Type: application/json' \
  -d '{"text":"要合成的文本","ref":"ref_cn/seg/bv1f4rd_00.wav","lang":"chinese","check":true}' | python3 -m json.tool
```

- `ref` 用 `/api/refs` 返回的 `file` 字段原值（中文组形如 `ref_cn/...`，日配组形如 `ref/lineN.mp3`）。
- `lang` 取 `chinese` / `japanese` / `auto`；`check:true` 会顺带跑 whisper 算 CER（同音字也计入，是上限估计）。
- 返回里有 `id`/`url`/`duration`/`peak`/`gen_seconds`/`ref_group`；文件落 `out/web/<id>.wav`。
- 命令行单跑（不经网页）：`./synth.sh <参考音频> <参考对应台词> <文本> <zh|ja> <输出名>`。

## 挂进 Hermes 当 TTS provider（做完这一步就能直接 `text_to_speech`）

壳脚本 `~/.hermes/scripts/tts_local_qwen3.py`：吃 `--text-file {input_path} --out {output_path} --voice jp:line1`，参考文本从 `ref/candidates.json` 与 `ref_cn/refs_web.json` 现读（不手抄，避免台词对不上导致音色跑偏）；`voice` 形如 `jp:line1` / `cn:rvc_demo1_24k` / `cn:seg/bv1f4rd_00`。单跑一条 6.7 s 音频约 10 s。

三条配置（**第二条必须 `--force`**，理由见 Pitfalls）：

```bash
hermes config set tts.provider local-tts
hermes config set tts.providers.local-tts '{"type":"command","command":"~/.hermes/scripts/tts_local_qwen3.py --text-file {input_path} --out {output_path} --voice {voice}","output_format":"wav","voice":"cn:rvc_demo1_24k","timeout":600}' --force
hermes config set tts.streaming.min_len 6
```

之后 `text_to_speech`（deferred 工具：先 `tool_describe`，再 `tool_call`）就走本地模型，返回里 `provider` 是 `local-tts`、`media_tag` 直接是可用的 `MEDIA:` 路径，不必自己拼。

**配置是 per-profile 的，不会外溢**：`tts:` 段只写进当前 profile 的 `config.yaml`，其余五个 profile 一条都没有（核查：`for p in glm kimi qwen mimo minimax; do grep -c '^tts:' ~/.hermes/profiles/$p/config.yaml; done`）。所以「姐姐们能不能用自己的声音」要一份份接，先问主人要不要。

### 一人一个嗓子：分发给多个 profile

主人点名分配（「C2 给 GLM、C5 给 Mimo……」）时，每个 profile 写同一份 command、只换 `voice`：

```bash
for p in glm mimo qwen kimi minimax; do
  hermes -p $p config set tts.provider local-tts
  hermes -p $p config set --force tts.providers.local-tts \
    "{\"type\":\"command\",\"command\":\"~/.hermes/scripts/tts_local_qwen3.py --text-file {input_path} --out {output_path} --voice {voice}\",\"output_format\":\"wav\",\"voice\":\"cn:$p\",\"timeout\":600}"
  hermes -p $p config set tts.streaming.min_len 6
done
```

- **参考音按归属重命名，别沿用候选的 cN**：存 `~/Models/tts/refs/<profile>.wav`，voice 就是 `cn:<profile>`。壳脚本的键 = `"cn:" + Path(file).stem`，两条不同路径但同 stem 的文件在 `load_refs()` 里互相覆盖——c2 给了 GLM 还叫 `c2.wav` 的话，两边会抢同一个键。
- **参考音放家目录，不放 Qoder 工作区**：manifest 的 `file` 字段可以直接写绝对路径（壳脚本 `LAB / file` 遇绝对路径会整体替换），所以 `~/Models/tts/refs/glm.wav` 比 `ref_cn/cand/c2.wav` 耐活——工作区按日期堆、可能被清。
- **只写配置不验证等于没做**：挑一个 profile 端到端真跑（`hermes -p glm chat -q "请调用 text_to_speech，把这句话合成到 /tmp/x.wav：…"`），再 `ls -l` 看文件真出来、`ffmpeg -i` 看采样率格式；其余 profile 用壳脚本命令行各合一条即可（命令串完全一样，一处通了其余自然是语法正确的）。
- **改完通知本人，并 grep 她的 MEMORY.md**：`hermes -p <name> -z "…音色已挂好…请一句话记进 MEMORY"`，然后 `grep -o 'local-tts' ~/.hermes/profiles/$p/memories/MEMORY.md` 逐份确认。她的「记好啦」是自述，不是证据。

**验听就复现同一段话**：主人说「再合成一遍我听听」时，开头几句用上次 A/B 时同一段文字，他才能直接比「是不是还是那个嗓子」；再用 ffmpeg 报一条真实时长/采样率（`~/.hermes/tools/ffmpeg-9.0.1-darwin-arm64/ffmpeg -i x.wav 2>&1 | grep -E 'Duration|Stream'`），别只发 `MEDIA:` 就完事。

## 判断「这条音频像哪条参考」

MFCC 统计量 + 基频中位数的粗比对，脚本 `scripts/voice_match.py`：

```bash
.venv/bin/python scripts/voice_match.py --sample out/web/<某条>.wav
```

只能当**排序/佐证**，不能当铁证：内容与录音环境对 MFCC 干扰很大，相似度常挤在同一区间（实测 0.77–0.91）。真正有判别力的是基频落在哪一组（本机日配参考 239–308 Hz、中文组 314–350 Hz），再叠加「页面默认选谁」才算证据链。

## 把音频交给主人

微信通道能直接发文件：回复里写 `MEDIA:/绝对路径/xxx.wav` 即可，以**文件附件**送达，手机点开能播。它不是绿色语音条——微信适配器里只有 `.silk` 才走原生语音气泡，且那条路未证实可用，音频一律按 `MEDIA_FILE` 上传。先确认文件别太大（几百 KB 的 3–10 s 片段最稳）。

## 内存占用（实测，16 GB 机器）

| 形态 | RSS |
|---|---|
| 进程刚起、未加载 | 18 MB |
| 加载完模型、静置 | ~3,030 MB |
| 合成瞬间峰值 | ~3,170 MB |

- 量级≈权重文件本身（2.9 GB），8-bit 量化不会额外膨胀；MLX 走统一内存，Metal 借用的 wired 部分也算在进程内。
- **`/usr/bin/time -l` 的 `maximum resident set size` 会报 1.05 GB，偏小**（统计口径不含 Metal wired 映射）。给主人报数字用 `ps -o rss= -p <pid>` 采样，别拿 time -l 的信。
- 内存紧的机器上，**按需起进程、说完即退**比常驻 `serve.sh` 划算（常驻白占 3 GB）；要省掉那 8–10 秒加载，做「空闲自动卸载」而不是长期常驻。
- 一次 9 秒合成会把系统 swap used 推高约 1.5 GB（实测），swap 本来就紧时先看一眼再决定要不要跑。

## Pitfalls

- **权重别留在 Qoder 工作区**：`~/Documents/Qoder/<日期>/<hash>/` 是会按日期堆积、可能被清理的工作目录，把 3–4 GB 权重放里面等于赌它别被清。真身在 `~/Models/tts/`（家目录级、六个 profile 都读得到），项目 `models/` 里是两个绝对路径符号链接，所以 `app.py` / `synth.sh` 里那些相对路径 `models/...` 一字不用改。同卷 `mv` 目录会报 `Resource deadlock avoided`（EDEADLK），改用 `ditto` 复制 + 删源 + `ln -s`，复制完先 `md5 -q` 对三个 `*.safetensors` 再删。
- **`~/.cache/huggingface/hub/models--mlx-community--Qwen3-TTS-...` 是空壳**（只有 `refs/`，4 KB），当初下载留下的痕迹。真权重在项目 `models/` 里，别看到缓存就下「没有模型」的结论。判据是 `du -sh` 与 `ls models/`。
- **`out/asr_web.json` 只保存最近一次 ASR 结果**，不含参考音色、会被下一次覆盖；别拿它当生成日志。
- 项目里的 `ref_cn/raw/`、`ref_cn/seg/`、`klrvc_*.wav`、`rvc_demo*.wav` 是当时选参考的中间产物，`refs_web.json` 才是生效清单（`app.py` 只读它）。
- **页面上的历史列表只显示组名与 CER**，不显示参考文件名——想要可追溯就在合成时自己记一条笔记，或改用 API 并保存返回 JSON。
- 服务日志是 `uvicorn --log-level warning`，不记请求；排查「谁在什么时候合成了什么」只能靠文件 mtime 与 `out/asr_web.json`。
- **`hermes config set tts.providers.<name> …` 会被配置 schema 判成 `not a recognized config key` 并整条不写**（它只会提示 `providers.<name>`，看着像成功）。必须加 `--force`，写完 `grep -n -A14 '^tts:' ~/.hermes/config.yaml` 回读，确认 `providers:` 是嵌在 `tts:` 下的两层缩进，而不是跑到顶层。
- **别用声学统计量断言参考音色。** MFCC 相似度会挤在 0.77–0.91、F0 也被内容带偏，据此报「用的是 line1」，主人一听就是「不像」。统计量只能排序；定音色靠合成 A/B 对照让他听。
- **给主人数据集/工具网址前先验活**：仓库会搬家（GPT-SoVITS 真身已从 `RVC-Boss/` 迁到 `bilibili/GPT-SoVITS`），数据集会 gated（Emilia 主集要登录）。判活 `curl -s -o /dev/null -w '%{http_code}' <url>`；GitHub 项目再查 `api.github.com/repos/<owner>/<repo>` 的 star 与 `pushed_at`；压缩包用 `curl -sIL` 读 `Content-Length` 报真实体积，别凭印象报价。拉 Hugging Face 资源走 `hf-mirror.com` 同路径（直连在本机长时间无响应），国内还可换 ModelScope 同名镜像。

- **壳脚本的 `voice` 只认两份 manifest 的键**：`ref/candidates.json`（`jp:*`）与 `ref_cn/refs_web.json`（`cn:*`），键 = 前缀 + `Path(file).stem`，**目录不进键**（`ref_cn/cand/c1.wav` → `cn:c1`）。加新参考音必须「复制 wav 进 `ref_cn/` + 往 json 追加 `{file, text}`」；拿绝对路径当 `voice` 会静默落回默认 `jp:line1`，听到音色不对才发现。
- **`curl --max-time` 截断的 zip 看着和完整的一样**：下完先 `unzip -tqq X.zip`，不过就 `curl -C -` 续传；体积比预期小不等于下载失败，先验完整性再重下。
- **多路 curl 并行不会提速**：本机总下行约 0.3 MB/s，hf-mirror 与 ModelScope 单条也一样慢，8 个并行仍是 ~0.3 MB/s 共享。按总字节估时间（每 MB ≈ 3.3 s），别按「并行就快」排期。
- **别人起的下载别碰**：共享 scratch 目录里出现不是自己发起的包（别的会话/主人自己在下），只读不删不改名，收尾时一句话报给主人；整目录 `rm -rf *.zip` 会把别人的活一起清掉。
- **筛完就清包**：候选定下来后删掉 ZIP 与解压目录（一批 20 多个包 ≈ 2 GB），只留 `~/Models/tts/refs/`、`ref_cn/cand/` 与桌面试听副本——权重和参考音要留，原始包没必要。

## Scripts

- `scripts/voice_match.py` — 用 MFCC 均值/标准差 + F0 中位数给「这条样本最像哪条参考」排序（只读，不改任何文件）。
- `scripts/pick_segments.py` — 扫一个（或多个）角色语音目录，按「3.5–11 s / RMS 0.02–0.2 / 峰值 0.4–0.995 / 转写 10–50 字」筛出可直接当参考的片段，顺带打印同名 json 里的 `transcription`（省掉 whisper 转写）。务必用系统 `python3`（3.9）跑，`execute_code` 的内核没有 `audioop`。
- `~/.hermes/scripts/tts_local_qwen3.py`（全局路径，不随 skill 安装）— Hermes command provider 的壳：吃 `{input_path}` / `{output_path}` / `{voice}`，调 tts-lab 的 venv 出 wav。
