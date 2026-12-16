# Notification-Center Senders

Post notifications from scripts and cron into Notification Center under a named, icon-bearing
identity. Verified on macOS 26 (Tahoe): bundle registration, icon attribution and the
first-run authorization card were confirmed on screen. Actual body delivery requires the user
to approve the sender once.

## osascript vs a real bundle

`osascript -e 'display notification "…" with title "…" subtitle "…"'` needs no setup and no
permission prompt, but the card is attributed to one system-wide app identity with a generic
icon. Fine for feedback the user is watching happen; wrong as soon as the recipient must know
*who* sent it (several agents/personas) or recognise it by icon alone.

## Bundle skeleton

| Info.plist key | why it matters |
|---|---|
| `CFBundleIdentifier` | the key that authorization, `ncprefs` records and grouping all use |
| `CFBundleDisplayName` / `CFBundleName` | the sender name printed on the card |
| `CFBundleIconFile` = `AppIcon` | icon read from `Contents/Resources/AppIcon.icns` |
| `CFBundlePackageType` = `APPL`, `LSUIElement` = `<true/>` | real app, no Dock icon |
| `NSHighResolutionCapable` | otherwise the icon is soft on Retina |

```bash
swiftc -swift-version 5 -O App.swift -o App.app/Contents/MacOS/Notifier
codesign --force --deep --sign - App.app
open -a App.app --args --title "…" --body "…"
```

Ship N identities as N bundles with different identifier / display name / `.icns` and the same
Mach-O copied into each `Contents/MacOS/`. One binary, many faces; each face is approved in
System Settings separately, so confirm the count with the user before fanning out.

## CLI contract for the sender binary

`--title` (sender name) · `--subtitle` · `--body` · `--id` (dedupe key — the same id **replaces**
the card, it does not stack) · `--thread` (groups a series) · `--sound` · `--time-sensitive` ·
`--url` (opened when the card is clicked). Exit codes: 0 posted, 1 add failed, 2 permission
denied, 3 authorization never answered.

Request authorization in `applicationDidFinishLaunching` and post from its completion handler.
Implement `willPresent` returning `[.banner, .list]`, otherwise notifications are swallowed
whenever the app happens to be frontmost. `content.interruptionLevel = .timeSensitive` needs
entitlement support — pass it only where a downgrade is acceptable.

## Head-crop icons from character art

Full-body illustrations crop to an icon by taking a square around the **face**, not blindly the
top quarter — bust framing differs per drawing. Emit every iconset size and let `iconutil` build
the `.icns`:

```python
head = im.crop((x0, y0, x1, y1)).resize((1024, 1024), Image.LANCZOS)
# 16/32/128/256/512 + @2x saved as AppIcon.iconset/icon_<n>x<n>.png
# iconutil -c icns AppIcon.iconset -o AppIcon.icns
```

Flatten onto white before writing the iconset — transparent PNGs pick up a dark halo in the
notification card. Look at the crop with `vision_analyze` before compiling; an off-centre face
is obvious to the user and invisible in code.

## First-run authorization on macOS 26

The first post does **not** produce a dialog. It produces a notification-style card carrying the
app's own icon and name, with system placeholder copy ("通知可能包括提醒、声音和图标标记") instead of
your body, and the app stays resident because the authorization callback never fires. That card
is not the message; the real message appears only after approval in
系统设置 → 通知 → <sender name>.

- Placeholder body ≠ broken build. Check the send-side state before re-engineering anything.
- One probe, then tell the user exactly where to click. Do not retry-loop while it waits.
- Clean up explicitly with `pgrep -f 'App.app/Contents/MacOS/'` + kill; a watchdog scheduled by
  `DispatchQueue.main.asyncAfter` may not fire while the request is pending.
- `plutil -p ~/Library/Preferences/com.apple.ncprefs.plist | grep <bundle-id>` shows whether the
  sender is registered; absence means "not yet allowed", not "broken".

## Delivery policy

Notification Center is a glance surface, not a log — entries do not survive a restart and the
visible history is short. Mirror every message into a dated `md`/`jsonl` archive and point the
card at it (`--url file://…`), then the card only has to win a two-second glance.

Three presentation levels exist, and two knobs control them: `content.interruptionLevel`
(`.passive` = Notification Center only, `.active` = banner that slides away; `.timeSensitive`
needs entitlement support) and `content.sound`. Map them at the CLI layer so a `--kind` flag
picks the pair:

| level | setting | used for |
|---|---|---|
| silent | `.passive`, `sound = nil` | Notification Center only, no banner |
| banner | `.active`, `sound = nil` | slides in, dismisses itself |
| alert | `.active`, sound on | something is broken, or a decision is required |

**This machine's owner wants every kind at `banner` +全程静音** (no sound at any level, ever) —
sender types that were silent (routine runs, chatter, a daily quote) were promoted to banner on
request. Keep the default at banner and provide `--level passive` as the one-flag escape hatch
when a single send should not interrupt. Standing preference beats the generic "keep routine
chatter silent" advice above.

**Prove the level actually changed — the mapping is invisible until you look.** Level edits fail
silently in two ways: the flag never reaches the binary (a CLI wrapper that drops `--level`), or
`willPresent` returns `[.list]` and suppresses banners for the frontmost app. Test both档 in one
shot, because the banner lives only a few seconds:

```bash
python3 notify.py --from <sender> --kind <kind> --title "通知通道自测" \
        --body "…" --no-throttle && sleep 1.2 \
  && screencapture -x -R0,0,1800,700 /tmp/notif.png
```

Then `vision_analyze` the file and ask concretely whether a banner is present and what title and
body it shows. A silent level that produces no banner and a banner level that produces one is the
only acceptable evidence; "the code sets .active" is not. If neither shows, check 系统设置 → 通知
→ <sender> — the per-app style can still swallow `.active`.

Rules that keep this from turning into spam:

- **Quiet hours beat levels.** Outside waking hours drop everything except alerts and fold it
  into one digest at the start of the day.
- **Dedupe by topic, not just by id.** One card per sender+topic per ~30 min; a job that fires
  every few minutes must update its existing card, never add another.
- **Nothing private in the body.** The card is readable on the lock screen: no DM text, no other
  people's pages, no paths or credentials. Link to it instead.
- **Clicking must land somewhere.** A card that opens nothing teaches the user to dismiss without
  reading; attach a file or URL to every message.


- **Quiet hours beat levels.** Outside waking hours drop everything except alerts and fold it
  into one digest at the start of the day.
- **Dedupe by topic, not just by id.** One card per sender+topic per ~30 min; a job that fires
  every few minutes must update its existing card, never add another.
- **Nothing private in the body.** The card is readable on the lock screen: no DM text, no other
  people's pages, no paths or credentials. Link to it instead.
- **Clicking must land somewhere.** A card that opens nothing teaches the user to dismiss without
  reading; attach a file or URL to every message.

This machine's owner asked for agent chatter, digests and progress here rather than in chat or
WeChat — that is consistent with the standing no-push-to-messaging preference, so treat
Notification Center as the sanctioned channel, with the default level at banner as stated above.
