#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从角色语音包里挑可直接当零样本参考音的片段（鲸鱼的小钳子，咿呀）。

用法（必须用系统 python3 3.9，execute_code 的内核没有 audioop）：
  python3 pick_segments.py <目录> [<目录> ...] [--top N] [--copy 目标目录]

每个目录 = 一个说话人（zip 解压后的样子：xxx.wav + 同名 xxx.json）。
阈值固定为实测好用的那套，要改就改文件顶部常量。
会顺带读出 json 里的 transcription——参考文本直接用，不用跑 whisper。
"""
import argparse
import audioop
import json
import os
import shutil
import sys
import wave
from pathlib import Path

MIN_DUR, MAX_DUR = 3.5, 11.0      # 秒：再短学不到音色，再长对不齐
MIN_RMS, MAX_RMS = 0.02, 0.20     # 满刻度 1.0：太低是气声，太高是喊台词
MIN_PEAK, MAX_PEAK = 0.40, 0.995  # 过 0.995 已削波，会被当成音色学走
MIN_CHARS, MAX_CHARS = 10, 50     # 转写长度：太短没语调信息，太长是独白


def _inside(base: Path, name: str) -> Path:
    """只允许 base 目录下的普通文件名（拒绝路径分隔符与 ..）。"""
    if not name or name in (".", "..") or "/" in name or "\\" in name:
        raise ValueError("bad file name")
    p = (base / name).resolve()
    if p.parent != base.resolve():
        raise ValueError("path escapes base")
    return p


def scan(d):
    rows = []
    base = Path(d).resolve()
    for f in sorted(os.listdir(base)):
        if not f.endswith(".wav"):
            continue
        wavp = _inside(base, f)
        try:
            with wave.open(str(wavp), "rb") as w:
                n, sr = w.getnframes(), w.getframerate()
                data = w.readframes(n)
        except Exception:
            continue
        dur = n / float(sr)
        if not (MIN_DUR <= dur <= MAX_DUR):
            continue
        rms = audioop.rms(data, 2) / 32768.0
        peak = audioop.max(data, 2) / 32768.0
        if not (MIN_RMS <= rms <= MAX_RMS and MIN_PEAK <= peak <= MAX_PEAK):
            continue
        text = ""
        try:
            meta = _inside(base, f[:-4] + ".json")
            if meta.exists():
                text = json.loads(meta.read_text(encoding="utf-8")).get("transcription", "")
        except Exception:
            pass
        if not (MIN_CHARS <= len(text) <= MAX_CHARS):
            continue
        rows.append((str(base), f, dur, rms, peak, text))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dirs", nargs="+")
    ap.add_argument("--top", type=int, default=8, help="每个说话人最多打印多少条")
    ap.add_argument("--copy", help="把选中的第一列复制到这个目录，文件名用 nn_原stem.wav")
    a = ap.parse_args()

    total = 0
    picked = []
    for d in a.dirs:
        if not os.path.isdir(d):
            print("跳过（不是目录）:", d, file=sys.stderr)
            continue
        rows = sorted(scan(d), key=lambda r: -r[2])
        print("==== %s: %d 条合格" % (os.path.basename(d.rstrip("/")), len(rows)))
        for _, f, dur, rms, peak, text in rows[: a.top]:
            print("  %-24s %5.2fs rms=%.3f pk=%.3f | %s" % (f, dur, rms, peak, text))
        total += len(rows)
        if a.copy and rows:
            picked.append((os.path.basename(d.rstrip("/")), rows[0]))

    print("---- 合计 %d 条合格" % total)

    if a.copy:
        dst = Path(a.copy).expanduser()
        if ".." in dst.parts:
            sys.exit("--copy 不允许包含 ..")
        dst.mkdir(parents=True, exist_ok=True)
        for i, (spk, (d, f, *_)) in enumerate(picked, 1):
            src = _inside(Path(d), f)
            out = _inside(dst, "%02d_%s" % (i, f))
            shutil.copy2(src, out)
            print("复制:", spk, "->", out)


if __name__ == "__main__":
    main()
