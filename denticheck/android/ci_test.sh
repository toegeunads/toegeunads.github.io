#!/bin/bash
# 에뮬레이터에서 알림 시험
O=$PWD/ciout; PK=app.denticheck.patient; PID=testpatient00000001; M=http://localhost/denticheck/clinics/A1234/messages/$PID
send(){ curl -s -X PUT -H 'Content-Type: application/json' "$M/$1.json" -d "{\"id\":\"$1\",\"from\":\"clinic\",\"text\":\"$2\",\"type\":\"text\",\"at\":\"$(date -u +%Y-%m-%dT%H:%M:%S.000Z)\"}" >/dev/null; }
shot(){ sleep ${2:-2}; adb exec-out screencap -p > $O/$1.png; }
has(){ adb shell dumpsys notification --noredact | grep -c "$1"; }
wait_n(){ local t=$(date +%s%N); for i in $(seq 1 ${3:-60}); do if adb shell dumpsys notification --noredact | sed -n '/Notification List/,/^  mArchive/p' | grep -q "$1"; then echo "통과 $2 $(( ($(date +%s%N)-t)/1000000 ))ms"; return; fi; sleep .5; done; echo "실패 $2"; }
tap(){ adb shell uiautomator dump /sdcard/u.xml >/dev/null 2>&1; adb pull /sdcard/u.xml /tmp/u.xml >/dev/null 2>&1; read x y < <(python3 - "$1" <<'P'
import re,sys
for m in re.finditer(r'<node [^>]*>',open('/tmp/u.xml',encoding='utf-8').read()):
    n=m.group(0)
    if re.search(r'(text|content-desc)="[^"]*'+sys.argv[1],n,re.I):
        a=list(map(int,re.findall(r'\d+',re.search(r'bounds="([^"]+)"',n)[1]))); print((a[0]+a[2])//2,(a[1]+a[3])//2); break
P
); [ -n "$x" ] && adb shell input tap $x $y && echo "누름 $1" || echo "못 찾음 $1"; }
adb root; sleep 40; adb wait-for-device
for i in $(seq 1 60); do adb shell service check package | grep -q ": found" && adb shell service check notification | grep -q ": found" && [ "$(adb shell getprop sys.boot_completed | tr -d '\r')" = 1 ] && break; sleep 3; done; sleep 20; adb logcat -c
for i in 1 2 3 4; do adb install -r denticheck/android/out/test.apk && break; sleep 10; done; adb reverse tcp:80 tcp:80; adb shell settings put global window_animation_scale 1
adb shell pm grant $PK android.permission.POST_NOTIFICATIONS
adb shell "am start -W -a android.intent.action.VIEW -d 'http://localhost/denticheck/patient/?c=A1234&pid=$PID' $PK/.MainActivity"; sleep 25; shot 01_open
adb shell dumpsys activity services $PK | grep -q "isForeground=true" && echo "통과 실시간 연결 서비스" || echo "실패 실시간 연결 서비스"
send c0 "앱을 보는 중에 온 메시지입니다"; shot 03_in_app 2.5
adb shell input keyevent HOME; sleep 2
send c1 "안녕하세요, 예시치과입니다. 오늘 붓기는 좀 어떠세요?"; wait_n "붓기는 좀" "앱 밖에서 메시지 알림"; shot 04_headsup 0
send c2 "내일부터는 부드러운 밥을 드셔도 괜찮습니다."; wait_n "부드러운 밥" "두 번째 메시지"
adb shell cmd statusbar expand-notifications; shot 05_shade 3
tap '^답장|답장'; tap '답장'; sleep 2; adb shell input text "OK_thanks"; shot 06_reply 1
adb shell input tap 960 1068; sleep 1; shot 06b_sent 1; sleep 3; curl -s "$M.json" | grep -q '"patient"' && echo "통과 알림에서 답장" || echo "실패 알림에서 답장"
curl -s "$M/c2.json" | grep -q readAt && echo "통과 답장하면 읽음 처리" || echo "실패 답장하면 읽음 처리"
adb shell cmd statusbar collapse; sleep 1
adb shell am broadcast -n $PK/.Reminders -a $PK.REMIND --ei id 1000 --es title "'약 드실 시간이에요'" --es body "'예시치과에서 받은 약을 시간 맞춰 드세요. (3일째)'" --es kind med >/dev/null; wait_n "약 드실 시간" "약 알림"
adb shell cmd statusbar expand-notifications; shot 07_med 3; tap '30분 뒤'; sleep 2; adb shell dumpsys alarm | grep -q "$PK.REMIND" && echo "통과 30분 뒤 다시" || echo "실패 30분 뒤 다시"; adb shell cmd statusbar collapse
adb shell input keyevent POWER; sleep 2; adb shell dumpsys battery unplug; adb shell dumpsys deviceidle force-idle; sleep 5
send c3 "절전 중에 보낸 메시지입니다"; wait_n "절전 중에" "절전 상태에서 메시지 알림" 120; adb shell dumpsys deviceidle unforce; adb shell dumpsys battery reset
adb shell input keyevent WAKEUP; shot 08_lock 2; adb shell wm dismiss-keyguard; sleep 2
adb shell am stack list >/dev/null; adb shell input keyevent APP_SWITCH; sleep 2; adb shell input swipe 540 1100 540 100 200; sleep 4; send c4 "앱을 목록에서 지운 뒤 온 메시지"; wait_n "목록에서 지운" "앱을 밀어서 닫은 뒤 메시지 알림"
adb shell cmd statusbar expand-notifications; sleep 2; tap '목록에서 지운'; sleep 8; grep -o 'text="[^"]*지운[^"]*"' /tmp/u.xml | head -3; shot 09_open_from_notif 4
[ "$(adb shell dumpsys notification --noredact | sed -n '/Notification List/,/^  mArchive/p' | grep -c '목록에서 지운')" = 0 ] && echo "통과 열면 알림이 사라짐" || echo "실패 열면 알림이 사라짐"
adb shell pm revoke $PK android.permission.POST_NOTIFICATIONS; sleep 2; adb shell am start -W -n $PK/.MainActivity; sleep 14; adb shell input tap 540 1900; sleep 3; shot 10_denied
adb shell pm clear $PK; adb shell pm grant $PK android.permission.POST_NOTIFICATIONS; adb shell am start -W -n $PK/.MainActivity; sleep 14; shot 11_first; adb shell input swipe 540 1700 540 700 300; sleep 2; tap '병원코드로 연결하기'; sleep 2; tap '병원 QR 찍기'; sleep 4; shot 12_camperm; tap 'While using|앱 사용 중|앱을 사용'; sleep 6; shot 13_scan
adb shell uiautomator dump /sdcard/u.xml >/dev/null 2>&1; adb shell cat /sdcard/u.xml | grep -q "비추면 저절로" && echo "통과 앱에서 카메라 켜짐" || echo "실패 앱에서 카메라 켜짐"
adb shell "am start -W -a android.intent.action.VIEW -d 'http://localhost/denticheck/patient/?c=A1234&pid=$PID&j=2' $PK/.MainActivity"; sleep 9; shot 14_join; adb shell uiautomator dump /sdcard/u.xml >/dev/null 2>&1; adb shell cat /sdcard/u.xml | grep -q "등록됐어요" && echo "통과 QR 링크로 앱에 등록" || echo "실패 QR 링크로 앱에 등록"; tap '시작하기'; shot 15_after 3
adb logcat -d | grep -A14 "FATAL EXCEPTION" | grep -B1 -A12 "Process: $PK" > $O/crash.txt; [ -s $O/crash.txt ] && echo "실패 앱 오류" || echo "통과 앱 오류 없음"
adb logcat -d | grep -i "denticheck\|chromium\|ActivityTaskManager" | cut -c1-400 > $O/log.txt
