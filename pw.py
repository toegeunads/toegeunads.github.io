"""관제 운영자 비밀번호 새로 정하기. 클라우드 셸에서 python3 pw.py (입력한 비밀번호는 화면에도 파일에도 남지 않는다)"""
import getpass, json, subprocess, sys, urllib.request, urllib.error
P, UID = 'denticheak-pilot', 'kWRdokd44JO3p3ghcWAr9lc7XO33'
while True:
    a = getpass.getpass('새 비밀번호(12자 이상, 입력해도 화면에 안 보임): ')
    if len(a) < 12: print('12자 이상으로 정해 주세요.'); continue
    if a != getpass.getpass('한 번 더: '): print('두 번이 서로 다릅니다. 다시 해 주세요.'); continue
    break
t = subprocess.run(['gcloud', 'auth', 'print-access-token'], stdout=subprocess.PIPE, text=True).stdout.strip()
if not t: sys.exit('구글 승인이 필요합니다. 승인 창에서 승인을 누르고 다시 실행하세요.')
q = urllib.request.Request(f'https://identitytoolkit.googleapis.com/v1/projects/{P}/accounts:update', json.dumps({'localId': UID, 'password': a}).encode(),
    {'Authorization': 'Bearer ' + t, 'Content-Type': 'application/json', 'x-goog-user-project': P})
try:
    r = json.load(urllib.request.urlopen(q, timeout=20))
    print('\n완료.', r.get('email', ''), '비밀번호를 바꿨습니다. https://denticheak-pilot.web.app 에서 로그인하세요.')
except urllib.error.HTTPError as e:
    print('\n실패:', e.code, json.loads(e.read() or b'{}').get('error', {}).get('message', ''))
