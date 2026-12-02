// OCR fallback for scanned PDFs on macOS (no installs: PDFKit + Vision).
// Usage: swift scripts/ocr_macos.swift input.pdf [lang=es-ES] > output.md
import PDFKit
import Vision
import AppKit

let args = CommandLine.arguments
guard args.count >= 2, let doc = PDFDocument(url: URL(fileURLWithPath: args[1])) else {
    FileHandle.standardError.write("Usage: swift ocr_macos.swift input.pdf [lang]\n".data(using: .utf8)!)
    exit(1)
}
let lang = args.count >= 3 ? args[2] : "es-ES"
for i in 0..<doc.pageCount {
    guard let page = doc.page(at: i) else { continue }
    let box = page.bounds(for: .mediaBox)
    let img = page.thumbnail(of: NSSize(width: box.width * 2.5, height: box.height * 2.5), for: .mediaBox)
    var rect = CGRect(origin: .zero, size: img.size)
    guard let cg = img.cgImage(forProposedRect: &rect, context: nil, hints: nil) else { continue }
    let req = VNRecognizeTextRequest()
    req.recognitionLanguages = [lang]
    req.recognitionLevel = .accurate
    try? VNImageRequestHandler(cgImage: cg).perform([req])
    print("\n<!-- page \(i + 1) -->")
    for obs in req.results ?? [] {
        if let s = obs.topCandidates(1).first?.string { print(s) }
    }
}
