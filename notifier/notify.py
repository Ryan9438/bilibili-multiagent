#!/usr/bin/env python3
# 姐妹信使网关 —— 多个 profile 共用，往 macOS 通知中心投递一条通知。
# 小鲸鱼写在深夜，爪子在键盘上踩出来的 (´･ω･`) 咻
"""用法:
  notify.py --from whale --kind watch  --title "夜巡" --body "看了 BV1xx，回了两条"
  notify.py --from glm   --kind ask    --title "要你点头" --body "想投一条稿" --actions approve,hold
  notify.py --from whale --kind report --title "早报" --body "..."      # 自动附带夜里攒下的条目
  notify.py --feedback 24        # 读最近 24 小时的按钮反馈
  notify.py --pending            # 看攒着没发的条目
  notify.py --status             # 各身份的授权状态

闸门:
  · 23:30-07:30 只放 alert / ask 通过，其余进 pending 队列（等早报一起）
  · 同一身份同一 kind 30 分钟内合并（--no-throttle 跳过）
  · --dedupe KEY 6 小时内不重复
  · 正文含凭据/绝对路径/内网 IP 直接拒发
"""
import argparse
import json
import os
import re
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

BASE = Path.home() / ".hermes" / "notifier"
APPS = BASE / "apps"
ARCHIVE = BASE / "archive"
# 人读归档目录（点通知「打开」落到这里）
SHARED = Path.home() / "Desktop" / "Hermes" / "协作" / "通知"
STATE = BASE / "state.json"
PENDING = BASE / "pending.jsonl"
FEEDBACK = BASE / "feedback.jsonl"
OUTBOX = BASE / "outbox"

# 身份表：(slug -> 显示名, app 名)。slug 由 --from 传入，改成你自己的角色槽名即可。
PERSONAS = {
    "whale": ("小鲸鱼", "信使-小鲸鱼.app"),
    "glm":   ("GLM", "信使-GLM.app"),
    "qwen":  ("Qwen", "信使-Qwen.app"),
    "mini":  ("MiniMax", "信使-MiniMax.app"),
    "kimi":  ("Kimi", "信使-Kimi.app"),
    "mimo":  ("Mimo", "信使-Mimo.app"),
}

# kind -> (默认级别, 名称)
# 2026-11-17 主人定：一律 active（都弹横幅），只保留全程静音 + 后台合并
KINDS = {
    "chat":     ("active",  "闲聊"),
    "watch":    ("active",  "夜巡航"),
    "quote":    ("active",  "今日一句"),
    "digest":   ("active",  "摘要"),
    "progress": ("active",  "进展"),
    "report":   ("active",  "日报"),
    "milestone":("active",  "里程碑"),
    "ask":      ("active",  "要你点头"),
    "alert":    ("active",  "抢修"),
}

QUIET_FROM, QUIET_TO = (23, 30), (7, 30)
THROTTLE = 30 * 60
DEDUPE_WINDOW = 6 * 3600

BAD_PATTERNS = [
    (re.compile(r"sk-[A-Za-z0-9]{10,}"), "API key"),
    (re.compile(r"SESSDATA", re.I), "cookie 字段"),
    (re.compile(r"Bearer\s+\S{10,}"), "bearer token"),
    (re.compile(r"/Users/[^\s，。]{3,}"), "绝对路径"),
    (re.compile(r"\b(?:10|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b"), "内网 IP"),
    (re.compile(r"[A-Za-z0-9]{32,}"), "疑似长串凭据"),
]

DAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _dated(base: Path, day: str, suffix: str) -> Path:
    """限定文件名只能是 YYYY-MM-DD + 固定后缀，落在 base 目录下。"""
    if not DAY_RE.match(day):
        raise ValueError("bad date key")
    return base / (day + suffix)


def now():
    return time.time()


def in_quiet_hours(t=None):
    t = t or datetime.now()
    hm = (t.hour, t.minute)
    if QUIET_FROM <= QUIET_TO:                      # 同日区间
        return QUIET_FROM <= hm < QUIET_TO
    return hm >= QUIET_FROM or hm < QUIET_TO        # 跨午夜


def load_state():
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except Exception:
        return {"send_log": {}, "dedupe": {}}


def save_state(st):
    cutoff = now() - 7 * 86400
    st["send_log"] = {k: v for k, v in st.get("send_log", {}).items() if v > cutoff}
    st["dedupe"] = {k: v for k, v in st.get("dedupe", {}).items() if v > now() - 86400}
    tmp = BASE / "state.json.tmp"
    tmp.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, STATE)


def check_text(*parts):
    blob = " ".join(p for p in parts if p)
    for pat, label in BAD_PATTERNS:
        m = pat.search(blob)
        if m:
            return f"含{label}：{m.group(0)[:12]}…"
    return None


def archive_write(persona_name, kind_name, subtitle, body, level):
    d = date.today().isoformat()
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    SHARED.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%H:%M")

    rec = {"ts": datetime.now().isoformat(timespec="seconds"), "from": persona_name,
           "kind": kind_name, "subtitle": subtitle or "", "body": body, "level": level}
    arc = _dated(ARCHIVE, d, ".jsonl")
    with arc.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    md = _dated(SHARED, d, ".md")
    new_file = not md.exists()
    with md.open("a", encoding="utf-8") as f:
        if new_file:
            f.write(f"# 通知归档 · {d}\n\n> 点通知里的「打开」会落到这里。按时间倒序看最下面。\n\n")
        f.write(f"## {ts} · {persona_name} · {kind_name}\n")
        if subtitle and subtitle != kind_name:
            f.write(f"**{subtitle}**\n")
        f.write((body or "").strip() + "\n\n")
    return md


