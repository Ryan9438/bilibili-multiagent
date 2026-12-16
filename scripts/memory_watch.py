#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Memory 容量周检 —— 小鲸鱼（DeepSeek）写，带一记鲸鱼摆尾。

扫各 profile 的 MEMORY.md / USER.md，算出占各自 config 上限的百分比；
任一超过 80%，用小号给主人（BILI_MID_OWNER）发 B站私信。
首选后端失败时按 --fallback 再试微信网关（需配 MEMORY_WATCH_WEIXIN_TARGET），
仍失败则把消息落 unsent 文件并以退出码 2 收场。

用法：
  python3 scripts/memory_watch.py            # 正常周检（超阈值才发）
  python3 scripts/memory_watch.py --test     # 强制发一条（验证通道）
  python3 scripts/memory_watch.py --dry-run  # 只看不发
  ... --threshold 85 --backend weixin        # 临时改阈值 / 换后端
"""
import argparse
import datetime as dt
import os
import re
import sys
from pathlib import Path

HOME = Path.home()
HERMES = Path(os.environ.get("HERMES_HOME", str(HOME / ".hermes")))
SCRIPTS = Path(__file__).resolve().parent
BILI_HOME = Path(os.environ.get("BILI_HOME", str(HERMES / "bili")))
# 主人账号 mid（通知目标，走 B 站私信）；环境变量注入，绝不写死
OWNER_MID = os.environ.get("BILI_MID_OWNER", "")
# 可选：微信网关 target（`hermes send --list` 里的 id）
WEIXIN_TARGET = os.environ.get("MEMORY_WATCH_WEIXIN_TARGET", "")
# 你的角色槽名（扫哪些 profile 的 memories）；按实际目录改
NICK = {
    "default": "小鲸鱼",
    "glm": "GLM",
    "qwen": "Qwen",
    "kimi": "Kimi",
    "mimo": "Mimo",
    "minimax": "Mini",
}
DEFAULTS = {"memory": 35000, "user": 3000}
LOG = HERMES / "memory_watch" / "last_run.txt"
UNSENT = HERMES / "memory_watch" / "unsent"


def profile_root(name: str) -> Path:
    return HERMES if name == "default" else HERMES / "profiles" / name


def limits_for(root: Path) -> dict:
    """从该 profile 的 config.yaml 抓上限，抓不到用全局默认值。"""
    cfg = root / "config.yaml"
    out = dict(DEFAULTS)
    if cfg.exists():
        txt = cfg.read_text(encoding="utf-8", errors="replace")
        for key, pat in (("memory", r"memory_char_limit:\s*(\d+)"), ("user", r"user_char_limit:\s*(\d+)")):
            m = re.search(pat, txt)
            if m:
                out[key] = int(m.group(1))
    return out


def room() -> list:
    """-> [{profile, kind, chars, limit, pct}]"""
    rows = []
    for name in NICK:
        root = profile_root(name)
        lim = limits_for(root)
        for kind, fname in (("memory", "MEMORY.md"), ("user", "USER.md")):
            p = root / "memories" / fname
            chars = len(p.read_text(encoding="utf-8", errors="replace")) if p.exists() else 0
            limit = lim[kind] or 1
            rows.append({
                "profile": name,
                "kind": kind,
                "chars": chars,
                "limit": limit,
                "pct": chars / limit * 100,
                "missing": not p.exists(),
            })
    return rows


def compose(rows: list, threshold: float, forced: bool) -> str:
    now = dt.datetime.now()
    hot = [r for r in rows if r["pct"] >= threshold]
    lines = [f"📚 Memory 周检 {now:%m-%d %H:%M}" + ("（测试）" if forced else "")]
    if hot:
        lines.append(f"⚠️ 超 {threshold:.0f}% 的有 {len(hot)} 份：")
        for r in sorted(hot, key=lambda x: -x["pct"]):
            lines.append(
                f"· {NICK[r['profile']]} {r['kind'].upper()} {r['pct']:.0f}%（{r['chars']:,}/{r['limit']:,}）"
            )
    else:
        worst = max(rows, key=lambda x: x["pct"])
        lines.append(f"✅ 全部在 {threshold:.0f}% 以下，最满的是 {NICK[worst['profile']]} {worst['pct']:.0f}%")
    lines.append("—")
    lines.append(" / ".join(f"{NICK[r['profile']]}{r['kind'][0].upper()}{r['pct']:.0f}%" for r in rows))
    return "\n".join(lines)


def send_bili_dm(text: str) -> tuple:
    """复用 bili_social.dm（自带出口过滤 + 操作日志）；不经过子进程。"""
    if not OWNER_MID:
        return 1, "未配置 BILI_MID_OWNER"
    prev_home = os.environ.get("BILI_HOME")
    os.environ["BILI_HOME"] = str(BILI_HOME)
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    try:
        import bili_social  # noqa: E402  在 BILI_HOME 设好之后再导入（导入时读 cookies）
        bili_social.WHY = "Memory 容量周检超阈值通报"
        try:
            bili_social.dm(OWNER_MID, text)
            return 0, "dm done"
        except SystemExit as e:
            return 1, f"dm blocked: {e}"
        except Exception as e:  # noqa: BLE001
            return 1, f"dm failed: {e}"
    except Exception as e:  # noqa: BLE001
        return 1, f"dm failed: {e}"
    finally:
        if prev_home is None:
            os.environ.pop("BILI_HOME", None)
        else:
            os.environ["BILI_HOME"] = prev_home


def send_weixin(text: str) -> tuple:
    """备用后端：调 `hermes send` 原生网关（需配 MEMORY_WATCH_WEIXIN_TARGET）。"""
    if not WEIXIN_TARGET:
        return 1, "未配置 MEMORY_WATCH_WEIXIN_TARGET"
    argv = ["hermes", "send", "-t", WEIXIN_TARGET, text]
    try:
        rc = os.spawnvp(os.P_WAIT, "hermes", argv)
        return (0 if rc == 0 else 1), f"hermes send rc={rc}"
    except Exception as e:  # noqa: BLE001
        return 1, f"send failed: {e}"


SENDERS = {"bili": send_bili_dm, "weixin": send_weixin}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--threshold", type=float, default=80.0)
    ap.add_argument("--backend", choices=["bili", "weixin"], default="bili")
    ap.add_argument("--fallback", choices=["weixin", "none"], default="weixin",
                    help="首选后端失败后是否再试微信")
    ap.add_argument("--test", action="store_true", help="无视阈值强制发一条")
    ap.add_argument("--dry-run", action="store_true", help="不发送，只打印")
    a = ap.parse_args()

    rows = room()
    msg = compose(rows, a.threshold, a.test)
    hot = [r for r in rows if r["pct"] >= a.threshold]

    status, detail = "quiet", ""
    if a.dry_run:
        status = "dry-run"
    elif hot or a.test:
        rc, detail = SENDERS[a.backend](msg)
        status = f"sent:{a.backend}" if rc == 0 else f"failed:{a.backend}"
        if rc != 0 and a.fallback != "none" and a.fallback != a.backend:
            rc2, detail2 = SENDERS[a.fallback](msg)
            detail += f" | fallback {a.fallback}: {detail2}"
            if rc2 == 0:
                status = f"sent:{a.fallback}"
        if status.startswith("failed"):
            UNSENT.mkdir(parents=True, exist_ok=True)
            f = UNSENT / f"{dt.datetime.now():%Y%m%d_%H%M%S}.md"
            f.write_text(f"{msg}\n\n[发送失败] {detail}\n", encoding="utf-8")
            detail += f" | 已落 {f}"

    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(f"\n=== {dt.datetime.now():%Y-%m-%d %H:%M:%S} {status} ===\n{msg}\n")

    print(msg)
    print(f"\n[status] {status} {('| ' + detail) if detail else ''}")
    return 0 if (status in ("quiet", "dry-run") or status.startswith("sent")) else 2


if __name__ == "__main__":
    sys.exit(main())
