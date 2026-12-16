---
name: macos-menubar-apps
description: "Use when building macOS menu-bar widgets or notifiers."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [macos]
metadata:
  hermes:
    tags: [macOS, Swift, menu-bar, NSStatusItem, desktop-widget, automation]
    related_skills: [computer-use, hermes-agent]
prerequisites:
  commands: [swiftc, codesign, open, screencapture]
---

# macOS Menu-Bar Apps

Ship a tiny always-on menu-bar widget — or a notification sender — as a real `.app` using only
`swiftc` — no Xcode project, no XIB, no signing identity. The whole thing is one `.swift` file, a hand-written
`Info.plist`, and an ad-hoc signature.

## When to Use

- User wants a minimal desktop component: a status light, a countdown, a one-click signal
- The interaction must be **one click and it's done**, low-noise, always available
- A GUI needs to publish a little state to scripts, cron, or the agent itself

## When NOT to Use

- Throwaway feedback the user is watching happen → `osascript -e 'display notification "..."'`
  (zero setup, but every card arrives under one shared system identity with a generic icon —
  use a real bundle the moment the recipient must tell senders apart; see
  `references/notification-senders.md`)
- Real app with windows, lists, menus, persistence → proper Xcode project
- 只是换壁纸 / 头像 / 桌面素材，不建常驻组件 → `macos-desktop-customization`
- Clicking/driving someone else's app on screen → `computer-use`

## Pick the Form First

| Form | Click semantics | Use when |
|---|---|---|
| `NSStatusItem` (menu-bar) | **Single click acts immediately** | Default choice for a one-click signal |
| `.app` with Dock icon | Click selects; **double-click** launches | Rarely right for a toggle |
| `osascript` dialog | Blocks until dismissed | Never for a repeatable action |

If the user says "I click it once", that means `NSStatusItem` — Dock icons do not act on a
single click, and a desktop `.app` icon only selects on one click.

## Notification-Center Senders

"Send me status updates / a daily digest / a progress ping" is not a widget: it is a
`UNUserNotificationCenter` app whose only job is to post one notification and exit. Same bundle
discipline as below (one `.swift`, hand-written `Info.plist`, ad-hoc signature), plus one fact
that decides the whole design — **identity comes from the bundle, never from the arguments**.
Display name and icon are `Info.plist` + `Contents/Resources/AppIcon.icns`, so N senders that
must look different need N bundles sharing one binary, and each is approved separately in
System Settings. Default to one bundle with a `【name】` title prefix; fan out to per-sender faces
only when the user asks for them.

Launch through `open -a App.app --args ...` so LaunchServices registers the bundle. The first
post sends nothing: macOS renders an authorization card bearing the app's icon and name with
system placeholder copy instead of your body, and the process stays resident until someone
approves. Never report the message as delivered off that card, and kill the leftover process
explicitly — a `DispatchQueue.main.asyncAfter` watchdog is not reliable while the request is
pending.

Recipe, icon generation, CLI contract and delivery policy: `references/notification-senders.md`.

## Procedure

1. **Write one Swift file**: `NSApplication` + `AppDelegate` + `NSStatusItem`, delegated
   click handling (`sendAction(on: [.leftMouseUp, .rightMouseUp])`), a `Timer` for refresh,
   `app.setActivationPolicy(.accessory)`.
2. **Compile with `-swift-version 5`**:
   ```bash
   swiftc -swift-version 5 -O -o App.app/Contents/MacOS/App App.swift
   ```
   Swift 6 strict concurrency rejects `Timer` closures capturing `self`, with errors unrelated
   to your logic. Pin the language mode instead of chasing `@MainActor` annotations.
3. **Hand-build the bundle** (no Xcode needed):
   ```
   App.app/Contents/MacOS/App      # the binary
   App.app/Contents/Info.plist     # CFBundleExecutable, CFBundleIdentifier,
                                   # CFBundlePackageType=APPL, LSUIElement=true
   ```
   `LSUIElement` hides the Dock icon and must be a real `<true/>` boolean, not a string.
