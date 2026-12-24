import BackgroundTasks
import UIKit
import UserNotifications

/// 이 휴대폰에 연결된 환자 (병원 메시지 확인용)
enum Store {
    private static let d = UserDefaults.standard
    static var code: String { get { d.string(forKey: "code") ?? "" } set { d.set(newValue, forKey: "code") } }
    static var pid: String { get { d.string(forKey: "pid") ?? "" } set { d.set(newValue, forKey: "pid") } }
    static var clinic: String { get { d.string(forKey: "clinic") ?? "" } set { d.set(newValue, forKey: "clinic") } }
    static var phone: String { get { d.string(forKey: "phone") ?? "" } set { d.set(newValue, forKey: "phone") } }
    static var asked: Bool { get { d.bool(forKey: "asked") } set { d.set(newValue, forKey: "asked") } }
    static var info: String { get { d.string(forKey: "info") ?? "{\"allowed\":false,\"msg\":true}" } set { d.set(newValue, forKey: "info") } }
    static var noted: Set<String> { get { Set(d.stringArray(forKey: "noted") ?? []) } set { d.set(Array(newValue), forKey: "noted") } }
}

/// 약 시간, 회복 확인일, 내원일, 병원 메시지 알림
enum Notif {
    static var center: UNUserNotificationCenter { .current() }

    static func categories() {
        let reply = UNTextInputNotificationAction(identifier: "REPLY", title: "답장", options: [], textInputButtonTitle: "보내기", textInputPlaceholder: "병원에 보낼 말")
        let call = UNNotificationAction(identifier: "CALL", title: "병원에 전화", options: [.foreground])
        let later = UNNotificationAction(identifier: "LATER", title: "30분 뒤 다시", options: [])
        let cat = { (id: String, a: [UNNotificationAction], hidden: String) in
            UNNotificationCategory(identifier: id, actions: a, intentIdentifiers: [], hiddenPreviewsBodyPlaceholder: hidden, options: []) }
        center.setNotificationCategories([
            cat("msg", [reply, call], "병원에서 메시지가 왔어요"),
            cat("med", [UNNotificationAction(identifier: "DONE", title: "먹었어요", options: []), later], "확인할 일정이 있어요"),
            cat("brush", [UNNotificationAction(identifier: "DONE", title: "닦았어요", options: []), later], "확인할 일정이 있어요"),
            cat("check", [UNNotificationAction(identifier: "OPEN", title: "지금 보내기", options: [.foreground])], "확인할 일정이 있어요"),
            cat("visit", [call], "확인할 일정이 있어요")])
    }

    static func tab(_ kind: String) -> String {
        switch kind {
        case "msg": return "msg"
        case "check", "brush": return "recover"
        case "med": return "home"
        default: return "clinic"
        }
    }

    static func content(_ title: String, _ body: String, _ kind: String) -> UNMutableNotificationContent {
        let c = UNMutableNotificationContent()
        c.title = title
        c.body = body
        c.userInfo = ["kind": kind]
        c.categoryIdentifier = ["msg", "med", "brush", "check"].contains(kind) ? kind : "visit"
        c.threadIdentifier = kind == "msg" ? "clinic" : "care"
        c.sound = UNNotificationSound(named: UNNotificationSoundName(kind == "msg" ? "dc_message.wav" : "dc_care.wav"))
        return c
    }

    static func post(id: String, title: String, body: String, kind: String, after: TimeInterval = 0) {
        let t = after > 0 ? UNTimeIntervalNotificationTrigger(timeInterval: after, repeats: false) : nil
        center.add(UNNotificationRequest(identifier: id, content: content(title, body, kind), trigger: t))
    }