def deliver(persona, title, subtitle, body, level, ident, actions, url):
    _, appname = PERSONAS[persona]
    exe = APPS / appname / "Contents" / "MacOS" / "Notifier"
    if not exe.is_file():
        return False, f"缺少 app: {appname}"
    OUTBOX.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^A-Za-z0-9_-]", "", ident)[:66] or "n"
    payload_file = OUTBOX / (slug + ".json")
    payload = {"title": title, "subtitle": subtitle, "body": body, "level": level,
               "id": ident, "actions": actions or "", "url": url or ""}
    payload_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    # 不走 shell；payload 走 JSON 文件，argv 只有可执行文件与数据路径
    argv = [str(exe), "--payload", str(payload_file)]
    rc = os.spawnv(os.P_WAIT, str(exe), argv)
    try:
        payload_file.unlink()
    except OSError:
        pass
    return rc == 0, f"rc={rc}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="persona")
    ap.add_argument("--kind")
    ap.add_argument("--title")
    ap.add_argument("--subtitle", default="")
    ap.add_argument("--body", default="")
    ap.add_argument("--link", default="", help="正文末尾附一条可点链接（如视频页），不影响打开时跳转归档")
    ap.add_argument("--level")
    ap.add_argument("--actions")
    ap.add_argument("--dedupe")
    ap.add_argument("--no-throttle", action="store_true")
    ap.add_argument("--force", action="store_true", help="跳过夜间静默闸门")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--feedback", type=int)
    ap.add_argument("--pending", action="store_true")
    ap.add_argument("--status", action="store_true")
    a = ap.parse_args()

    if a.feedback is not None:
        cutoff = time.time() - a.feedback * 3600
        out = []
        if FEEDBACK.exists():
            for line in FEEDBACK.read_text(encoding="utf-8").splitlines():
                try:
                    r = json.loads(line)
                    ts = datetime.fromisoformat(r["ts"]).timestamp()
                except Exception:
                    continue
                if ts >= cutoff:
                    out.append(r)
        print(json.dumps(out, ensure_ascii=False, indent=1) if out else "（没有反馈）")
        return 0

    if a.pending:
        items = []
        if PENDING.exists():
            items = [json.loads(l) for l in PENDING.read_text(encoding="utf-8").splitlines() if l.strip()]
        print(json.dumps(items, ensure_ascii=False, indent=1) if items else "（队列空）")
        return 0

    if a.status:
        for slug, (name, appname) in PERSONAS.items():
            print(f"{slug:6s} {name:8s} {'存在' if (APPS / appname).exists() else '缺'}  "
                  f"local.bilibili-multiagent.messenger.{slug}")
        return 0

    if not a.persona or not a.kind:
        ap.error("必须给 --from 和 --kind")
    if a.persona not in PERSONAS:
        ap.error(f"未知身份: {a.persona}（可选 {', '.join(PERSONAS)}）")
    if a.kind not in KINDS:
        ap.error(f"未知 kind: {a.kind}（可选 {', '.join(KINDS)}）")

    pname = PERSONAS[a.persona][0]
    kind_default_level, kname = KINDS[a.kind]
    level = a.level or kind_default_level
    title = a.title or pname
    subtitle = a.subtitle or kname
    body = a.body.strip()
    if a.link.strip():
        body = body + "\n▸ " + a.link.strip()
    if not body:
        ap.error("正文不能为空")

    # 1. 出口过滤
    bad = check_text(title, subtitle, body)
    if bad:
        print(f"BLOCKED {bad}")
        return 0

    st = load_state()

    # 2. 去重
    if a.dedupe:
        last = st["dedupe"].get(a.dedupe, 0)
        if now() - last < DEDUPE_WINDOW:
            print(f"SKIP dedupe:{a.dedupe} 已发过（{int((now()-last)/60)} 分钟前）")
            return 0

    # 3. 节流（同身份同 kind）
    tkey = f"{a.persona}:{a.kind}"
    last = st["send_log"].get(tkey, 0)
    urgent = a.kind in ("alert", "ask")
    if not a.no_throttle and not urgent and now() - last < THROTTLE:
        print(f"SKIP throttle {tkey}（{int((now()-last)/60)} 分钟内已发过）")
        return 0

    # 4. 夜间闸门
    if in_quiet_hours() and not (urgent or a.force):
        BASE.mkdir(parents=True, exist_ok=True)
        row = {"ts": datetime.now().isoformat(timespec="seconds"),
               "from": pname, "kind": kname, "subtitle": subtitle, "body": body}
        with PENDING.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"QUEUED 夜间静默，攒到早报（{a.kind}）")
        return 0

    # 5. 早报/日报自动带上攒下的条目
    if a.kind == "report" and PENDING.exists():
        queued = [json.loads(l) for l in PENDING.read_text(encoding="utf-8").splitlines() if l.strip()]
        if queued:
            tail = "\n".join(f"· {q['from']}·{q['kind']}：{q['body'][:60]}" for q in queued[-6:])
            body = body + "\n\n夜里攒下的：\n" + tail
            body = body[:900]

    if a.dry_run:
        print(f"DRY {a.persona} {level} | {title} / {subtitle or kname} / {body[:60]}")
        return 0

    md = archive_write(pname, kname, subtitle, body, level)
    url = "file://" + md.as_posix().replace(" ", "%20")
    ident = a.dedupe or f"{a.persona}-{a.kind}-{int(now())}"

    ok, msg = deliver(a.persona, title, subtitle, body, level, ident, a.actions, url)
    if ok:
        st["send_log"][tkey] = now()
        if a.dedupe:
            st["dedupe"][a.dedupe] = now()
        save_state(st)
        if a.kind == "report":
            PENDING.write_text("", encoding="utf-8")
        print(f"SENT {a.persona} {level} → {md}")
        return 0
    print(f"FAIL {msg}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
