import AVFoundation
import Photos
import UIKit
import WebKit

final class WebController: UIViewController, WKNavigationDelegate, WKUIDelegate, WKScriptMessageHandler, AVSpeechSynthesizerDelegate {
    private var web: WKWebView!
    private let tts = AVSpeechSynthesizer()
    private var pending: String?
    private var errorView: UIView?

    /// 안드로이드 앱과 같은 이름(DentiApp)의 기능을 웹 화면에 만들어 줍니다
    private static func bridge() -> String {
        """
        (function(){var p=function(n,a){window.webkit.messageHandlers.dc.postMessage({n:n,a:a||[]})};window.__dcInfo=\(quote(Store.info));
        window.DentiApp={platform:'ios',notifInfo:function(){return window.__dcInfo},saveImage:function(d,n){p('saveImage',[d,n||'']);return true}};
        ['speak','stop','setIdentity','setReminders','setClinicPhone','setLive','askNotif','askBattery','testNotif','clearMsg','retry'].forEach(function(n){window.DentiApp[n]=function(){p(n,[].slice.call(arguments))}});})();
        """
    }

    static func quote(_ s: String) -> String {
        let d = try? JSONSerialization.data(withJSONObject: s, options: .fragmentsAllowed)
        return d.flatMap { String(data: $0, encoding: .utf8) } ?? "\"\""
    }

    override func loadView() {
        let c = WKWebViewConfiguration()
        c.allowsInlineMediaPlayback = true
        c.mediaTypesRequiringUserActionForPlayback = []
        c.applicationNameForUserAgent = "DentiCheckApp/1.4 (iOS)"
        c.limitsNavigationsToAppBoundDomains = true // 우리 주소만 열고, 오프라인 저장(서비스 워커)을 쓸 수 있게 함
        c.userContentController.add(self, name: "dc")
        c.userContentController.addUserScript(WKUserScript(source: Self.bridge(), injectionTime: .atDocumentStart, forMainFrameOnly: true))
        web = WKWebView(frame: .zero, configuration: c)
        web.navigationDelegate = self
        web.uiDelegate = self
        web.isOpaque = false
        web.backgroundColor = UIColor(named: "Brand")
        web.scrollView.contentInsetAdjustmentBehavior = .never
        view = web
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        tts.delegate = self
        web.load(URLRequest(url: pending.flatMap { URL(string: $0, relativeTo: Conf.home) } ?? Conf.home))
        pending = nil
    }

    func js(_ s: String) { if isViewLoaded { web.evaluateJavaScript(s, completionHandler: nil) } }

    /// 등록 링크를 엽니다
    func open(_ query: String) {
        guard isViewLoaded, let u = URL(string: query, relativeTo: Conf.home) else { pending = query; return }
        web.load(URLRequest(url: u))
    }

    /// 알림을 눌렀을 때 해당 화면으로 갑니다. 앱이 막 켜지는 중이면 주소로 전달합니다
    func go(tab: String) {
        guard Conf.tabs.contains(tab) else { return }
        guard isViewLoaded, web.url != nil, !web.isLoading else { open("?tab=" + tab); return }
        web.evaluateJavaScript("window.dcTab?(dcTab('\(tab)'),1):0") { [weak self] v, _ in if (v as? Int) != 1 { self?.open("?tab=" + tab) } }
    }

    /// 앱으로 돌아왔을 때: 알림 허용 상태와 새 메시지를 바로 확인
    func active() {
        refreshInfo()
        js("window.dcPoke&&dcPoke()")
    }

    private func refreshInfo() {
        Notif.refreshInfo { [weak self] in self?.js("window.__dcInfo=\(Self.quote(Store.info));window.dcNotif&&dcNotif()") }
    }

    override var preferredStatusBarStyle: UIStatusBarStyle { .darkContent }

    // MARK: 웹 화면이 부르는 기능

    func userContentController(_ u: WKUserContentController, didReceive m: WKScriptMessage) {
        guard m.frameInfo.isMainFrame, m.frameInfo.securityOrigin.host == Conf.host,
              let b = m.body as? [String: Any], let n = b["n"] as? String else { return }
        let a = b["a"] as? [Any] ?? [], s = { (i: Int) in i < a.count ? a[i] as? String ?? "" : "" }
        switch n {
        case "speak":
            try? AVAudioSession.sharedInstance().setCategory(.playback, options: [.duckOthers])
            tts.stopSpeaking(at: .immediate)
            let x = AVSpeechUtterance(string: s(0))
            x.voice = AVSpeechSynthesisVoice.speechVoices().filter { $0.language == "ko-KR" }.max { $0.quality.rawValue < $1.quality.rawValue } ?? AVSpeechSynthesisVoice(language: "ko-KR")
            x.rate = AVSpeechUtteranceDefaultSpeechRate * 0.92
            tts.speak(x)
        case "stop":
            tts.stopSpeaking(at: .immediate)
        case "setIdentity":
            if s(0) != Store.code || s(1) != Store.pid { Store.noted = []; Notif.center.removeAllDeliveredNotifications() }
            Store.code = s(0); Store.pid = s(1); Store.clinic = s(2)
        case "setReminders":
            let json = s(0)
            Notif.schedule(json)
            if json != "[]", !Store.pid.isEmpty, !Store.asked { Notif.ask(force: false) { [weak self] in self?.refreshInfo() } }
        case "setClinicPhone":
            Store.phone = s(0)
        case "askNotif":
            Notif.ask(force: true) { [weak self] in self?.refreshInfo() }
        case "testNotif":
            Notif.post(id: "test", title: Store.clinic.isEmpty ? "담당 병원" : Store.clinic, body: "시험 알림이에요. 병원 메시지가 오면 이렇게 알려 드려요.", kind: "msg")
        case "clearMsg":
            Notif.center.getDeliveredNotifications { l in
                Notif.center.removeDeliveredNotifications(withIdentifiers: l.map { $0.request.identifier }.filter { $0.hasPrefix("m-") })
            }
        case "saveImage":
            guard let i = s(0).firstIndex(of: ","), let d = Data(base64Encoded: String(s(0)[s(0).index(after: i)...])) else { saved(false); return }
            PHPhotoLibrary.requestAuthorization(for: .addOnly) { [weak self] st in
                guard st == .authorized || st == .limited else { self?.saved(false); return }
                PHPhotoLibrary.shared().performChanges({ PHAssetCreationRequest.forAsset().addResource(with: .photo, data: d, options: nil) }) { ok, _ in self?.saved(ok) }
            }
        case "retry":
            retry()
        default:
            break // setLive, askBattery: 아이폰에는 해당 기능이 없음
        }
    }

