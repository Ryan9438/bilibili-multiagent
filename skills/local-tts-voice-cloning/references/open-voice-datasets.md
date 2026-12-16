# 开源语音语料库选型（给零样本克隆找参考音）

## 先说边界

**正式授权的中文语料里没有动漫/游戏角色配音**——角色音有版权，正规数据集全是朗读、播客、有声书这类中性声线。但 Hugging Face 上有大量**非官方提取包**（游戏语音逐条导出），圈内当角色语音库用：台词干声、无 BGM、一个角色几百到两万条，正好是零样本克隆最理想的参考音。本地自用可以，把克隆出的音色发布出去不行（见文末许可一节）。

## 角色语音包（非官方提取，本地自用）

| 库 | 内容 | 地址 |
|---|---|---|
| **Genshin Voice**（原神） | 65.4 万条，中/英/日/韩四种配音，**按角色打包** | huggingface.co/datasets/simon3000/genshin-voice ｜ 镜像同路径 `hf-mirror.com/...` ｜ modelscope.cn/datasets/simono/genshin-voice |
| **StarRail Voice**（崩坏：星穹铁道） | 40.3 万条，同四语 | huggingface.co/datasets/simon3000/starrail-voice |
| **Zenless Voice**（绝区零） | 同系列，体量较小 | huggingface.co/datasets/simon3000/zenless-voice |

- 逐角色 ZIP 索引在各仓库的 `speaker-archives/README.md`，按 `Chinese/` `English(US)/` `Japanese/` `Korean/` 分目录，再按条数分 `1-10` / `11-500` / `501-plus`。**说中文必须走 `Chinese/`**。
- 实测体积（HEAD 读 `Content-Length`）：原神中文共 3,381 个 ZIP / 16.2 万条；小角色 49 条 ≈ 19.9 MB，派蒙 24,599 条 ≈ 7.7 GB。挑角色前先看条数估体积。
- 一条就是一句台词，天然是 3–15 秒干声，命中最理想的参考音区间；缺点是语气偏单句，长起伏要自己拼。
- 版权归发行方；本地研究/自用可以，**公开发布音色模型或商用不行**。
- 他要的是「中文动漫感」时，这批就是正解：正式授权语料里根本没有角色配音，别为了「那不算动漫」先去纠正他。要日漫原声才看 `cross-lingual-cloning.md` 的两步法。

## 角色语音包：下载与切片实操

**下载**（本机 hf.co 直连长时间无响应，走镜像；ModelScope 有同名数据集）

```bash
# hf-mirror：与 HF 同路径
curl -L -o X.zip "https://hf-mirror.com/datasets/simon3000/genshin-voice/resolve/main/speaker-archives/Chinese/11-500/<Name>.zip"
# ModelScope：走仓库文件下载 API（国内可用）
curl -L -o X.zip "https://modelscope.cn/api/v1/datasets/simono/genshin-voice/repo?Revision=master&FilePath=speaker-archives/Chinese/11-500/<Name>.zip"
```

- 两条路实测都约 0.3 MB/s，差不多慢，而且**并发不提速**（总带宽共享）：按总字节估时间，每 MB ≈ 3.3 s，所以**按条数挑包**（`11-500` 里 40–90 条 ≈ 12–30 MB），一批 6 个包 ≈ 100 MB ≈ 10 分钟。
- `--max-time` 到期会静默截断，下完必验：`unzip -tqq X.zip`；不过就 `curl -C -` 续传。
- `501-plus` 是主角，条数几百到两万（派蒙中文包 7.7 GB）：除非就只要那一个嗓子，否则别碰。

**包内结构（能省掉一整步）**

每个 `xxx.wav` 旁边有同名 `xxx.json`，带 `transcription` / `speaker` / `language` / `inGameFilename`；音频 48 kHz 单声道 PCM。
→ **参考文本直接读 json，不用跑 whisper 转写**——零样本克隆最容易错的那一环（参考文本与音频对不上）被消掉了。

**挑片段的阈值（实测好用）**