4. **Ad-hoc sign**: `codesign --force --deep --sign - App.app`. Re-sign after every rebuild,
   otherwise the new binary can be killed on launch.
5. **Launch / restart**: `open App.app`. After rebuilding, `pkill -f 'App.app/Contents/MacOS/App'`
   first — otherwise the old binary keeps running and your fix appears to do nothing.
6. **Rebuilding a widget the user already depends on**: compile to a temp path and swap only
   after the compiler exits 0. Building straight into the live bundle means a typo leaves them
   with a widget that will not launch and no working copy:
   ```bash
   swiftc -swift-version 5 -O App.swift -o /tmp/App.new \
     && cp App.app/Contents/MacOS/App ~/.hermes/awake/App.bin.bak.$(date +%Y%m%d) \
     && cp /tmp/App.new App.app/Contents/MacOS/App \
     && codesign -f -s - App.app/Contents/MacOS/App \
     && pkill -f 'App.app/Contents/MacOS/App'; sleep 2; open App.app
   ```
   Keep the source and the dated binary backups next to each other so a bad build is one `cp`
   away from being rolled back.
7. **Verify with evidence** before reporting (see below).

## Pitfalls

### Menu-bar text renders greyed out → set `appearsDisabled = false`

Setting `button.attributedTitle` with `NSColor.labelColor` is **not** enough.
`NSStatusBarButton` applies a system-level disabled dimming pass that overrides the attributed
colour, so the label looks like a faint watermark next to neighbouring icons. In every refresh
where the item is active, set `button.appearsDisabled = false` explicitly. Choose colours
deliberately — `secondaryLabelColor` for the idle state, `labelColor` + semibold for the active
state — and never rely on the default.

**Corollary for icon-only items (2026-12-14):** do *not* use `appearsDisabled = true` to express
"idle". It dims the whole button to a ghost that vanishes against a colourful wallpaper (seen
live at 16pt). Keep `appearsDisabled = false` in both states and dim with `button.alphaValue`
only — `0.85` reads as idle-but-present; `0.72` already looked broken. Let state come from the
presence/absence of the trailing minutes text, not from opacity tricks.

### A real icon: template image + bbox crop (2026-12-14)

Emoji inside `attributedTitle` (`"🐋 30m"`) works but looks foreign among system glyphs, and a
hand-drawn `NSBezierPath` whale becomes an unreadable blob at 18pt — do not hand-draw at that
size. What does work:

- Start from a vector source (an official brand SVG, e.g. the lobehub icon pack) and load it with
  `NSImage(contentsOfFile: "x.svg")` — macOS 13+ rasterises SVG natively. CoreSVG prints a
  harmless `CoreSVG has logged an error` to stderr; judge the output PNG, not the log line.
- **Crop to the glyph's alpha bbox before sizing.** A 1.35:1 logo forced into a square canvas
  shows only ~74% of the nominal height, so a nominal 18pt icon looks like 13pt beside real
  system icons. Crop, then set `size = (height * ratio, height)` with `height ≈ 16–17pt` for a
  22–24pt status item.
- `isTemplate = true` makes macOS handle dark/light menu bar and click highlight (renders white)
  automatically — never ship a fixed-colour glyph for the menu bar.
- With a plain-`swiftc` build there is no Resources bundle to hold the asset; embed the PNG as
  base64 in a separate Swift file so a rebuild cannot silently lose the icon.

### Multi-file `swiftc` rejects top-level code — build from a temp `main.swift` (2026-12-14)

`swiftc A.swift B.swift` fails with `expressions are not allowed at the top level` on
`app.setActivationPolicy(...)` / `app.run()`, because only a file literally named `main.swift`
may hold top-level statements. When you split a helper (icon, config) out of the single-file app,
compile from a temp dir: `cp A.swift $TMP/main.swift`, then pass `$TMP/main.swift` + the helper.
Keep the real source under its original name (you need to find it later) and wrap the whole
build + sign + back-up + restart sequence in one `build.sh` next to the sources.