    private func saved(_ ok: Bool) { DispatchQueue.main.async { self.js("window.dcSaved&&dcSaved(\(ok))") } }

    func speechSynthesizer(_ s: AVSpeechSynthesizer, didFinish u: AVSpeechUtterance) {
        if !s.isSpeaking { js("window.dcSpoken&&dcSpoken()") }
        try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
    }

    // MARK: 화면 이동

    private func ours(_ u: URL) -> Bool { u.scheme == Conf.home.scheme && u.host == Conf.host && u.path.hasPrefix("/denticheck/") }

    func webView(_ w: WKWebView, decidePolicyFor a: WKNavigationAction, decisionHandler done: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let u = a.request.url else { done(.cancel); return }
        if ours(u) || u.scheme == "about" || u.scheme == "blob" || a.targetFrame?.isMainFrame == false { done(.allow); return }
        if ["https", "http", "tel", "sms", "mailto"].contains(u.scheme ?? "") { UIApplication.shared.open(u) }
        done(.cancel)
    }

    func webView(_ w: WKWebView, createWebViewWith c: WKWebViewConfiguration, for a: WKNavigationAction, windowFeatures f: WKWindowFeatures) -> WKWebView? {
        if let u = a.request.url { if ours(u) { w.load(a.request) } else { UIApplication.shared.open(u) } }
        return nil
    }

    func webView(_ w: WKWebView, didFinish n: WKNavigation!) {
        errorView?.removeFromSuperview()
        errorView = nil
        w.backgroundColor = UIColor(red: 0.95, green: 0.953, blue: 0.98, alpha: 1)
        refreshInfo()
    }

    func webView(_ w: WKWebView, didFailProvisionalNavigation n: WKNavigation!, withError e: Error) {
        let x = e as NSError
        if x.code == NSURLErrorCancelled || x.code == 102 { return }
        NSLog("DC load error %@", x)
        showError()
    }

    func webViewWebContentProcessDidTerminate(_ w: WKWebView) { w.reload() }

    /// 등록 QR을 찍을 때만, 우리 화면에서 부른 카메라만 허용합니다 (휴대폰의 카메라 허용 창은 따로 뜸)
    func webView(_ w: WKWebView, requestMediaCapturePermissionFor o: WKSecurityOrigin, initiatedByFrame f: WKFrameInfo, type: WKMediaCaptureType,
                 decisionHandler done: @escaping (WKPermissionDecision) -> Void) {
        done(type == .camera && f.isMainFrame && o.host == Conf.host ? .grant : .deny)
    }

    func webView(_ w: WKWebView, runJavaScriptAlertPanelWithMessage m: String, initiatedByFrame f: WKFrameInfo, completionHandler done: @escaping () -> Void) {
        let a = UIAlertController(title: nil, message: m, preferredStyle: .alert)
        a.addAction(UIAlertAction(title: "확인", style: .default) { _ in done() })
        present(a, animated: true)
    }

    @objc private func retry() { web.load(URLRequest(url: web.url ?? Conf.home)) }

    private func showError() {
        guard errorView == nil else { return }
        let v = UIView(frame: view.bounds)
        v.autoresizingMask = [.flexibleWidth, .flexibleHeight]
        v.backgroundColor = .white
        let t = UILabel()
        t.text = "인터넷에 연결할 수 없어요"
        t.font = .systemFont(ofSize: 24, weight: .bold)
        let d = UILabel()
        d.text = "와이파이나 데이터가 켜져 있는지 확인해 주세요.\n급한 증상은 병원이나 119에 바로 전화하세요."
        d.font = .systemFont(ofSize: 17)
        d.numberOfLines = 0
        d.textAlignment = .center
        let b = UIButton(type: .system)
        b.setTitle("다시 열기", for: .normal)
        b.titleLabel?.font = .systemFont(ofSize: 20, weight: .bold)
        b.setTitleColor(.white, for: .normal)
        b.backgroundColor = UIColor(named: "Brand")
        b.layer.cornerRadius = 14
        b.addTarget(self, action: #selector(retry), for: .touchUpInside)
        let s = UIStackView(arrangedSubviews: [t, d, b])
        s.axis = .vertical
        s.spacing = 16
        s.translatesAutoresizingMaskIntoConstraints = false
        t.textAlignment = .center
        v.addSubview(s)
        view.addSubview(v)
        NSLayoutConstraint.activate([s.centerYAnchor.constraint(equalTo: v.centerYAnchor), s.leadingAnchor.constraint(equalTo: v.leadingAnchor, constant: 24),
                                     s.trailingAnchor.constraint(equalTo: v.trailingAnchor, constant: -24), b.heightAnchor.constraint(equalToConstant: 60)])
        errorView = v
    }
}
