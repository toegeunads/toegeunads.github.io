# 덴티체크 서버 (운영자 전용)

덴티체크는 **운영자 서버 1개**에 모든 병원이 자동으로 연결됩니다. 병원은 Firebase를 만들거나 설정할 필요가 없습니다.

| 항목 | 값 |
|---|---|
| 서버 | Firebase Realtime Database `denticheak-pilot` (싱가포르) |
| 주소 | `https://denticheak-pilot-default-rtdb.asia-southeast1.firebasedatabase.app` |
| 코드 위치 | 두 앱의 `const SERVER=` 한 줄 (`patient/index.html`, `clinic/index.html`) |

서버를 다른 프로젝트로 옮길 때는 두 파일의 `SERVER` 값만 바꾸면 됩니다.

## 보안 규칙 게시

1. Firebase 콘솔 → Realtime Database → **규칙** 탭
2. 내용을 모두 지우고 [`database.rules.pilot.json`](database.rules.pilot.json) 내용을 붙여넣기 → **게시**

이 규칙이 하는 일:
- `denticheck/clinics/{병원코드}` 아래만 읽기·쓰기 허용 (그 밖의 경로는 모두 차단)
- 병원코드 형식 검사: 영문 1자(I, O 제외) + 숫자 4자리 (예: `A1234`)
- 환자 ID 16자 이상 검사, 회복 기록 필수 항목 검사, 사진 1.5MB 미만 제한

## 반드시 알아 둘 점 (파일럿 한정)
- 파일럿 규칙은 **로그인 없이** 동작합니다. 병원코드를 아는 사람은 그 병원의 데이터를 읽을 수 있습니다.
- 병원코드가 5자리(약 24만 개)라서, 마음먹고 코드를 하나씩 대입하면 모든 병원 데이터를 볼 수 있습니다. **실제 환자 정보를 넣기 전에 병원 로그인(Firebase Authentication)을 반드시 붙여야 합니다.**
  로그인을 붙이면 미납 병원의 사용 중지 같은 요금 관리도 서버에서 할 수 있습니다.
- [`database.rules.production-example.json`](database.rules.production-example.json)은 로그인 적용 후 쓸 규칙의 예시입니다.
- 무료(Spark) 요금제: 저장 1GB, 월 전송 10GB, 동시 접속 100. 병원이 늘면 Blaze(종량제)로 올리세요.
