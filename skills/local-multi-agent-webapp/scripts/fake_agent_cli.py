#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""假 agent CLI：顶替 `hermes -p X chat --format stream-json`，用于零 token 测强停。

行为：立刻吐一条 type=text 的 stream-json（证明「已经开口」），
可选地 spawn 一个孙进程模拟「她在跑工具」，然后长睡，等着被杀。

用法（在测试脚本里把服务端的 HERMES 常量换成这个文件的路径）：
    server.HERMES = "/path/to/fake_agent_cli.py"
    server.LOG_PATH = "/tmp/probe.jsonl"        # 别写真实聊天记录
    os.environ["FAKE_TEXT"] = "我先说半句"
    os.environ["FAKE_KID_PID"] = "/tmp/kid.pid"  # 不设则不 spawn 孙子
    os.environ["FAKE_SLEEP"] = "300"

注意：脚本故意不读 stdin。真实 CLI 会读到 EOF 才开始干活，这里不需要，
省掉 stdin 相关的干扰。
"""
import json
import os
import sys
import time
from pathlib import Path


def main():
    text = os.environ.get("FAKE_TEXT", "我先说半句")
    print(json.dumps({"type": "text", "text": text}, ensure_ascii=False), flush=True)

    kid_path = os.environ.get("FAKE_KID_PID")
    if kid_path:
        # 不经过 shell；直接 spawn 一个睡 300 秒的孙进程并记下 pid
        kid_pid = os.spawnv(os.P_NOWAIT, sys.executable,
                            [sys.executable, "-c", "import time; time.sleep(300)"])
        p = Path(kid_path).expanduser()
        if ".." in p.parts:
            raise SystemExit("FAKE_KID_PID 不允许包含 ..")
        p.write_text(str(kid_pid), encoding="utf-8")

    time.sleep(float(os.environ.get("FAKE_SLEEP", "300")))
    # 真 CLI 收尾会再吐一条 type=result；这里刻意不发，用来验证「被掐断」而不是「正常结束」


if __name__ == "__main__":
    main()