### Pop-up menus can't be reached by System Events — open them via notification

AppleScript cannot see an `LSUIElement` app's status item: `click menu bar item 1 of menu bar 2`
fails with `-1719 invalid index`. To verify what a menu really renders, post a distributed
notification that the resident instance turns into `showMenu()`, then `screencapture -R` and read
it. The same hook lets you exercise "extend by N" without a mouse.

### Left click opens a menu, right click repeats an action

When the ask is "click to adjust tiers or close, right-click to add ten minutes": left =
`showMenu()` (tiers + quota + close + quit), right = the repeatable action applied to the **live**
state — `base = untilDate > now ? untilDate : now`, then `+N`. Log distinct verbs (`OPEN` /
`EXTEND+10`) so the history shows accumulated time instead of looking like a reset.

### You cannot see the screen — screenshot and look

Never judge GUI output by assumption. Capture just the strip you changed and read it:

```bash
screencapture -x -R 0,0,1440,44 ~/shot.png
```

Then `vision_analyze` it with a concrete question ("what text is next to the icon, and is it
high-contrast or grey?"). `-R` takes **logical points**, not Retina pixels — a 2880×1864 panel
is `1440×932` points. This loop is what catches rendering bugs; reasoning about the source
never does. Re-shoot after each style fix rather than assuming the change landed.

### External trigger: state file + `DistributedNotificationCenter`

Give the binary a CLI mode so Shortcuts, cron, and the agent can drive the running widget:

- `App --open 15` posts a named distributed notification, then `exit(0)`
- the resident instance observes it, mutates state, refreshes the UI

Advantages: no sockets, no ports, no IPC setup, and it works from any process. **Limitation:
the notification is silently dropped when no instance is running** — the command prints
success and nothing happens. Either keep it resident (LaunchAgent) or add a fallback on that
path: no running instance → write the state file directly, then `open` the app.

Persist state as JSON with an **epoch** field (`until_epoch`) as the single source of truth;
keep an ISO string alongside only for humans. Epoch survives timezone and DST changes, and the
reader should always recompute remaining time rather than trusting a cached field.

### Block idle sleep, not the lid

`ProcessInfo.processInfo.beginActivity(options: [.idleSystemSleepDisabled, ...])` keeps the
machine awake while the widget's window is open but still lets closing the lid sleep it — which
is usually exactly the intent ("I'm here" ≠ "pin the machine on"). Verify the assertion landed
rather than trusting the call:

```bash
pmset -g assertions | grep -i <process-name>
```

### Reclaim state on cold start, and mirror the caller's world in the menu

Persisting `until_epoch` is only half of it: on `applicationDidFinishLaunching`, re-read the
state file and **re-adopt** an unexpired window (re-take the `beginActivity` assertion, log a
`RESUME` line). Otherwise every rebuild or reboot silently forgets an open countdown that the
user believes is still running.

A disabled `NSMenuItem` is a free place to show the *reason* the widget exists — the caller's
current quota, today's remaining budget, the last action taken. Reading a small external JSON
(`night_log.json`-style) and rendering `<n>/<cap> · 还能补 <left> 个` lets the user decide
whether clicking is even worth it. Disabled items render grey, so state is legible without
pretending to be actionable.

### A click that triggers work needs its own guards

Separate the two effects of a click: the **state write** (always, cheap, idempotent) and the
**side effect** (start a job, spend a budget). Only the state write runs on every click; the
side effect gets all three of these:

- **Cooldown.** A second click within minutes means "I'm still here", not "run it again".
  Users double-click and re-click to extend; without a throttle each one spawns a session.
- **Budget check against the same cap the work respects.** If the day's quota is already spent,
  do not fire the job — a session that is allowed to do nothing is pure cost. Log the skip.
- **Existence check on the target.** When the thing to trigger cannot be found, write a distinct
  `NO_TRIGGER: <reason>` line. Silent no-ops on a click are indistinguishable from a broken
  build.

Keep the scriptable CLI path (`--open N`) **free of the side effect**. Shortcuts and scripts call
it programmatically; if it also triggered work, every automated registration would fire a job.

### Trigger the existing job — and resolve it by exact name

Firing the scheduler's existing job beats spawning a fresh agent session: the job already
carries its own prompt, its truth-source file, and its delivery setting (`deliver=local`), so
nothing leaks into a chat channel and no context has to be re-explained.

```swift
p.executableURL = URL(fileURLWithPath: hermesBin)
p.arguments = ["cron", "run", jobId, "--accept-hooks"]   // --accept-hooks: no TTY in a GUI process
```

Selection is where this bites. Matching `name.contains("夜巡")` also matched a sibling guard job
named `夜巡守卫` and silently triggered the wrong task; a substring match over a family of
similarly-named jobs will always be ambiguous. Read the jobs JSON and require the **exact** name.
Expose a probe that prints the resolved id, and diff it against the real list *before* wiring the
click:

```bash
App --find-job                                   # job=<id>
hermes cron list | grep -A4 '<id>'               # is that actually the one you meant?
```

Verify the trigger by evidence, not exit code: `hermes cron runs` gains an execution with
`source=direct` (a scheduled run says `source=builtin`), and `hermes cron list` flips the job's
`Repeat:` counter from `0/5` to `1/5`. A process that launched cleanly proves nothing about
whether the scheduler accepted it.

### A user click is the best end-to-end proof

A fresh install writes no state file — that is correct, not a failure. If the history log gains
an entry you did not cause, the user clicked it themselves: quote that as real evidence and do
not wipe or "clean up" the log.

### A menu action that toggles other services: probe real state, stay idempotent

A menu item that stands in for a multi-step ops runbook (start a daemon, flip another app's
config, restart a gateway) must read its state from the system every time it builds the menu —
never from a flag the widget wrote itself:

- config flip → parse the target app's own config file (the `main` field in a `package.json`, a
  plist key) instead of remembering "I set it to X"
