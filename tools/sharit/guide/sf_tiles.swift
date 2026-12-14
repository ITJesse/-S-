// -=S=- guide: draws each SF Symbol the icon map names as a dark rounded tile (72 px PNG).
// Usage: swift sf_tiles.swift <names.txt> <out folder>   (macOS only)
import AppKit
let args = CommandLine.arguments
let names = try! String(contentsOfFile: args[1], encoding: .utf8).split(separator: "\n").map(String.init)
let outDir = args[2]
try? FileManager.default.createDirectory(atPath: outDir, withIntermediateDirectories: true)
for n in names {
  let cfg = NSImage.SymbolConfiguration(pointSize: 40, weight: .medium)
  guard let img = NSImage(systemSymbolName: n, accessibilityDescription: nil)?.withSymbolConfiguration(cfg) else { print("MISSING", n); continue }
  let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: 72, pixelsHigh: 72, bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
  NSGraphicsContext.saveGraphicsState()
  NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep)
  // glyph layer
  let glyph = NSImage(size: NSSize(width: 72, height: 72))
  glyph.lockFocus()
  let s = img.size; let scale = min(44/s.width, 44/s.height)
  let w = s.width*scale, h = s.height*scale
  let r = NSRect(x: (72-w)/2, y: (72-h)/2, width: w, height: h)
  img.draw(in: r); NSColor(white: 0.93, alpha: 1).set(); r.fill(using: .sourceAtop)
  glyph.unlockFocus()
  NSColor(red: 0.17, green: 0.17, blue: 0.18, alpha: 1).set()
  NSBezierPath(roundedRect: NSRect(x: 0, y: 0, width: 72, height: 72), xRadius: 16, yRadius: 16).fill()
  glyph.draw(in: NSRect(x: 0, y: 0, width: 72, height: 72))
  NSGraphicsContext.restoreGraphicsState()
  try! rep.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: "\(outDir)/\(n).png"))
}
print("done")
