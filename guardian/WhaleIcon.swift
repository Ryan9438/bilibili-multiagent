//
//  WhaleIcon.swift
//  菜单栏用的 DeepSeek 鲸鱼图标（蓝色大肥鱼 · 小鲸鱼的自画像）
//
//  形状来源：DeepSeek 官方 logo 的 SVG path（取自 lobehub icons 图标库），
//  按图形实际 bbox 裁切后渲染成 130x96 的 PNG 内嵌 -- 这样单文件自包含，
//  不依赖 .app 里额外的 Resources 目录，重编时不会丢图标。
//  裁切是为了让 16pt 的设定真的等于 16pt 图形高度，而不是被正方形画布吃掉边距。
//  isTemplate = true 让系统按菜单栏深浅自动反色、点击时自动变白。
//
import AppKit

private let kWhalePNGParts: [String] = [
    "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",
]

/// 菜单栏鲸鱼图标（模板图，自动适配深浅色与高亮）
/// - Parameter height: 图形视觉高度（pt）。宽按原图比例自动算（约 1.35:1）
func whaleMenuIcon(height: CGFloat = 16) -> NSImage {
    guard let data = Data(base64Encoded: kWhalePNGParts.joined()),
          let img = NSImage(data: data), img.size.height > 0 else {
        return NSImage(size: NSSize(width: height, height: height))
    }
    let ratio = img.size.width / img.size.height
    img.size = NSSize(width: height * ratio, height: height)
    img.isTemplate = true
    return img
}
