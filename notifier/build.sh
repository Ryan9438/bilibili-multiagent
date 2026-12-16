#!/bin/bash
# 构建一个「信使」app bundle（共用同一份 Notifier 二进制，各自不同 bundle id/图标）
# 用法: build.sh <显示名> <slug> <icns路径> [输出目录]
# 首次运行会用 swiftc 把 Notifier.swift 编成 Notifier 二进制（只需 macOS 自带命令行工具）。
set -euo pipefail
NAME="$1"; SLUG="$2"; ICNS="$3"
HERE="$(cd "$(dirname "$0")" && pwd)"
OUTDIR="${4:-$HOME/.hermes/notifier/apps}"
BUNDLE_PREFIX="${NOTIFIER_BUNDLE_PREFIX:-local.bilibili-multiagent.messenger}"
APP="$OUTDIR/信使-$NAME.app"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"

BIN="$OUTDIR/.Notifier.bin"
if [[ ! -x "$BIN" || "$HERE/Notifier.swift" -nt "$BIN" ]]; then
  echo "== 编译 Notifier.swift"
  swiftc -O -swift-version 5 -o "$BIN" "$HERE/Notifier.swift"
fi

cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleExecutable</key><string>Notifier</string>
  <key>CFBundleIdentifier</key><string>$BUNDLE_PREFIX.$SLUG</string>
  <key>CFBundleName</key><string>$NAME</string>
  <key>CFBundleDisplayName</key><string>$NAME</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>1.0</string>
  <key>CFBundleVersion</key><string>1</string>
  <key>CFBundleIconFile</key><string>AppIcon</string>
  <key>LSUIElement</key><true/>
  <key>NSHighResolutionCapable</key><true/>
</dict></plist>
PLIST

cp "$ICNS" "$APP/Contents/Resources/AppIcon.icns"
cp "$BIN" "$APP/Contents/MacOS/Notifier"
codesign --force --deep --sign - "$APP" 2>/dev/null || true
echo "BUILT $APP"
