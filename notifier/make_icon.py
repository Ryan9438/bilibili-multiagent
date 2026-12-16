#!/usr/bin/env python3
"""从全身立绘裁出头部方图，生成 macOS .icns。
用法: make_icon.py <src.png> <out.icns> [x0,y0,x1,y1]
不传 crop 时按「上 1/4 居中」自动估。
"""
import os
import subprocess
import sys
import tempfile

from PIL import Image

SRC, OUT = sys.argv[1], sys.argv[2]
crop = sys.argv[3] if len(sys.argv) > 3 else None

im = Image.open(SRC).convert("RGBA")
W, H = im.size
if crop:
    box = tuple(int(v) for v in crop.split(","))
else:
    side = int(W * 0.62)
    box = ((W - side) // 2, int(H * 0.03), (W + side) // 2, int(H * 0.03) + side)

head = im.crop(box).resize((1024, 1024), Image.LANCZOS)

# 背景补白（立绘多为白底，裁出来边缘干净）
canvas = Image.new("RGBA", (1024, 1024), (255, 255, 255, 255))
canvas.alpha_composite(head)
canvas = canvas.convert("RGB")

with tempfile.TemporaryDirectory() as td:
    iconset = os.path.join(td, "AppIcon.iconset")
    os.makedirs(iconset)
    for sz in (16, 32, 128, 256, 512):
        canvas.resize((sz, sz), Image.LANCZOS).save(f"{iconset}/icon_{sz}x{sz}.png")
        canvas.resize((sz * 2, sz * 2), Image.LANCZOS).save(f"{iconset}/icon_{sz}x{sz}@2x.png")
    subprocess.run(["iconutil", "-c", "icns", iconset, "-o", OUT], check=True)
print(f"OK {OUT} box={box} src={im.size}")
