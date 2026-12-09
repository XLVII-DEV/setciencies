// Headless WebKit (Safari's engine) DOM dump for tests/test_browser.py on macOS without Chrome.
// Usage: swift tests/webkit_dump.swift <file.html> [wait_seconds]
// Loads the page from file:// (like a student opening the guide), waits for async work,
// then prints document.documentElement.outerHTML to stdout.
import AppKit
import WebKit

final class Dumper: NSObject, WKNavigationDelegate {
    let wait: Double
    init(wait: Double) { self.wait = wait }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        DispatchQueue.main.asyncAfter(deadline: .now() + wait) {
            webView.evaluateJavaScript("document.documentElement.outerHTML") { result, error in
                if let html = result as? String {
                    FileHandle.standardOutput.write(html.data(using: .utf8)!)
                    exit(0)
                }
                FileHandle.standardError.write("evaluateJavaScript failed: \(String(describing: error))\n".data(using: .utf8)!)
                exit(2)
            }
        }
    }

    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
        FileHandle.standardError.write("navigation failed: \(error)\n".data(using: .utf8)!)
        exit(3)
    }
}

let args = CommandLine.arguments
guard args.count >= 2 else {
    FileHandle.standardError.write("usage: webkit_dump.swift <file.html> [wait_seconds]\n".data(using: .utf8)!)
    exit(64)
}
let url = URL(fileURLWithPath: args[1]).absoluteURL
let wait = args.count >= 3 ? Double(args[2]) ?? 1.5 : 1.5

let app = NSApplication.shared
app.setActivationPolicy(.prohibited)
let webView = WKWebView(frame: NSRect(x: 0, y: 0, width: 1200, height: 900), configuration: WKWebViewConfiguration())
let dumper = Dumper(wait: wait)
webView.navigationDelegate = dumper
webView.loadFileURL(url, allowingReadAccessTo: url.deletingLastPathComponent())
DispatchQueue.main.asyncAfter(deadline: .now() + 30) {
    FileHandle.standardError.write("timeout\n".data(using: .utf8)!)
    exit(4)
}
app.run()
