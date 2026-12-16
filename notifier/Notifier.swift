// 姐妹信使 —— 命令行把通知投进 macOS 通知中心（每个姐妹一个身份/头像）。
// 编译: swiftc -swift-version 5 -O -o Notifier.app/Contents/MacOS/Notifier Notifier.swift
//
// 发通知:
//   Notifier --title "小鲸鱼" --subtitle "夜巡" --body "..." [--level passive|active|alert]
//            [--id dedupe-key] [--thread 夜巡] [--url "file:///..."] [--actions like,dislike|approve,hold]
//   Notifier --payload /path/to/payload.json      # 也可把上述字段放 JSON 里传（notify.py 走这条）
// 退出码: 0 已投递 / 1 投递出错 / 2 权限被拒 / 3 等授权超时
//
// 点击通知 / 点按钮时会被系统唤起（无参数启动），此时只写 feedback.jsonl，不再发通知。
import Cocoa
import UserNotifications

let hermesHome: String = {
    if let h = ProcessInfo.processInfo.environment["HERMES_HOME"], !h.isEmpty { return h }
    return (NSHomeDirectory() as NSString).appendingPathComponent(".hermes")
}()
let feedbackDir = (hermesHome as NSString).appendingPathComponent("notifier")
let feedbackPath = (feedbackDir as NSString).appendingPathComponent("feedback.jsonl")

func arg(_ name: String) -> String? {
    let a = CommandLine.arguments
    guard let i = a.firstIndex(of: "--" + name), i + 1 < a.count else { return nil }
    return a[i + 1]
}

func logFeedback(_ dict: [String: Any]) {
    guard let data = try? JSONSerialization.data(withJSONObject: dict),
          let line = String(data: data, encoding: .utf8) else { return }
    let url = URL(fileURLWithPath: feedbackPath)
    try? FileManager.default.createDirectory(atPath: feedbackDir, withIntermediateDirectories: true)
    if let h = try? FileHandle(forWritingTo: url) {
        h.seekToEndOfFile()
        h.write((line + "\n").data(using: .utf8)!)
        try? h.close()
    } else {
        try? (line + "\n").write(to: url, atomically: true, encoding: .utf8)
    }
}

final class D: NSObject, NSApplicationDelegate, UNUserNotificationCenterDelegate {
    var watchdog: DispatchWorkItem?

    func applicationDidFinishLaunching(_ n: Notification) {
        let c = UNUserNotificationCenter.current()
        c.delegate = self
        registerCategories(c)

        // 无参数 = 被通知点击唤起：只等 delegate 回调
        if CommandLine.arguments.count <= 1 {
            DispatchQueue.main.asyncAfter(deadline: .now() + 8) { exit(0) }
            return
        }
        send()
    }

    func registerCategories(_ c: UNUserNotificationCenter) {
        let like = UNNotificationAction(identifier: "like", title: "👍 有用", options: [])
        let dislike = UNNotificationAction(identifier: "dislike", title: "👎 算了", options: [])
        let approve = UNNotificationAction(identifier: "approve", title: "批准", options: [])
        let hold = UNNotificationAction(identifier: "hold", title: "等等", options: [])
        c.setNotificationCategories([
            UNNotificationCategory(identifier: "feedback", actions: [like, dislike],
                                   intentIdentifiers: [], options: []),
            UNNotificationCategory(identifier: "ask", actions: [approve, hold],
                                   intentIdentifiers: [], options: []),
        ])
    }

    func send() {
        var payload: [String: Any] = [:]
        if let pp = arg("payload"),
           let data = FileManager.default.contents(atPath: pp),
           let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any] {
            payload = obj
        }
        func val(_ key: String) -> String? {
            if let v = payload[key] as? String, !v.isEmpty { return v }
            return arg(key)
        }
        let title = val("title") ?? "姐妹"
        let body = val("body") ?? ""
        let id = val("id") ?? UUID().uuidString
        let level = val("level") ?? "passive"
        let actions = val("actions")

        let content = UNMutableNotificationContent()
        content.title = title
        if let s = val("subtitle"), !s.isEmpty { content.subtitle = s }
        content.body = body
        content.threadIdentifier = val("thread") ?? title
        var info: [String: Any] = [:]
        if let u = val("url") { info["url"] = u }
        content.userInfo = info
        content.sound = nil                       // 主人定：全程静音
        if #available(macOS 12.0, *) {
            switch level {
            case "active", "alert": content.interruptionLevel = .active
            default:                content.interruptionLevel = .passive  // 只进通知中心，不出横幅
            }
        }
        if let a = actions {
            content.categoryIdentifier = a.contains("approve") ? "ask" : "feedback"
        }

        let center = UNUserNotificationCenter.current()
        center.getNotificationSettings { s in
            switch s.authorizationStatus {
            case .notDetermined:
                center.requestAuthorization(options: [.alert, .sound]) { ok, err in
                    ok ? self.deliver(content, id) : self.bail(2, "DENIED \(err?.localizedDescription ?? "")")
                }
            case .denied:
                self.bail(2, "DENIED(previously) — 系统设置 → 通知 里打开这个 app")
            default:
                self.deliver(content, id)
            }
        }

        let w = DispatchWorkItem { self.bail(3, "TIMEOUT waiting for authorization") }
        watchdog = w
        DispatchQueue.main.asyncAfter(deadline: .now() + 90, execute: w)
    }

    func deliver(_ content: UNMutableNotificationContent, _ id: String) {
        watchdog?.cancel()
        let req = UNNotificationRequest(identifier: id, content: content, trigger: nil)
        UNUserNotificationCenter.current().add(req) { e in
            if let e = e { self.bail(1, "ERR \(e.localizedDescription)") }
            print("OK \(id)")
            DispatchQueue.main.asyncAfter(deadline: .now() + 1.2) { exit(0) }
        }
    }

    func bail(_ code: Int32, _ msg: String) {
        FileHandle.standardError.write((msg + "\n").data(using: .utf8)!)
        exit(code)
    }

    func userNotificationCenter(_ c: UNUserNotificationCenter,
                                didReceive r: UNNotificationResponse,
                                withCompletionHandler h: @escaping () -> Void) {
        let action = r.actionIdentifier
        let info = r.notification.request.content.userInfo
        if action == "like" || action == "dislike" || action == "approve" || action == "hold" {
            logFeedback([
                "ts": ISO8601DateFormatter().string(from: Date()),
                "id": r.notification.request.identifier,
                "title": r.notification.request.content.title,
                "action": action,
            ])
        } else if action == UNNotificationDefaultActionIdentifier {
            if let u = info["url"] as? String, let url = URL(string: u) {
                NSWorkspace.shared.open(url)
            }
            logFeedback([
                "ts": ISO8601DateFormatter().string(from: Date()),
                "id": r.notification.request.identifier,
                "title": r.notification.request.content.title,
                "action": "open",
            ])
        }
        h()
        exit(0)
    }

    func userNotificationCenter(_ c: UNUserNotificationCenter,
                                willPresent n: UNNotification,
                                withCompletionHandler h: @escaping (UNNotificationPresentationOptions) -> Void) {
        h([.list])   // 自己在前台也只进中心，不弹横幅
    }
}

let app = NSApplication.shared
app.setActivationPolicy(.accessory)
let d = D()
app.delegate = d
app.run()