- service up → actually `connect()` the port (1 s-timeout `socket` probe), not `pgrep`
- daemon registered → `launchctl list <label>`

Make every action safe to run twice: `launchctl enable …; launchctl bootstrap …` on one line,
`launchctl bootout … 2>/dev/null; launchctl disable …` for the reverse, and skip work that is
already done. A toggle that trusts its own memory will fight the user who flipped it by hand.

Run the sequence on a background queue, collect one line per step, then show a single result
dialog plus a log line. Sequential `Process` calls on the main thread freeze the status item for
the whole run and read as a hang. Give the same state a read-only CLI probe
(`App --service-status` → `mode=… port=… launchd=…`) so the whole thing can be verified without
clicking anything.

### 菜单是同步构建的：状态文字只能读缓存

`showMenu()` 跑在主线程，一次 `curl`（哪怕 `-m 1.5`）或一个慢 `connect()` 就会让点击菜单栏后停顿半秒，用户感觉是「点了没反应」。做法：后台刷一个全局字符串，菜单只读它——`applicationDidFinishLaunching` 里刷一次，`showMenu()` 开头再异步刷一次（**本次菜单用的是上一次的值**，从第二次点击开始就准）。

轮询目标给一个**只回小字段的端点**：菜单栏每隔几秒就问一次，别让它去拉一个返回整段历史的 `/api/state`。为此在服务端加一个 `/api/ping`（会话名 + 条数 + 代际号）比在客户端截断大 JSON 可靠。

### 子菜单里的状态没人看得见 —— 压进父项标题

父项带 `submenu` 时菜单合着只显示父项标题，用户要先悬停或点开才看得到里面那行状态；菜单位置贴着屏幕右边缘时子菜单甚至没地方弹（会向左/向上找空间）。把状态**压缩后拼进父项标题**一次解决两件事：

```swift
let root = NSMenuItem(title: "姐妹群聊 · \(kShort)", action: nil, keyEquivalent: "")  // → 姐妹群聊 · 在线 · 16 条 ›
```

