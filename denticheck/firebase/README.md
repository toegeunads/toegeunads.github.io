# 덴티체크 Firebase 만들기 (약 5분)

덴티체크는 Firebase **Realtime Database** 주소 1개만 있으면 폰(환자 앱)과 PC(병원 OS)가 실시간으로 연동됩니다.
코드는 고칠 필요가 없습니다.

## 1. 프로젝트 만들기
1. https://console.firebase.google.com 접속 → 병원 Google 계정으로 로그인
2. **프로젝트 추가** → 이름 예: `denticheck-파일럿` → Google 애널리틱스는 **사용 안 함** → 만들기

## 2. Realtime Database 만들기
1. 왼쪽 메뉴 **빌드 → Realtime Database → 데이터베이스 만들기**
2. 위치: **싱가포르 (asia-southeast1)** (한국에서 가장 가까움)
3. 보안 규칙: **잠금 모드로 시작** 선택 → 사용 설정
4. 화면 위에 보이는 주소를 복사합니다. 예:
   `https://denticheck-xxxx-default-rtdb.asia-southeast1.firebasedatabase.app`

## 3. 보안 규칙 붙여넣기
1. Realtime Database → **규칙** 탭
2. 내용을 모두 지우고 [`database.rules.pilot.json`](database.rules.pilot.json) 내용을 붙여넣기 → **게시**

이 규칙이 하는 일:
- `denticheck/clinics/{병원코드}` 아래만 읽기·쓰기 허용 (그 밖의 경로는 모두 차단)
- 병원코드 형식(`DC-` + 6자리) 검사, 환자 ID 16자 이상 검사
- 회복 기록 필수 항목 검사, 사진 1.5MB 미만 제한

## 4. 덴티체크에 연결
- 병원 OS → **시스템 설정** → DB 주소 칸에 2-4의 주소 붙여넣기 → **연결 테스트**
- 이후 발급되는 환자 링크에는 DB 주소가 자동으로 들어갑니다.

## 반드시 알아 둘 점 (파일럿 한정)
- 파일럿 규칙은 **로그인 없이** 동작하는 공개 DB 구조입니다. 병원코드를 아는 사람은 해당 병원 데이터를 읽을 수 있습니다.
  병원코드는 데이터를 나누는 용도이지 **보안 장치가 아닙니다.**
- 실제 환자 정보로 여러 병원을 운영하기 전에는 Firebase Authentication(병원 직원 로그인)을 붙이고
  [`database.rules.production-example.json`](database.rules.production-example.json) 같은 규칙으로 바꿔야 합니다.
  (이 예시는 직원 로그인이 있어야 동작하므로, 병원 OS에 로그인 기능을 추가한 뒤에 적용하세요.)
- 무료(Spark) 요금제: 저장 1GB, 월 전송 10GB. 사진을 720px로 줄여 보내므로 파일럿 규모에는 충분합니다.
