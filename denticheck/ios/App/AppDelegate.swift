import BackgroundTasks
import UIKit
import UserNotifications

/// 덴티체크 환자 앱 (아이폰). 웹 환자 앱을 보여 주고, 알림·카메라·음성·사진첩을 휴대폰 기능으로 연결합니다.
enum Conf {
    /// 시험할 때만(DEBUG) 가짜 서버 주소로 바꿀 수 있습니다
    static let test: String? = {
        #if DEBUG
        return ProcessInfo.processInfo.environment["DC_BASE"]
        #else
        return nil
        #endif
    }()
    static let fast: Bool = {
        #if DEBUG
        return ProcessInfo.processInfo.environment["DC_FAST"] != nil
        #else
        return false
        #endif
    }()
    static let site = test ?? "https://toegeunads.github.io"
    static let server = test ?? "https://denticheak-pilot-default-rtdb.asia-southeast1.firebasedatabase.app"
    static let home = URL(string: site + "/denticheck/patient/")!
    static let host = home.host!
    static let tabs: Set<String> = ["home", "recover", "log", "msg", "card", "clinic", "settings"]
}

@main
final class AppDelegate: UIResponder, UIApplicationDelegate, UNUserNotificationCenterDelegate {
    let web = WebController()

    func application(_ app: UIApplication, didFinishLaunchingWithOptions opts: [UIApplication.LaunchOptionsKey: Any]?) -> Bool {
        let c = UNUserNotificationCenter.current()
        c.delegate = self
        Notif.categories()
        BGTaskScheduler.shared.register(forTaskWithIdentifier: Msgs.task, using: .main) { t in
            Msgs.scheduleRefresh()
            t.expirationHandler = { t.setTaskCompleted(success: false) }
            Msgs.check { t.setTaskCompleted(success: true) }
        }
        return true
    }

    func application(_ app: UIApplication, configurationForConnecting s: UISceneSession, options: UIScene.ConnectionOptions) -> UISceneConfiguration {
        let c = UISceneConfiguration(name: nil, sessionRole: s.role)
        c.delegateClass = SceneDelegate.self
        return c
    }

    // MARK: 알림

    func userNotificationCenter(_ c: UNUserNotificationCenter, willPresent n: UNNotification,
                                withCompletionHandler done: @escaping (UNNotificationPresentationOptions) -> Void) {
        let test = n.request.identifier == "test"
        done(n.request.content.threadIdentifier == "clinic" && !test ? [] : [.banner, .sound, .list]) // 앱 안에서는 화면의 메시지 창이 알려 줌
    }

    func userNotificationCenter(_ c: UNUserNotificationCenter, didReceive r: UNNotificationResponse, withCompletionHandler done: @escaping () -> Void) {
        let n = r.notification.request
        switch r.actionIdentifier {
        case "REPLY":
            let text = (r as? UNTextInputNotificationResponse)?.userText ?? ""
            Msgs.reply(text) { ok in
                if !ok { Notif.post(id: "fail", title: "답장을 보내지 못했어요", body: "눌러서 앱에서 다시 보내 주세요: " + text, kind: "msg") }
                done()
            }
            return
        case "LATER":
            Notif.post(id: "later-" + n.identifier, title: n.content.title, body: n.content.body, kind: n.content.userInfo["kind"] as? String ?? "", after: Conf.fast ? 5 : 1800)
        case "CALL":
            let tel = (Store.phone).filter { $0.isNumber || $0 == "+" }
            if tel.count >= 8, let u = URL(string: "tel:" + tel) { UIApplication.shared.open(u) }
        case "DONE", UNNotificationDismissActionIdentifier:
            break
        default:
            web.go(tab: Notif.tab(n.content.userInfo["kind"] as? String ?? ""))
        }
        done()
    }
}

final class SceneDelegate: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?
    private var web: WebController { (UIApplication.shared.delegate as! AppDelegate).web }

    func scene(_ scene: UIScene, willConnectTo s: UISceneSession, options o: UIScene.ConnectionOptions) {
        guard let ws = scene as? UIWindowScene else { return }
        if let u = o.urlContexts.first?.url { join(u) }
        let w = UIWindow(windowScene: ws)
        w.rootViewController = web
        w.makeKeyAndVisible()
        window = w
    }

    func scene(_ scene: UIScene, openURLContexts c: Set<UIOpenURLContext>) { if let u = c.first?.url { join(u) } }

    /// 사파리의 등록 화면에서 "앱에서 열기"를 누르면 denticheck://join?c=병원코드&pid=고유번호 로 들어옵니다
    private func join(_ url: URL) {
        guard url.scheme == "denticheck", let q = URLComponents(url: url, resolvingAgainstBaseURL: false)?.queryItems else { return }
        let v = { (k: String) in q.first { $0.name == k }?.value ?? "" }
        let code = v("c"), pid = v("pid")
        guard code.range(of: "^[A-HJ-NP-Z][0-9]{4}$", options: .regularExpression) != nil,
              pid.range(of: "^[A-Za-z0-9_-]{16,64}$", options: .regularExpression) != nil else { return }
        web.open("?c=\(code)&pid=\(pid)&j=1")
    }

    /// 앱 상태값은 내려가는 순간에 늦게 바뀔 수 있어 직접 기억합니다
    private var inBack = false

    func sceneWillEnterForeground(_ scene: UIScene) { inBack = false }

    func sceneDidBecomeActive(_ scene: UIScene) {
        UIApplication.shared.applicationIconBadgeNumber = 0
        web.active()
    }

    /// 앱을 막 내렸을 때는 잠깐 더 메시지를 확인하고, 그 뒤로는 아이폰이 허락하는 때에 확인합니다
    func sceneDidEnterBackground(_ scene: UIScene) {
        inBack = true
        let app = UIApplication.shared
        Msgs.scheduleRefresh()
        var id = UIBackgroundTaskIdentifier.invalid
        let end = { if id != .invalid { let i = id; id = .invalid; app.endBackgroundTask(i) } }
        id = app.beginBackgroundTask(expirationHandler: end)
        func loop() {
            guard id != .invalid, inBack, app.backgroundTimeRemaining > 6 else { end(); return }
            Msgs.check { DispatchQueue.main.asyncAfter(deadline: .now() + 2.5) { loop() } }
        }
        loop()
    }
}
