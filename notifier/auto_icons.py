#!/usr/bin/env python3
"""批量从立绘自动裁头 → .icns，并输出 6 宫格预览供人工核对。
用法: CAST_DIR=~/你的立绘目录 python3 auto_icons.py
（把 CAST 改成你自己的立绘文件名；slug 与 notify.py 的 PERSONAS 对应）
"""
import os
import subprocess
import tempfile

from PIL import Image, ImageDraw

HOME = os.path.expanduser("~")
# 立绘目录：用 CAST_DIR 指定，或改这里的默认值
SRC_DIR = os.environ.get("CAST_DIR", os.path.join(HOME, "Desktop", "Pictures", "立绘素材"))
OUT_DIR = os.path.join(HOME, ".hermes", "notifier", "icons")
os.makedirs(OUT_DIR, exist_ok=True)

# slug -> (源文件名, dx 微调, dy 微调, 缩放系数)
CAST = [
    ("whale", "DeepSeek.png",  10, -18, 0.52),
    ("glm",   "GLM.png",       30,   0, 0.46),
    ("qwen",  "Qwen.png",     -34,   0, 0.48),
    ("mini",  "Minimax.png",   22,  -6, 0.48),
    ("kimi",  "Kimi.png",       8, -12, 0.48),
    ("mimo",  "Mimo.png",     -42,  -4, 0.46),
]


def content_mask(im):
    """返回 (cx, y0) 的粗略内容定位：透明底看 alpha，白底看非白像素。"""
    rgba = im.convert("RGBA")
    w, h = rgba.size
    alpha = rgba.split()[-1]
    a_ext = alpha.getextrema()
    px = rgba.load()
    if a_ext[0] < 250:                       # 有透明区
        is_content = lambda p: p[3] > 24
    else:                                    # 白底
        is_content = lambda p: min(p[0], p[1], p[2]) < 240

    rows = []
    for y in range(0, h, 2):
        c = sum(1 for x in range(0, w, 2) if is_content(px[x, y]))
        rows.append((y, c))
    thresh = max(1, int(0.02 * w / 2))
    tried = [y for y, c in rows if c > thresh]
    y0 = tried[0] if tried else 0

    # 头部横向重心：取 y0 起 0.14h 的一带
    band_end = min(h, y0 + int(0.14 * h))
    xs = []
    for y in range(y0, band_end, 2):
        for x in range(0, w, 2):
            if is_content(px[x, y]):
                xs.append(x)
    cx = int(sum(xs) / len(xs)) if xs else w // 2
    return cx, y0


def make_icns(src, out, frac=0.50, dx=0, dy=0):
    im = Image.open(src).convert("RGBA")
    W, H = im.size
    cx, y0 = content_mask(im)
    side = int(W * frac)
    x0 = max(0, min(W - side, cx - side // 2 + dx))
    ytop = max(0, min(H - side, y0 + dy - int(side * 0.02)))
    head = im.crop((x0, ytop, x0 + side, ytop + side)).resize((1024, 1024), Image.LANCZOS)
    canvas = Image.new("RGBA", (1024, 1024), (255, 255, 255, 255))
    canvas.alpha_composite(head)

    with tempfile.TemporaryDirectory() as td:
        iconset = os.path.join(td, "AppIcon.iconset")
        os.makedirs(iconset)
        rgb = canvas.convert("RGB")
        for sz in (16, 32, 128, 256, 512):
            rgb.resize((sz, sz), Image.LANCZOS).save(f"{iconset}/icon_{sz}x{sz}.png")
            rgb.resize((sz * 2, sz * 2), Image.LANCZOS).save(f"{iconset}/icon_{sz}x{sz}@2x.png")
        subprocess.run(["iconutil", "-c", "icns", iconset, "-o", out], check=True)
    return canvas.convert("RGB"), (x0, ytop, side)


tiles = []
for slug, fn, dx, dy, frac in CAST:
    src = os.path.join(SRC_DIR, fn)
    if not os.path.exists(src):
        print(f"MISS {fn}")
        continue
    icns = os.path.join(OUT_DIR, f"{slug}.icns")
    tile, box = make_icns(src, icns, frac, dx, dy)
    print(f"OK {slug:6s} {fn:14s} crop={box}")
    tiles.append((slug, tile.resize((300, 300))))

# 6 宫格预览
sheet = Image.new("RGB", (300 * 3, 340 * 2), (250, 250, 250))
d = ImageDraw.Draw(sheet)
for i, (slug, t) in enumerate(tiles):
    x, y = (i % 3) * 300, (i // 3) * 340
    sheet.paste(t, (x, y))
    d.text((x + 10, y + 305), slug, fill=(0, 0, 0))
prev = os.path.join(OUT_DIR, "icons_preview.png")
sheet.save(prev)
print("PREVIEW", prev)
