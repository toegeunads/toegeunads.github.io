# 덴티체크 서버 (운영자 전용)

모든 병원은 **운영자 서버 1개**에 자동으로 연결됩니다. 병원은 Firebase를 만들거나 설정하지 않습니다.

| 항목 | 값 |
|---|---|
| 서버 | Firebase 프로젝트 `denticheak-pilot` (Realtime Database, 싱가포르) |
| DB 주소 | `https://denticheak-pilot-default-rtdb.asia-southeast1.firebasedatabase.app` |
| 코드 위치 | `SERVER`, `API_KEY` 상수: `clinic/index.html`, `admin/index.html` (환자 앱은 `SERVER`만) |

## 처음 한 번 설정

1. **로그인 켜기**: Firebase 콘솔 → 빌드 → Authentication → 시작하기 → 로그인 방법 → **이메일/비밀번호** 사용 설정 → 저장
2. **웹 API 키**: 프로젝트 설정(톱니바퀴) → 일반 → **웹 API 키** 값을 두 파일의 `API_KEY`에 넣습니다. 이 키는 웹 앱에 원래 공개되는 값이라 비밀이 아닙니다.
3. **운영자 계정**: Authentication → 사용자 → 사용자 추가 (운영자 이메일·비밀번호) → 만들어진 행의 **사용자 UID** 복사
4. **운영자 권한**: Realtime Database → 데이터 탭 → `denticheck` 옆 + → 키 `admins` 아래에 키 `{복사한 UID}`, 값 `true`
5. **보안 규칙**: Realtime Database → 규칙 탭 → [`database.rules.json`](database.rules.json) 내용을 붙여넣고 **게시**

새 앱이 먼저 배포된 뒤에 5번 규칙을 게시하세요. 규칙을 먼저 바꾸면 이전 버전 병원 OS가 접속하지 못합니다.

## 규칙이 하는 일

- 병원 계정(`{병원코드 소문자}@denticheck.clinic`)은 자기 병원 데이터만 읽고 씁니다.
- 환자는 링크로 자기 카드 1장만 읽고, 회복 기록은 새로 만들기만 할 수 있습니다(덮어쓰기·삭제·목록 조회 불가).
- `billing/{코드}/active`가 `false`이면 그 병원 계정의 읽기·쓰기가 막힙니다. 환자 쪽은 계속 동작합니다.
- 운영자(`admins/{UID}` = true)는 전체 병원을 읽고 이용 상태를 바꿀 수 있습니다. 운영자 추가는 콘솔에서만 가능합니다.
- 병원코드 형식(영문 1자 + 숫자 4자리), 환자 ID 16자 이상, 기록 필수 항목, 사진 1.5MB 미만을 검사합니다.

## 병원 비밀번호 초기화

Authentication → 사용자 → 해당 병원 계정(예: `a1234@denticheck.clinic`) 삭제 → 병원이 로그인 화면의 "비밀번호를 잊으셨나요?"에서 새 비밀번호를 정합니다. 데이터는 그대로 남습니다. 삭제 후 새 비밀번호가 정해지기 전까지는 병원코드를 아는 다른 사람이 먼저 정할 수 있으니, 병원과 통화하면서 진행하세요.

## 요금제

무료(Spark): 저장 1GB, 월 전송 10GB, 동시 접속 100, 로그인 사용자 수 제한 없음(이메일/비밀번호). 병원이 늘면 Blaze(종량제)로 올리세요.