    /// 병원이 입력한 일정으로 알림을 다시 맞춥니다. 아이폰은 예약을 64개까지만 받아서 가까운 순서로 넣고, 앱을 열 때마다 이어서 채웁니다
    static func schedule(_ json: String) {
        let list = ((try? JSONSerialization.jsonObject(with: Data(json.utf8))) as? [[String: Any]] ?? [])
            .compactMap { r -> (Int, Double, String, String, String)? in
                guard let at = (r["at"] as? NSNumber)?.doubleValue, at > Date().timeIntervalSince1970 * 1000 else { return nil }
                return ((r["id"] as? NSNumber)?.intValue ?? Int(at / 60000), at, r["title"] as? String ?? "", r["body"] as? String ?? "", r["kind"] as? String ?? "")
            }.sorted { $0.1 < $1.1 }.prefix(56)
        center.getPendingNotificationRequests { old in
            center.removePendingNotificationRequests(withIdentifiers: old.map(\.identifier).filter { $0.hasPrefix("r-") })
            for (i, r) in list.enumerated() {
                let trig: UNNotificationTrigger
                if Conf.fast && i == 0 { trig = UNTimeIntervalNotificationTrigger(timeInterval: 45, repeats: false) } else {
                    let d = Calendar.current.dateComponents([.year, .month, .day, .hour, .minute], from: Date(timeIntervalSince1970: r.1 / 1000))
                    trig = UNCalendarNotificationTrigger(dateMatching: d, repeats: false)
                }
                center.add(UNNotificationRequest(identifier: "r-\(r.0)", content: content(r.2, r.3, r.4), trigger: trig))
            }
        }
    }

    static func ask(force: Bool, done: @escaping () -> Void) {
        center.getNotificationSettings { s in
            if s.authorizationStatus == .notDetermined {
                Store.asked = true
                center.requestAuthorization(options: [.alert, .sound, .badge]) { _, _ in refreshInfo(done) }
            } else if force, s.authorizationStatus == .denied {
                DispatchQueue.main.async { if let u = URL(string: UIApplication.openSettingsURLString) { UIApplication.shared.open(u) } }
            } else { refreshInfo(done) }
        }
    }

    static func refreshInfo(_ done: @escaping () -> Void) {
        center.getNotificationSettings { s in
            let ok = [.authorized, .provisional, .ephemeral].contains(s.authorizationStatus)
            DispatchQueue.main.async {
                Store.info = "{\"allowed\":\(ok),\"msg\":\(!ok || s.alertSetting == .enabled),\"ios\":true}"
                done()
            }
        }
    }
}

/// 병원 메시지: 새 메시지 찾기, 알림에서 답장
enum Msgs {
    static let task = "app.denticheck.patient.msg"
    static let session: URLSession = {
        let c = URLSessionConfiguration.ephemeral
        c.timeoutIntervalForRequest = 12
        c.requestCachePolicy = .reloadIgnoringLocalCacheData
        return URLSession(configuration: c)
    }()

    static func scheduleRefresh() {
        BGTaskScheduler.shared.cancel(taskRequestWithIdentifier: task)
        guard !Store.pid.isEmpty else { return }
        let r = BGAppRefreshTaskRequest(identifier: task)
        r.earliestBeginDate = Date(timeIntervalSinceNow: 15 * 60)
        try? BGTaskScheduler.shared.submit(r)
    }

    static func base(_ code: String, _ pid: String) -> String { Conf.server + "/denticheck/clinics/\(code)/messages/\(pid)" }

    static func unread(_ done: @escaping ([[String: Any]]?) -> Void) {
        let code = Store.code, pid = Store.pid
        guard !code.isEmpty, !pid.isEmpty, let u = URL(string: base(code, pid) + ".json") else { done(nil); return }
        session.dataTask(with: u) { d, r, _ in
            guard let d = d, (r as? HTTPURLResponse)?.statusCode == 200, pid == Store.pid else { done(nil); return }
            let all = (try? JSONSerialization.jsonObject(with: d, options: .fragmentsAllowed)) as? [String: Any] ?? [:]
            done(all.values.compactMap { $0 as? [String: Any] }
                .filter { $0["from"] as? String == "clinic" && ($0["readAt"] as? String ?? "").isEmpty && $0["id"] is String }
                .sorted { ($0["at"] as? String ?? "") < ($1["at"] as? String ?? "") })
        }.resume()
    }

