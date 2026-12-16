#!/bin/bash
# AwakeWindow 重建脚本 —— 改完源码跑这个，一步到位
#
# 用法:  bash guardian/build.sh [--no-restart]
#   --no-restart  只编译，不替换运行中的实例（预览用）
#
# 流程: 编译(两个源文件) → ad-hoc 签名 → 备份旧二进制 → 替换 → 重启
# 源码就在本目录（AwakeWindow.swift + WhaleIcon.swift）；运行数据在 ~/.hermes/awake。
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
AW="${HERMES_HOME:-$HOME/.hermes}/awake"
APP="/Applications/AwakeWindow.app"
BIN="$APP/Contents/MacOS/AwakeWindow"
STAMP=$(date +%Y%m%d)

mkdir -p "$AW"
cd "$AW"
echo "== 编译"
# Swift 多文件编译要求顶层语句在 main.swift 里，所以复制一份临时副本
TMPD=$(mktemp -d)
trap 'rm -rf "$TMPD"' EXIT
cp "$HERE/AwakeWindow.swift" "$TMPD/main.swift"
cp "$HERE/WhaleIcon.swift" "$TMPD/WhaleIcon.swift"
swiftc -O -swift-version 5 \
    -o "$AW/AwakeWindow.new" \
    "$TMPD/main.swift" \
    "$TMPD/WhaleIcon.swift"

echo "== 签名"
codesign --force --sign - "$AW/AwakeWindow.new" 2>/dev/null || \
codesign --force --sign - --deep "$AW/AwakeWindow.new"

if [[ "${1:-}" == "--no-restart" ]]; then
    echo "== 只编译，新二进制在 $AW/AwakeWindow.new"
    exit 0
fi

echo "== 备份 + 替换"
cp "$BIN" "$AW/AwakeWindow.bin.bak.$STAMP" 2>/dev/null || true
# 先覆盖文件再杀进程：运行中的进程持有旧 inode，不受影响；launchd 不会自动拉活(KeepAlive=false)
cp "$AW/AwakeWindow.new" "$BIN"
codesign --force --sign - "$APP" 2>/dev/null || true
pkill -f "AwakeWindow.app/Contents/MacOS/AwakeWindow" 2>/dev/null || true
sleep 0.8
open "$APP"

sleep 1.2
if pgrep -f "AwakeWindow.app/Contents/MacOS/AwakeWindow" >/dev/null; then
    echo "== 重启成功 pid=$(pgrep -f 'AwakeWindow.app/Contents/MacOS/AwakeWindow' | head -1)"
else
    echo "== 警告: 进程没起来，检查控制台" >&2
    exit 1
fi
