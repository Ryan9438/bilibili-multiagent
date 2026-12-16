#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""强停端到端探针：发一句 → 按停 → 校验计数 / 残留进程 / 无噪声消息 → 恢复聊天记录。

会真的起一个 agent（烧一点 token，挑最便宜的 profile、最短的 prompt）。
跑之前确认没人在用这个群聊：脚本最后会把 chat.jsonl 恢复成开工前的样子，
期间主人自己说的话也会一起丢。

用法：
    python3 probe_stop.py --log ~/Desktop/Hermes/姐妹群聊/chat.jsonl \\
        --server-pid $(pgrep -f "姐妹群聊/server.py") \\
        --text "@Minimax 停止探针：随便回一句就好"
"""
import argparse
import http.client
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

NOISE = ("没接上", "出了点问题", "这会儿没说话")


def post(base_url, path, obj, timeout=30):
    u = urlparse(base_url)
    if u.scheme != "http" or (u.hostname or "") not in ("127.0.0.1", "localhost"):
        raise SystemExit("base-url 只允许本机 http（127.0.0.1 / localhost）")
    conn = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=timeout)
    body = json.dumps(obj).encode("utf-8")
    conn.request("POST", path, body=body, headers={"Content-Type": "application/json"})
    resp = conn.getresponse()
    data = resp.read().decode("utf-8")
    conn.close()
    return json.loads(data)


def child_pids(ppid):
    try:
        out = subprocess.run(["ps", "-axo", "pid=,ppid="], capture_output=True,
                             text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    pids = []
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1] == str(ppid):
            pids.append(int(parts[0]))
    return pids


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="http://127.0.0.1:8770")
    ap.add_argument("--log", required=True, help="chat.jsonl 的绝对路径")
    ap.add_argument("--server-pid", type=int, default=0, help="服务进程 pid，给出则校验子进程清空")
    ap.add_argument("--text", default="@Minimax 停止探针：随便回一句就好")
    ap.add_argument("--budget", type=float, default=1.0, help="发完到按停之间等几秒")
    a = ap.parse_args()

    raw = Path(a.log).expanduser()
    if ".." in raw.parts:
        raise SystemExit("--log 不允许包含 ..")
    log = str(raw.resolve())
    backup = log + ".probe-bak"
    shutil.copy2(log, backup)
    with open(log, encoding="utf-8") as fh:
        before = sum(1 for _ in fh)
    ok = True
    try:
        print("send →", post(a.base_url, "/api/send", {"text": a.text}))
        time.sleep(a.budget)
        if a.server_pid:
            print("在跑的子进程：", child_pids(a.server_pid))
        res = post(a.base_url, "/api/panic", {})
        print("panic →", res)
        if not (res.get("ok") and res.get("count", 0) >= 1):
            print("✗ 没掐到任何进程")
            ok = False

        time.sleep(3)
        if a.server_pid:
            left = child_pids(a.server_pid)
            print("停后残留：", left)
            if left:
                print("✗ 还有子进程活着")
                ok = False

        with open(log, encoding="utf-8") as fh:
            rows = [json.loads(l) for l in fh if l.strip()]
        new = rows[before:]
        noise = [x for x in new if any(n in (x.get("text") or "") for n in NOISE)]
        print("新增 %d 条：%r" % (len(new), [(x.get("from"), (x.get("text") or "")[:20]) for x in new]))
        if noise:
            print("✗ 有噪声消息：%r" % [x.get("text") for x in noise])
            ok = False
    finally:
        shutil.copy2(backup, log)
        os.remove(backup)
        with open(log, encoding="utf-8") as fh:
            print("已恢复记录，共 %d 条" % sum(1 for _ in fh))

    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
