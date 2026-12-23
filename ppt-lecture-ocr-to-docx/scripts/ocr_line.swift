import Foundation
import Vision
import AppKit

// 输出格式：=== <path> ===  然后每行 "height|y|x|text"
let paths = Array(CommandLine.arguments.dropFirst())
for path in paths {
    guard let img = NSImage(contentsOfFile: path),
          let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else {
        print("=== \(path) ===")
        print("[LOAD_FAIL]")
        continue
    }
    let req = VNRecognizeTextRequest()
    req.recognitionLevel = .accurate
    req.recognitionLanguages = ["zh-Hans", "en-US"]
    req.usesLanguageCorrection = false
    do {
        try VNImageRequestHandler(cgImage: cg, options: [:]).perform([req])
    } catch {
        print("=== \(path) ===")
        print("[OCR_FAIL]")
        continue
    }
    let obs = (req.results ?? []).sorted { a, b in
        if abs(a.boundingBox.origin.y - b.boundingBox.origin.y) > 0.012 { return a.boundingBox.origin.y > b.boundingBox.origin.y }
        return a.boundingBox.origin.x < b.boundingBox.origin.x
    }
    print("=== \(path) ===")
    for o in obs {
        guard let c = o.topCandidates(1).first else { continue }
        let s = c.string.trimmingCharacters(in: .whitespacesAndNewlines)
        if s.isEmpty { continue }
        print(String(format: "%.4f|%.4f|%.4f|", o.boundingBox.height,
                     o.boundingBox.origin.y, o.boundingBox.origin.x) + s)
    }
}