| 项 | 门槛 | 理由 |
|---|---|---|
| 时长 | 3.5–11 s | 再短学不到音色，再长对不齐 |
| RMS | 0.02–0.2（满刻度 1.0） | 太低是气声/远景，太高是喊台词 |
| 峰值 | 0.4–0.995 | 过 0.995 已削波，削波会被当成音色学走 |
| 转写长度 | 10–50 字 | 太短没语调信息，太长是长段独白 |

扫描用 `wave` + `audioop.rms/audioop.max`（C 实现，265 条几秒扫完）。**用系统 `python3`（3.9）跑**，别用 `execute_code` 的内核——那边的解释器没有 `audioop`。

**登记成可用的 voice**

```python
# refs_web.json 追加一条，wav 复制进 ref_cn/cand/
{"file": "ref_cn/cand/c1.wav", "text": "<json 里的 transcription>"}
# voice 键 = "cn:" + 文件名 stem → cn:c1（目录不进键）
```


## 中文

| 库 | 规模 | 许可 | 适用点 |
|---|---|---|---|
| **Emilia**（amphion/Emilia-Dataset）zh 子集 | 中文 50.3k 小时（主集 101.7k 全 6 语） | 主集 **CC BY-NC 4.0**；Emilia-YODAS 子集 CC BY 4.0（几乎全英文） | 已从视频/播客切成 **5–10 秒片段 + 转写**，拿来直接当参考音最省事；口语化、有情绪 |
| **AISHELL-3**（openslr SLR93） | 85 h / 218 人 / 44.1 kHz | **Apache 2.0**（这批里最松） | 录音棚高保真，性别/年龄/口音有标注，多说话人 TTS 语料最干净 |
| **WenetSpeech** | 10,005 h 高置信（总 22.4k） | CC BY 4.0，**需 Google Form 申请，官方写明非商用** | 分域标注：戏剧 4.3k、阅读 1.1k、访谈 938 h，「想找有起伏的年轻女声」最好淘 |
| **KeSpeech** | 1,542 h / 27,237 人 / 16 kHz | 自定义，**仅学术非商用** | 标准普通话 + 8 种官话方言 |
| **MagicData Mandarin Read Speech**（SLR68） | 755 h / 1,080 人 | CC BY-**NC-ND** 4.0 | **ND 那条意味着不许改作**，拿去当训练语料有争议，试听自用还行 |
| **Mozilla Common Voice** | 全语种 4.2 万 h（中文占比小） | **CC0**（最自由） | 志愿者朗读、音质参差，胜在完全无约束 |

## 英文 / 多语种（想要少女感时反而更好挑）

- **VCTK**（CSTR）：44 h、110 人、48 kHz 录音棚，CC BY 4.0
- **LibriTTS-R**（SLR141）：585 h、2,456 人、24 kHz 且做过修复降噪，CC BY 4.0
- **Hi-Fi TTS**：292 h、10 人（每人 17 h+），CC BY 4.0——适合做「长样本精细克隆」
- 跨语种克隆用它们会带口音，音色本身仍可用

## 总索引

- `openslr.org`（按语言筛；AISHELL-3 = SLR93、LibriTTS-R = SLR141、MagicData = SLR68）
- Hugging Face `datasets` 搜 `Emilia` / `wenetspeech` / `AISHELL-3`；国内不通 HF 时 Emilia 可从 OpenDataLab 拿（但那里没有 YODAS 子集）

## 挑选标准（零样本克隆的硬门槛）

- **3–10 秒，最佳 6–8 秒**；超过 15 秒模型对不齐音素，效果反而变差
- **绝对干声**：无混响、无 BGM、无第二个人声——混响会被当成音色学进去
- 一句话里要有起伏，别用平铺直叙的播报腔
- WAV 优先、单声道、16 kHz 以上

## 许可的坑

- **标签与下载条款经常不一致**：Emilia 的 HF 数据集卡标 CC BY 4.0，正文与 README 却写主集 CC BY-NC 4.0；GigaSpeech 卡标 Apache 2.0 而接受条款限非商用研究。**以点开下载时接受的那份条款为准**，不是以标签为准。
- 只在本机跑给自己听，非商用许可都够用；一旦要发布/商用，ND（不许改作）与 NC 两条必须重看。
- 语料方通常不持有音频版权（版权在原视频/播客作者），条款里会写这一点——对外发布用克隆出的音色本身另有风险，别默认「开源=随便用」。
