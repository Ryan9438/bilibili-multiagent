// 把「系统设置 → 通知 → 某 app」里的「允许通知」开关按一下。
// 用法: swift toggle_notif.swift <SystemSettings pid> [--on|--off|--toggle]
// 靠 AX 找 AXCheckBox（label/description = allow-notifications），不依赖截图坐标。
import Cocoa

func attr(_ e: AXUIElement, _ name: String) -> AnyObject? {
    var v: AnyObject?
    let r = AXUIElementCopyAttributeValue(e, name as CFString, &v)
    return r == .success ? v : nil
}

func str(_ e: AXUIElement, _ name: String) -> String {
    return (attr(e, name) as? String) ?? ""
}

func findCheckbox(_ e: AXUIElement, depth: Int = 0) -> (AXUIElement, Int)? {
    let role = str(e, kAXRoleAttribute)
    let label = str(e, kAXDescriptionAttribute) + "|" + str(e, kAXTitleAttribute) + "|" + str(e, kAXIdentifierAttribute)
    if role == "AXCheckBox" && label.lowercased().contains("allow-notification") {
        let v = attr(e, kAXValueAttribute) as? Int ?? -1
        return (e, v)
    }
    guard depth < 40, let kids = attr(e, kAXChildrenAttribute) as? [AXUIElement] else { return nil }
    for k in kids {
        if let hit = findCheckbox(k, depth: depth + 1) { return hit }
    }
    return nil
}

let args = CommandLine.arguments
guard args.count >= 2, let pid = pid_t(args[1]) else {
    print("usage: toggle_notif.swift <pid> [--on|--off|--toggle]")
    exit(4)
}
let want = args.count >= 3 ? args[2] : "--toggle"

let appEl = AXUIElementCreateApplication(pid)
guard let win = attr(appEl, kAXWindowsAttribute) as? [AXUIElement], let w = win.first else {
    print("NO_WINDOW")
    exit(3)
}
let title = str(w, kAXTitleAttribute)
guard let (box, value) = findCheckbox(w) else {
    print("NOT_FOUND window=\(title)")
    exit(3)
}
let isOn = value == 1
if (want == "--on" && !isOn) || (want == "--off" && isOn) || want == "--toggle" {
    let r = AXUIElementPerformAction(box, kAXPressAction as CFString)
    print(r == .success ? "PRESSED window=\(title) was=\(isOn ? 1 : 0)" : "PRESS_FAILED \(r.rawValue) window=\(title)")
} else {
    print("ALREADY window=\(title) value=\(isOn ? 1 : 0)")
}
