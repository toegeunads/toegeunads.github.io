import XCTest

/// 가짜 서버(ci_server.py)로 등록, 알림, 답장, 음성, 사진첩 저장을 확인합니다
final class UITests: XCTestCase {
    let app = XCUIApplication(), sb = XCUIApplication(bundleIdentifier: "com.apple.springboard")
    let base = "http://localhost", pid = "testpatient00000001"

    override func setUp() { continueAfterFailure = true }

    func shot(_ n: String) {
        try? XCUIScreen.main.screenshot().pngRepresentation.write(to: URL(fileURLWithPath: "/tmp/dcshots/\(n).png"))
    }

    func has(_ s: String, _ t: Double = 15, in a: XCUIApplication? = nil) -> Bool {
        (a ?? app).descendants(matching: .any).matching(NSPredicate(format: "label CONTAINS %@", s)).firstMatch.waitForExistence(timeout: t)
    }

    func check(_ n: String, _ ok: Bool) {
        print("DCRESULT \(ok ? "통과" : "실패") \(n)")
        if !ok { shot("fail_" + n.replacingOccurrences(of: " ", with: "_")) }
        XCTAssert(ok, n)
    }

    func btn(_ s: String) -> XCUIElement { app.buttons.matching(NSPredicate(format: "label CONTAINS %@", s)).firstMatch }

    func http(_ m: String, _ path: String, _ body: String? = nil) -> String {
        var r = URLRequest(url: URL(string: base + "/denticheck/clinics/A1234/" + path)!), out = ""
        r.httpMethod = m
        r.httpBody = body.map { Data($0.utf8) }
        let e = expectation(description: "http")
        URLSession.shared.dataTask(with: r) { d, _, _ in out = d.flatMap { String(data: $0, encoding: .utf8) } ?? ""; e.fulfill() }.resume()
        wait(for: [e], timeout: 15)
        return out
    }

    func send(_ id: String, _ text: String) {
        let f = ISO8601DateFormatter()
        f.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        _ = http("PUT", "messages/\(pid)/\(id).json", "{\"id\":\"\(id)\",\"from\":\"clinic\",\"text\":\"\(text)\",\"type\":\"text\",\"at\":\"\(f.string(from: Date()))\"}")
    }

    func allow() {
        for l in ["허용", "Allow", "전체 접근 허용", "확인", "OK"] where sb.buttons[l].exists { sb.buttons[l].tap(); return }
    }

    func testAll() {
        app.launchEnvironment = ["DC_BASE": base, "DC_FAST": "1"]
        app.launch()
        check("앱 첫 화면", has("오늘 상태 보내기", 40)); sleep(3); shot("01_first")
        app.swipeUp(); sleep(1); btn("병원과 연결하기").tap(); sleep(2)
        check("앱에 QR 찍기 버튼", btn("병원 QR 찍기").exists); shot("02_connect")
        btn("병원 QR 찍기").tap(); sleep(3); allow(); sleep(2); shot("03_scan")
        check("QR 화면 (가상 폰에는 카메라가 없음)", has("네모 안에")); btn("닫기").tap(); sleep(1)

        XCUIDevice.shared.system.open(URL(string: "denticheck://join?c=A1234&pid=\(pid)")!); sleep(2)
        for l in ["열기", "Open"] where sb.buttons[l].exists { sb.buttons[l].tap() }
        check("등록 확인 화면", has("맞으세요", 30)); shot("04_ask")
        btn("네, 맞아요").tap(); check("등록 완료 화면", has("등록됐어요")); shot("05_done")
        btn("시작하기").tap(); sleep(3); shot("06_perm"); allow(); sleep(2); shot("07_home")
        check("환자 이름이 보임", has("가나다"))
        check("병원에 등록 표시", http("GET", "history/\(pid)/_joinApp.json").contains("via"))

        XCUIDevice.shared.press(.home); sleep(1)
        send("i1", "아이폰 메시지 시험입니다"); check("앱 밖에서 메시지 알림", has("아이폰 메시지 시험", 20, in: sb)); shot("08_banner")
        let bn = sb.descendants(matching: .any).matching(NSPredicate(format: "label CONTAINS %@", "아이폰 메시지 시험")).firstMatch
        if bn.exists { bn.tap() } else { app.activate() }
        check("알림을 누르면 메시지가 열림", app.wait(for: .runningForeground, timeout: 10) && has("아이폰 메시지 시험")); sleep(2); shot("09_msg")
        check("읽음 표시가 병원에 전달", http("GET", "messages/\(pid)/i1.json").contains("readAt"))

        XCUIDevice.shared.press(.home); sleep(2); send("i2", "답장 시험이에요"); _ = has("답장 시험이에요", 20, in: sb)
        let b2 = sb.descendants(matching: .any).matching(NSPredicate(format: "label CONTAINS %@", "답장 시험이에요")).firstMatch
        b2.press(forDuration: 1.4); sleep(2); shot("10_long")
        if sb.buttons["답장"].waitForExistence(timeout: 5) {
            sb.buttons["답장"].tap(); sleep(2); let go = sb.buttons["계속"]; if go.exists { go.tap(); sleep(1) }
            sb.typeText("OK thanks"); sleep(1); shot("11_reply"); sb.buttons["보내기"].firstMatch.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).tap(); sleep(5)
        }
        check("알림에서 답장", http("GET", "messages/\(pid).json").contains("OK thanks"))

        XCUIDevice.shared.press(.home); sleep(1)
        app.terminate(); app.launch(); check("앱을 다시 켜도 등록 유지", has("가나다", 30)); sleep(4)
        XCUIDevice.shared.press(.home); check("약 시간 알림", has("약 드실 시간", 70, in: sb)); shot("12_med")

        app.activate(); sleep(3); btn("내 카드").tap(); sleep(3)
        for _ in 0 ..< 6 where !btn("음성으로 듣기").isHittable { app.swipeUp(velocity: .slow); sleep(1) }; btn("음성으로 듣기").tap(); check("음성을 누르면 멈추기로 바뀜", btn("멈추기").waitForExistence(timeout: 3)); shot("13_card")
        btn("멈추기").tap(); check("한 번 더 누르면 멈춤", btn("음성으로 듣기").waitForExistence(timeout: 3))
        btn("카드 이미지로 저장").tap(); _ = sb.buttons["허용"].waitForExistence(timeout: 20); shot("14_photo"); allow(); check("사진첩에 저장", has("저장했어요", 8))
        btn("설정").tap(); sleep(2); app.swipeUp(); sleep(1); shot("15_settings")
    }

    /// 실제 사이트 화면이 앱에서 열리는지만 봅니다 (아무것도 보내지 않음)
    func testLive() {
        app.launchEnvironment = [:]
        app.launch()
        check("실제 사이트 열기", has("병원 QR 찍기", 40)); sleep(3); shot("20_live")
    }
}
