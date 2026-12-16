#!/usr/bin/env python3
"""bili_subtitle.py — 取 B站 CC 字幕（带时间轴），看片的第一顺位。

用法:
    python3 scripts/bili_subtitle.py BV163xB6zEwF [--out /tmp/sub.txt]

为什么先跑它: 字幕是几 KB 纯文本、自带时间轴、逐字准确，比抽帧（常漏页、要烧视觉）
和 videoread（几万 token）都便宜。

要点:
- 必须把 load() 返回的 cookie 串传给 B.call；传 cookie=None 会把 None 塞进请求头，
  直接 TypeError: expected string or bytes-like object（看着像脚本坏了，其实是漏参）。
- subtitles 为空 = 这条稿件没有 CC 字幕，改走 videoread.py / bili_shot.py，别重试。
- 字幕 JSON 在 aisubtitle.hdslb.com，下载要带 Referer；auth_key 有时效。
- body[].from 是秒（浮点），拼成 [mm:ss.xx] 行；只有台词，不含语气与 BGM。
"""
import argparse
import ipaddress
import json
import os
import socket
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, os.path.expanduser("~/.hermes/scripts"))
import bili_cli as B  # noqa: E402

# 字幕文件只允许从 B 站自己的域名下载（防接口被污染后把请求打到内网）
ALLOWED_SUB_DOMAINS = ("hdslb.com", "bilibili.com")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """禁止跟随重定向，避免被引到非白名单地址。"""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def safe_subtitle_url(url: str) -> str:
    if url.startswith("//"):
        url = "https:" + url
    u = urlparse(url)
    if u.scheme != "https":
        raise ValueError("字幕地址必须是 https")
    if u.username or u.password or u.port not in (None, 443):
        raise ValueError("字幕地址不允许带凭据或非 443 端口")
    host = (u.hostname or "").lower()
    if not any(host == d or host.endswith("." + d) for d in ALLOWED_SUB_DOMAINS):
        raise ValueError("字幕地址域名不在白名单: %s" % host)
    # 解析后校验每个 IP 都是公网地址（挡私网/环回/链路本地/保留段）
    for info in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM):
        ip = ipaddress.ip_address(info[4][0])
        if (not ip.is_global or ip.is_private or ip.is_loopback
                or ip.is_link_local or ip.is_multicast or ip.is_reserved):
            raise ValueError("字幕地址解析到非公网 IP，已拒绝")
    return url


def fetch_json(url, cookie=None):
    url = safe_subtitle_url(url)
    h = {"User-Agent": B.UA, "Referer": "https://www.bilibili.com/"}
    if cookie:
        h["Cookie"] = cookie
    req = urllib.request.Request(url, headers=h)
    opener = urllib.request.build_opener(NoRedirect)
    with opener.open(req, timeout=25) as r:
        return json.loads(r.read().decode())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("target", help="BV 号或数字 aid")
    ap.add_argument("--out", default=None, help="写到文件；默认打印到 stdout")
    args = ap.parse_args()

    _ck, cks = B.load()
    t = args.target.strip()
    if t.lower().startswith("bv"):
        v = B.call("/x/web-interface/view?bvid=" + t, cookie=cks)
    else:
        v = B.call("/x/web-interface/view?aid=" + t, cookie=cks)
    d = v.get("data") or {}
    if not d:
        sys.exit("查不到稿件：code=%s %s" % (v.get("code"), v.get("message")))

    aid, cid, bvid = d.get("aid"), d.get("cid"), d.get("bvid")
    title, dur = d.get("title"), d.get("duration")

    q = "aid=%s&cid=%s" % (aid, cid)
    p = B.call("/x/player/wbi/v2?%s&bvid=%s" % (q, bvid), cookie=cks)
    if p.get("code") != 0:
        # 未签名偶尔被 -403 挡，补一次 WBI 签名
        params = {"aid": aid, "cid": cid, "bvid": bvid}
        sign = B._wbi_sign(params, B._mixin_key(cks))
        p = B.call("/x/player/wbi/v2?" + urllib.parse.urlencode(dict(params, **sign)), cookie=cks)

    sub = ((p.get("data") or {}).get("subtitle") or {})
    subs = sub.get("subtitles") or []
    if not subs:
        sys.exit("这条稿件没有 CC 字幕（code=%s）。改走 videoread.py 或 bili_shot.py。" % p.get("code"))

    lines = ["# %s" % title,
             "# 时长 %ss / CC 字幕 %d 条，字幕是台词，不含语气与 BGM" % (dur, len(subs)), ""]
    total = 0
    for s in subs:
        url = s.get("subtitle_url") or ""
        body = (fetch_json(url) or {}).get("body") or []
        total += len(body)
        lines.append("[%s] %s" % (s.get("lan"), s.get("lan_doc")))
        for seg in body:
            t0 = float(seg.get("from") or 0)
            lines.append("[%02d:%05.2f] %s" % (int(t0) // 60, t0 % 60,
                                               (seg.get("content") or "").strip()))
        lines.append("")

    text = "\n".join(lines)
    if args.out:
        raw = Path(args.out).expanduser()
        if ".." in raw.parts:
            sys.exit("--out 不允许包含 ..")
        out = raw.resolve()
        out.write_text(text, encoding="utf-8")
        print("已写入 %s（%d 条字幕，%d 字）" % (out, total, len(text)))
    else:
        print(text)


if __name__ == "__main__":
    main()
