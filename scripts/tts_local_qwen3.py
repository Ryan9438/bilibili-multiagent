#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tts provider 壳：把 tts-lab 的 Qwen3-TTS 零样本克隆包成命令式 provider。
用法（Hermes 会这么调）：
  tts_local_qwen3.py --text-file {input_path} --out {output_path} --voice {voice}
voice 形如 "jp:line1" / "cn:rvc_demo1_24k" / "cn:seg/bv1f4rd_00"；不给就用默认。
参考文本一律从 tts-lab 的 manifest 里读，避免手抄错。

需要本机装好 Qwen3-TTS + MLX（Apple Silicon），并准备 tts-lab 的参考音频与 manifest：
  TTS_LAB_DIR   tts-lab 目录（含 ref/candidates.json、ref_cn/refs_web.json、.venv）
  TTS_MODEL_DIR 模型目录（如 Qwen3-TTS-1.7B-Base-8bit）
  TTS_DEFAULT_VOICE  默认音色 key
"""
import argparse
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

LAB = Path(os.environ.get("TTS_LAB_DIR", str(Path.home() / "tts-lab")))
PY = LAB / ".venv" / "bin" / "python"
MODEL = Path(os.environ.get("TTS_MODEL_DIR", str(Path.home() / "Models/tts/Qwen3-TTS-1.7B-Base-8bit")))
DEFAULT_VOICE = os.environ.get("TTS_DEFAULT_VOICE", "cn:demo_ref")


def load_refs():
    """-> {"jp:line1": {"path":..., "text":...}, "cn:...": {...}}"""
    out = {}
    p = LAB / "ref/candidates.json"
    if p.exists():
        for r in json.loads(p.read_text(encoding="utf-8")):
            out["jp:" + Path(r["file"]).stem] = {
                "path": LAB / "ref" / r["file"], "text": r["text"], "lang": "ja"}
    p = LAB / "ref_cn/refs_web.json"
    if p.exists():
        for r in json.loads(p.read_text(encoding="utf-8")):
            key = "cn:" + Path(r["file"]).stem
            out[key] = {"path": LAB / r["file"], "text": r["text"], "lang": "zh"}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text-file", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--voice", default=DEFAULT_VOICE)
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--lang", default="zh")
    a = ap.parse_args()

    text = Path(a.text_file).read_text(encoding="utf-8").strip()
    if not text:
        print("空文本", file=sys.stderr)
        return 2
    if not PY.exists():
        print("找不到 %s（先按 local-tts-voice-cloning 搭好 tts-lab）" % PY, file=sys.stderr)
        return 2

    refs = load_refs()
    ref = refs.get(a.voice) or refs.get(DEFAULT_VOICE)
    if ref is None:
        print("找不到参考音色: %s" % a.voice, file=sys.stderr)
        return 2
    if not ref["path"].exists():
        print("参考音频缺失: %s" % ref["path"], file=sys.stderr)
        return 2

    tmpdir = Path(tempfile.mkdtemp(prefix="hermes_tts_"))
    argv = [
        str(PY), "-m", "mlx_audio.tts.generate",
        "--model", str(MODEL),
        "--ref_audio", str(ref["path"]),
        "--ref_text", ref["text"],
        "--text", text,
        "--lang_code", a.lang,
        "--speed", str(a.speed),
        "--output_path", str(tmpdir),
        "--file_prefix", "out",
        "--audio_format", "wav",
    ]
    # 不经过 shell，参数列表直接 exec
    rc = os.spawnv(os.P_WAIT, str(PY), argv)
    if rc != 0:
        print("mlx_audio.tts.generate 退出码 %s" % rc, file=sys.stderr)
        shutil.rmtree(tmpdir, ignore_errors=True)
        return 3
    made = sorted(tmpdir.glob("out*.wav"))
    if not made:
        print("没有产出音频", file=sys.stderr)
        shutil.rmtree(tmpdir, ignore_errors=True)
        return 4
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(made[0]), str(out))
    shutil.rmtree(tmpdir, ignore_errors=True)
    print("ok voice=%s ref=%s -> %s" % (a.voice, ref["path"].name, out), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