`kShort` 用短文案（「在线 · N 条」/「未运行」），详细版（会话名 + 条数 + 起服命令）仍留在子菜单第一行。好处：不点开就知道要不要点，而且 `screencapture -R` 一张图就能验收。

**别试图用鼠标悬停验子菜单**：`CGWarpMouseCursorPosition` 到父项得靠猜行高（分隔符与内边距让估算偏十几个像素），菜单贴右边缘时子菜单还会换方向，截出来要么没展开、要么被裁掉半边。要么把状态搬进父项标题，要么给同一份状态开一条只读 CLI——探针和菜单读的是**同一个全局变量**，探针绿了就说明菜单里那行有值。

**CLI 探针成对给、且不要互相调用**：一个纯读（`--sisters-status` → `port=8770 up · {...}`）用于验收，一个带动作（`--sisters`，端口不通就先 kickstart 再 `open`）。纯读那个如果顺手去拉服务，验收就会变成「要么拉起了一个不该拉的东西、要么报了个假错」。

菜单项里拉起自己维护的服务用 `launchctl kickstart -k gui/$(id -u) <label>`，从组件自己的进程跑即可（gateway 内那道拦截只管 Hermes 发起的 launchctl，与本组件无关）；顺序是「先探端口 → 不通才 kickstart → 轮询到通 → 再 `open` URL」，拉不起来就弹窗告知手动起法，别静默失败。

### 证明新代码真的在跑：让它留一条外部痕迹

读二进制里的字符串不算证据：`strings` 默认只能抓 ASCII（中文全部漏掉），编译器还会重排/合并常量，同一个 patch 里加的几个中文标题可能一半找得到一半找不到，白恐慌一场。可靠办法是让**启动路径**做一个会写日志的外部动作（比如启动时请求 `127.0.0.1:8788/api/status`），再比对那个服务的 access log 时间戳与本进程 `ps -o lstart=` 是否对齐。日志里有那一行 = 新代码确实在执行。

配套：给新增功能同时开一条只读 CLI（`App --hub-status` / `--hub-rebuild` / `--hub`），不用点鼠标就能验收整条链路。

### AppKit objects must be built on the main thread — a background `NSAlert` aborts the app

把「后台跑完弹结果」写成 `DispatchQueue.global().async { ...; NSAlert().runModal() }` 会直接
SIGABRT（崩溃栈 `NSAlert init → loadNib → NSWindow → NSException`），不是弹窗失败，是整个组件死掉、
菜单栏图标消失。凡是后台任务的 completion 一律経 `DispatchQueue.main.async` 再碰 UI：

```swift
let finish: (Bool, String) -> Void = { ok, msg in
    DispatchQueue.main.async { completion(ok, msg) }
}
```

CLI 路径同理：主线程要 `RunLoop.main.run()` 等主队列回调，否则 `--do-something` 会提前 `exit` 而回调永远不跑。

### Writing inside another app's bundle needs App Management (TCC), not sudo

macOS refuses writes into `/Applications/*.app/Contents/…` with `Operation not permitted` — even
as root. TCC authorises the **calling process**, not the uid, so the only paths that work are the
user granting that exact app under 系统设置 → 隐私与安全性 → App 管理, or the vendor's own
installer doing it. When a menu action needs such a write, detect the failure and name the app to
add; do not retry with `sudo` or route around it. A replaced binary carries a new signature, so if
that write starts failing again after a rebuild, remove and re-add the app in that pane.

## Reporting

- Lead with a **verification table** (`what was checked | result`), every row backed by real
  command output. Never substitute "should work" for a measured result.
- State plainly what you did **not** do because it needs consent (autostart, cron changes,
  anything under local config) and ask before doing it.
- Close with one-line user instructions: what a single click does, what the context menu offers.

## References

- `references/awake-window-pattern.md` — the "user is awake for N minutes" signal pattern, and
  how it interlocks with cron jobs that sleep kills.
- `references/notification-senders.md` — shipping a notification sender: bundle identities,
  head-crop `.icns` generation, CLI contract, macOS 26 authorization behaviour, delivery policy.