    /// 아직 알린 적 없는 병원 메시지가 있으면 알립니다. done은 메인 스레드에서 불립니다
    static func check(_ done: @escaping () -> Void) {
        unread { list in
            DispatchQueue.main.async {
                defer { done() }
                guard let list = list, UIApplication.shared.applicationState != .active else { return }
                let ids = Set(list.compactMap { $0["id"] as? String }), fresh = list.filter { !Store.noted.contains($0["id"] as? String ?? "") }
                Notif.center.getDeliveredNotifications { l in // 다른 곳에서 읽은 메시지의 알림은 치움
                    Notif.center.removeDeliveredNotifications(withIdentifiers: l.map { $0.request.identifier }.filter { $0.hasPrefix("m-") && !ids.contains(String($0.dropFirst(2))) })
                }
                Notif.center.getNotificationSettings { s in
                    guard s.authorizationStatus == .authorized || s.authorizationStatus == .provisional else { return } // 켠 뒤에 다시 알림
                    for m in fresh {
                        let c = Notif.content(Store.clinic.isEmpty ? "담당 병원" : Store.clinic, m["text"] as? String ?? "", "msg")
                        c.badge = NSNumber(value: list.count)
                        Notif.center.add(UNNotificationRequest(identifier: "m-" + (m["id"] as! String), content: c, trigger: nil))
                    }
                    Store.noted = ids
                }
            }
        }
    }

    static func now() -> String {
        let f = ISO8601DateFormatter()
        f.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        return f.string(from: Date())
    }

    static func put(_ url: String, _ json: Any, _ done: @escaping (Bool) -> Void) {
        guard let u = URL(string: url), let b = try? JSONSerialization.data(withJSONObject: json, options: .fragmentsAllowed) else { done(false); return }
        var r = URLRequest(url: u)
        r.httpMethod = "PUT"
        r.httpBody = b
        r.setValue("application/json; charset=utf-8", forHTTPHeaderField: "Content-Type")
        session.dataTask(with: r) { _, r, _ in done((r as? HTTPURLResponse)?.statusCode == 200) }.resume()
    }

    /// 알림에서 적은 답장을 보내고, 받은 메시지를 읽음으로 바꿉니다
    static func reply(_ raw: String, _ done: @escaping (Bool) -> Void) {
        let text = String(raw.trimmingCharacters(in: .whitespacesAndNewlines).prefix(1000)), code = Store.code, pid = Store.pid
        let fin = { (ok: Bool) in DispatchQueue.main.async { done(ok) } }
        guard !text.isEmpty, !code.isEmpty, !pid.isEmpty else { fin(false); return }
        let id = "m" + String(Int(Date().timeIntervalSince1970 * 1000), radix: 36) + String(Int.random(in: 1_000_000 ... 2_000_000_000), radix: 36)
        put(base(code, pid) + "/\(id).json", ["id": id, "from": "patient", "text": text, "at": now(), "type": "text"]) { ok in
            guard ok else { fin(false); return }
            unread { list in
                let g = DispatchGroup()
                for m in list ?? [] { g.enter(); put(base(code, pid) + "/\(m["id"] as! String)/readAt.json", now()) { _ in g.leave() } }
                g.notify(queue: .main) {
                    Notif.center.getDeliveredNotifications { l in
                        Notif.center.removeDeliveredNotifications(withIdentifiers: l.map { $0.request.identifier }.filter { $0.hasPrefix("m-") })
                    }
                    UIApplication.shared.applicationIconBadgeNumber = 0
                    fin(true)
                }
            }
        }
    }
}
