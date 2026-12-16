# 跨语种音色克隆：日配音色 → 说中文

## 结论先说

有两条路，效果差一个档：

- **A｜一步跨语种**：日语参考音 + 中文文本直接合成。本质是「日本人学中文」，发音、语调、语气全被源语言的音素习惯拉偏。本机 Qwen3-TTS 上实测过，主人当场判「地狱」。换更强的模型也只是把口音从重变轻。
- **B｜两步法（推荐）**：① 把台词译成中文 → 用**中文母语**音色合成一段干净中文干声；② 用音色转换把干声换成角色嗓子。第二步只改音色、不改发音，所以没有「外国人学中文」那条根上的毛病。

这是圈内做「日语角色 → 中文配音」的标准流水线。

## 路线 A 的工具

| 工具 | 说明 | 地址 |
|---|---|---|
| **GPT-SoVITS** | 中日英韩跨语种口碑最好的一个，5 秒参考音；**真身在 `bilibili/GPT-SoVITS`**（旧 `RVC-Boss/` 已不是主仓库） | https://github.com/bilibili/GPT-SoVITS |
| **CosyVoice 2** | 原生 `cross_lingual` 模式，比 Qwen3-TTS 成熟 | https://github.com/FunAudioLLM/CosyVoice |
| **SeamlessM4T v2**（Meta） | 真·语音翻译 s2st：日语音频进、中文语音出且保留音色；音质一般、模型大 | https://github.com/facebookresearch/seamless_communication |

## 路线 B 的工具

| 工具 | 说明 | 地址 |
|---|---|---|
| **Seed-VC** | 零样本音色转换，1–30 秒参考音、不用训练；**官方支持 Mac M 系列**（`requirements-mac.txt`） | https://github.com/Plachtaa/seed-vc |
| **RVC**（MIT） | 效果上限最高，但要训角色模型（分钟级素材）；「AI 翻唱」那套 | https://github.com/RVC-Project/Retrieval-based-Voice-Conversion-WebUI |
| **w-okada/voice-changer** | RVC 的实时外壳 | https://github.com/w-okada/voice-changer |

选型：**先 Seed-VC**（零样本，装一次之后每个角色只需一段十几秒参考音）；素材够多、要求更高再上 RVC 训练。

## 选型的坑

- **别在 16 GB 机器上碰 mlx 版 ZONOS2**：`mlx-community/Zyphra-ZONOS2` 是 BF16 四个分片、每片 4.8 GB，**合计约 19.3 GB**，加载必 swap。`mlx_audio` 里虽然有这个目录，不代表这台机器跑得动。
- **装之前先看 mlx_audio 已装了什么**：`.venv/lib/python3.12/site-packages/mlx_audio/tts/models/` 下已有 zonos2 / voxcpm2 / higgs_audio_v3 / fish_drama3 / indextts / kokoro 等一大批，先查再决定要不要引入新框架；拷 git 之前先读它们的 README 看有没有 `ref_audio` 参数。
- **新框架的体积要提前算**：Seed-VC 那条路要装 torch 全家桶（约 2–3 GB）再加模型权重；GPT-SoVITS 更重。给主人报成本时按量级说，别说「很小」。
- **先确认有没有官方中配**：不少热门日漫有中文配音，或 B 站有质量好的中配二创，「真中文 + 真音色」比任何转换都保真。先问这一条，再谈装工具。

## 参考音的要求

同 `references/open-voice-datasets.md` 的门槛：3–15 秒（最佳 6–8 秒）、绝对干声、无 BGM、无第二人声。音色转换对参考音比 TTS 更敏感——带混响会被当成音色学走。

## 验收方式

同一句中文、同一段参考：两条路线各合一条，发给主人听对照。**不要用相似度指标替他下结论**（见 SKILL.md 的 Pitfalls）。
