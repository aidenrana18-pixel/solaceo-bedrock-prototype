// macOS WebKit smoke test. The only server is the isolated scripted preview.
import AppKit
import WebKit

let app = NSApplication.shared
app.setActivationPolicy(.prohibited)
let server = Process()
server.executableURL = URL(fileURLWithPath: ProcessInfo.processInfo.environment["PYTHON"] ?? (FileManager.default.currentDirectoryPath + "/.venv/bin/python"))
server.arguments = ["-m", "scripts.hazel_model_free"]
var env = ProcessInfo.processInfo.environment
env["HAZEL_NO_OPEN"] = "1"
server.environment = env
let output = Pipe()
server.standardOutput = output
try server.run()
func finish(_ code: Int32, _ message: String) -> Never {
    print(message)
    if server.isRunning { server.terminate() }
    exit(code)
}
var log = ""
while !log.contains("/hazel/\n") {
    let data = output.fileHandleForReading.availableData
    if data.isEmpty { finish(1, "Scripted preview did not start") }
    log += String(decoding: data, as: UTF8.self)
}
guard let address = log.split(separator:"\n").last,
      let url = URL(string:String(address)), url.host == "127.0.0.1" else {
    finish(1,"Expected local preview")
}
class Check: NSObject, WKNavigationDelegate {
    func webView(_ view: WKWebView, didFinish navigation: WKNavigation!) {
        let test = """
        if (!document.title.includes('No models')) return 'wrong preview'
        if (!document.querySelector('#scene canvas')) return 'canvas unavailable'
        const input = document.querySelector('#q')
        const form = document.querySelector('#form')
        const send = async text => {
          input.value = text
          form.requestSubmit()
          for (let i=0;i<75;i++) {
            const bubble = document.querySelector('#msgs .bot:last-child')
            if (bubble && !bubble.classList.contains('pending')) return bubble.textContent
            await new Promise(done=>setTimeout(done,100))
          }
          return 'timeout'
        }
        document.querySelector('.plus').click()
        if (!document.querySelector('#options').open) return 'options unavailable'
        const box = document.querySelector('#motion')
        if (!box.checked) box.click()
        document.querySelector('#closeOptions').click()
        if (await send('Just listen. No questions.') !== "I'm listening.") return 'listening failed'
        if (await send('Write a text asking to join them.') !== 'Could I join you next time?') return 'draft failed'
        return 'passed'
        """
        view.callAsyncJavaScript(test, arguments: [:], in: nil, in: .page) { result in
            switch result {
            case .success(let value):
                let status = value as? String ?? "no result"
                finish(status == "passed" ? 0 : 1,"WebKit scripted preview "+status)
            case .failure(let error): finish(1, error.localizedDescription)
            }
        }
    }
}
let configuration = WKWebViewConfiguration()
configuration.websiteDataStore = .nonPersistent()
let page = WKWebView(frame:NSRect(x:0,y:0,width:390,height:844), configuration: configuration)
let check = Check()
page.navigationDelegate = check
page.load(URLRequest(url:url))
DispatchQueue.main.asyncAfter(deadline:.now()+25) { finish(1, "WebKit timed out") }
app.run()
