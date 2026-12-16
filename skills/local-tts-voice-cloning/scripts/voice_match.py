#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""粗声纹比对：给定一条合成音频，按 MFCC 统计量 + F0 给参考音色排序。

只读。用项目自带的 .venv 跑（需要 numpy/scipy）：
    .venv/bin/python scripts/voice_match.py --sample out/web/xxx.wav

局限：内容与录音环境会污染 MFCC，分数常挤在 0.77-0.91；有判别力的是
F0 落在哪一组，而不是第一名本身。别把排序当铁证。
"""
import argparse
import json
import os
import re
import tempfile
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.fftpack import dct

SR = 16000


def load16k(p: Path) -> np.ndarray:
    stem = re.sub(r"[^A-Za-z0-9_-]", "_", p.stem)[:40] or "sample"
    tmp = Path(tempfile.gettempdir()) / (stem + "_16k.wav")
    argv = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(p),
            "-ac", "1", "-ar", str(SR), str(tmp)]
    os.spawnvp(os.P_WAIT, "ffmpeg", argv)
    _, x = wavfile.read(tmp)
    x = x.astype(np.float32)
    if x.ndim > 1:
        x = x.mean(axis=1)
    return x / (np.abs(x).max() + 1e-9)


def mfcc_stats(x, n_mfcc=13, n_mels=26, frame=400, hop=160):
    if len(x) < frame * 2:
        return None
    pre = np.append(x[0], x[1:] - 0.97 * x[:-1])
    n = 1 + (len(pre) - frame) // hop
    idx = np.arange(frame)[None, :] + hop * np.arange(n)[:, None]
    spec = np.abs(np.fft.rfft(pre[idx] * np.hamming(frame)[None, :], 512)) ** 2

    def hz2mel(f):
        return 2595 * np.log10(1 + f / 700)

    def mel2hz(m):
        return 700 * (10 ** (m / 2595) - 1)

    pts = mel2hz(np.linspace(hz2mel(0), hz2mel(SR / 2), n_mels + 2))
    bins = np.floor((512 + 1) * pts / SR).astype(int)
    mel = np.zeros((n_mels, 257))
    for i in range(n_mels):
        l, c, r = bins[i], max(bins[i + 1], bins[i] + 1), max(bins[i + 2], bins[i + 1] + 1)
        for k in range(l, c):
            mel[i, k] = (k - l) / (c - l)
        for k in range(c, r):
            mel[i, k] = (r - k) / (r - c)
    fbank = np.log(spec @ mel.T + 1e-9)
    m = dct(fbank, type=2, axis=1, norm="ortho")[:, 1:n_mfcc + 1]
    e = fbank.sum(1)
    keep = e > np.percentile(e, 30)          # 丢掉静音帧
    m = m[keep] if keep.sum() > 5 else m
    return np.concatenate([m.mean(0), m.std(0)])


def f0_median(x):
    frame, hop = 640, 320
    n = 1 + (len(x) - frame) // hop
    vals = []
    for i in range(n):
        s = x[i * hop:i * hop + frame]
        if np.abs(s).max() < 0.05:
            continue
        s = s - s.mean()
        ac = np.correlate(s, s, "full")[frame - 1:]
        lo, hi = int(SR / 400), int(SR / 70)
        if hi >= len(ac):
            continue
        seg = ac[lo:hi]
        if not len(seg) or seg.max() <= 0:
            continue
        vals.append(SR / (lo + int(np.argmax(seg))))
    return float(np.median(vals)) if vals else 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", required=True, help="待判断的 wav")
    ap.add_argument("--root", default=None, help="项目根，默认按本脚本位置推（..）")
    a = ap.parse_args()

    root = Path(a.root) if a.root else Path(__file__).resolve().parents[1]
    sample = Path(a.sample).expanduser()
    if not sample.is_absolute():
        sample = root / sample
    if ".." in sample.parts:
        raise SystemExit("--sample 不允许包含 ..")

    refs = []
    cn = root / "ref_cn/refs_web.json"
    if cn.exists():
        refs += [("中文/" + r["file"], root / r["file"])
                 for r in json.loads(cn.read_text(encoding="utf-8"))]
    jp = root / "ref/candidates.json"
    if jp.exists():
        refs += [("日配/" + r["file"], root / "ref" / r["file"])
                 for r in json.loads(jp.read_text(encoding="utf-8"))]

    sx = load16k(sample)
    sm = mfcc_stats(sx)
    print("样本: %.2fs  F0≈%.0fHz" % (len(sx) / SR, f0_median(sx)))

    rows = []
    for label, p in refs:
        if not p.exists():
            continue
        x = load16k(p)
        m = mfcc_stats(x)
        if m is None:
            continue
        cos = float(np.dot(sm, m) / (np.linalg.norm(sm) * np.linalg.norm(m) + 1e-9))
        rows.append((cos, label, len(x) / SR, f0_median(x)))

    rows.sort(reverse=True)
    print("\n%-38s %6s %6s %7s" % ("参考", "余弦", "时长", "F0"))
    for cos, label, dur, f0 in rows:
        print("%-38s %6.3f %5.1fs %6.0fHz" % (label, cos, dur, f0))
    print("\n注意：排序仅作佐证，F0 所在组比第一名更有判别力。")


if __name__ == "__main__":
    main()
