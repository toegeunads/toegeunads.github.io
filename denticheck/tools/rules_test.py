"""보안 규칙 점검: Firebase 공식 에뮬레이터에 database.rules.json 을 올리고, 막아야 할 것과 되어야 할 것을 하나씩 시험한다. 실제 서버에는 접속하지 않음.
실행: firebase emulators:exec --only database --project demo-dc "python denticheck/tools/rules_test.py"
"""
import base64,json,os,sys,time,urllib.request,urllib.error
B='http://'+os.environ.get('FIREBASE_DATABASE_EMULATOR_HOST','127.0.0.1:9000'); NS='demo-dc-default-rtdb'; R=[]
b64=lambda o:base64.urlsafe_b64encode(json.dumps(o).encode()).decode().rstrip('=')
def tok(uid,mail): n=int(time.time()); return b64({'alg':'none','typ':'JWT'})+'.'+b64({'sub':uid,'user_id':uid,'email':mail,'iat':n,'exp':n+3600,'auth_time':n,'iss':'https://securetoken.google.com/demo-dc','aud':'demo-dc','firebase':{'sign_in_provider':'password'}})+'.'
def req(m,p,v=None,auth=None,root=False,raw=False):
    u=f'{B}/{p}.json?ns={NS}'+(f'&auth={auth}' if auth else ''); d=None if v is None and m!='PUT' else json.dumps(v).encode()
    r=urllib.request.Request(u,data=d,method=m,headers={'Content-Type':'application/json',**({'Authorization':'Bearer owner'} if root else {})})
    try:
        with urllib.request.urlopen(r) as x: t=json.loads(x.read() or 'null'); return t if raw else x.status
    except urllib.error.HTTPError as e:
        if raw: print(e.read()); 
        return e.code
def ok(n,c,want=True): g=(c==200)==want; R.append(g); print(('통과  ' if g else '실패  ')+n+('' if g else f'  → {c}'),flush=True)
no=lambda n,c:ok('막힘: '+n,c,False); yes=lambda n,c:ok('됨: '+n,c)
rules=open(os.path.join(os.path.dirname(__file__),'..','firebase','database.rules.json')).read()
r=urllib.request.Request(f'{B}/.settings/rules.json?ns={NS}',data=rules.encode(),method='PUT',headers={'Authorization':'Bearer owner'})
try: print('규칙 올림',urllib.request.urlopen(r).status)
except urllib.error.HTTPError as e: print('규칙 오류',e.read().decode()); sys.exit(1)
P='patient00000000000001'; Q='patient00000000000002'; X='revoked00000000000001'; c='denticheck/clinics/A1234/'; now='2026-12-25T00:00:00.000Z'
req('PUT','denticheck',{'admins':{'boss':True},'clinics':{'A1234':{'config':{'code':'A1234','clinicName':'가'},'patients':{P:{'pid':P,'name':'김'},Q:{'pid':Q,'name':'이'},X:{'pid':X,'revoked':True}},'messages':{P:{'c1':{'id':'c1','from':'clinic','text':'hi','at':now,'type':'text'}}}},'B1234':{'config':{'code':'B1234','clinicName':'나'}}}},root=True)
A=tok('ua','a1234@denticheck.clinic'); Bt=tok('ub','b1234@denticheck.clinic'); T=tok('thief','a1234@denticheck.clinic'); S=tok('boss','boss@x.kr'); N=tok('nob','nob@x.kr')
def rep(i='r1',**k): d={'id':i,'code':'A1234','pid':P,'source':'linked','name':'김','phone':'010','site':'#46','procedure':'normal','jaw':'lower','day':2,'bleeding':'stopped','swelling':'better','pain':1,'signs':{'numb':False,'emergency':False},'med':'yes','rules':['a','b'],'memo':'','photo':'data:image/jpeg;base64,AAAA','patientLevel':'normal','consentAt':now,'createdAt':now,'status':'new','clinicMemo':''}; d.update(k); return {a:b for a,b in d.items() if b is not None}
W=lambda i,**k:req('PUT',c+'reports/'+i,rep(i,**k))
# 로그인하지 않은 사람 (환자, 외부인)
for p in ('denticheck','denticheck/clinics','denticheck/clinics/A1234','denticheck/clinics/A1234/patients','denticheck/clinics/A1234/reports','denticheck/clinics/A1234/messages','denticheck/clinics/A1234/history','denticheck/owners','denticheck/owners/A1234','denticheck/admins','denticheck/billing'): no('로그인 없이 읽기 '+p[10:],req('GET',p))
yes('환자가 자기 카드 읽기',req('GET',c+'patients/'+P)); yes('병원 이름 읽기',req('GET',c+'config')); no('환자가 카드 고치기',req('PUT',c+'patients/'+P,{'pid':P,'name':'x'})); no('외부인이 환자 만들기',req('PUT',c+'patients/hacker0000000000001',{'pid':'hacker0000000000001'}))
yes('회복 기록 보내기',W('r1')); no('보낸 기록 덮어쓰기',W('r1',pain=5)); no('보낸 기록 다시 읽기',req('GET',c+'reports/r1')); no('보낸 기록 지우기',req('DELETE',c+'reports/r1'))
yes('연결 없이 직접 입력한 기록',W('r2',pid=None,source='direct',heard=['nose'])); no('없는 환자 이름으로 기록',W('r3',pid='nobody000000000000001')); no('끊은 QR로 기록',W('r4',pid=X)); no('없는 병원에 기록',req('PUT','denticheck/clinics/C1234/reports/r1',rep(code='C1234')))
no('아주 긴 글',W('r5',memo='가'*3001)); no('사진 자리에 다른 주소',W('r6',photo='https://evil.example/x.png')); no('사진 자리에 코드',W('r7',photo='x" onerror="alert(1)')); no('처리된 척하는 기록',W('r8',status='closed')); no('병원 메모를 채운 기록',W('r9',clinicMemo='x')); no('증상 칸에 글 숨기기',W('ra',signs={'numb':'x'*999}))
yes('치료별 기록 (개발 중)',W('k1',care='ortho',ans={'dev':'poke','swell':False,'wearAvg':14.5,'goal':20})); no('없는 치료 종류',W('k2',care='x')); no('답 자리에 긴 글',W('k3',care='gum',ans={'cold':'가'*40})); no('답 자리에 묶음 자료',W('k4',care='gum',ans={'cold':{'x':'y'}}))
M=lambda pid,i,**k:req('PUT',c+f'messages/{pid}/{i}',{**{'id':i,'from':'patient','text':'안녕','at':now,'type':'text'},**k})
yes('환자 메시지',M(P,'m1')); no('병원인 척 메시지',M(P,'m2',**{'from':'clinic'})); no('끊은 QR로 메시지',M(X,'m3')); no('정해지지 않은 칸 추가',M(P,'m4',x='1')); yes('병원 메시지 읽음 표시',req('PUT',c+f'messages/{P}/c1/readAt',now)); yes('환자가 자기 메시지 읽기',req('GET',c+'messages/'+P))
H=lambda pid,i,**k:req('PUT',c+f'history/{pid}/{i}',{**{'id':i,'day':2,'at':now},**k})
yes('회복 그래프 기록',H(P,'h1',pain=1,swelling='better',bleeding='stopped',thumb='data:image/jpeg;base64,AA')); yes('QR 등록 표시',H(P,'_join',day=0,via='web')); no('끊은 QR로 등록 표시',H(X,'_join',day=0,via='web')); no('그래프 기록에 다른 자료',H(P,'h2',junk='x'))
# 병원
yes('병원이 자기 자료 읽기 (주인 등록 전)',req('GET','denticheck/clinics/A1234',auth=A)); no('다른 병원 자료 읽기',req('GET','denticheck/clinics/A1234',auth=Bt)); no('일반 계정이 읽기',req('GET','denticheck/clinics/A1234',auth=N)); no('다른 병원이 주인 등록',req('PUT','denticheck/owners/A1234',{'uid':'ub','at':now},auth=Bt)); no('남의 번호로 주인 등록',req('PUT','denticheck/owners/A1234',{'uid':'zz','at':now},auth=A))
O=lambda a,v:req('PUT','denticheck/owners/A1234',v,auth=a)
yes('병원이 주인 등록',O(A,{'uid':'ua','at':now})); yes('주인 병원이 읽기',req('GET','denticheck/clinics/A1234',auth=A)); yes('주인 병원이 기록 처리',req('PATCH',c+'reports/r1',{'status':'called','clinicMemo':'통화','openedAt':now,'updatedAt':now},auth=A)); yes('병원 답장',req('PUT',c+f'messages/{P}/c2',{'id':'c2','from':'clinic','text':'네','at':now,'type':'text'},auth=A))
no('같은 코드로 새로 만든 계정이 읽기',req('GET','denticheck/clinics/A1234',auth=T)); no('같은 코드로 새로 만든 계정이 쓰기',req('PATCH',c+'config',{'clinicName':'x'},auth=T)); no('같은 코드로 새로 만든 계정이 주인 가로채기',O(T,{'uid':'thief','at':now})); no('초기화 번호 없이 스스로 초기화',O(A,{'reset':'abcdefghijkl','exp':9999999999999}))
yes('운영자가 초기화 번호 발급',O(S,{'reset':'ABCD-EFGH-JKLM','exp':int(time.time()*1000)+3600000})); no('초기화 중 예전 계정으로 읽기',req('GET','denticheck/clinics/A1234',auth=A)); no('초기화 번호 엿보기',req('GET','denticheck/owners/A1234',auth=T)); no('번호 없이 주인 등록',O(T,{'uid':'thief','at':now})); no('틀린 번호로 주인 등록',O(T,{'uid':'thief','key':'ABCD-EFGH-XXXX','at':now})); yes('맞는 번호로 주인 등록',O(tok('ua2','a1234@denticheck.clinic'),{'uid':'ua2','key':'ABCD-EFGH-JKLM','at':now})); no('쓴 번호 다시 쓰기',O(T,{'uid':'thief','key':'ABCD-EFGH-JKLM','at':now}))
O(S,{'reset':'ABCD-EFGH-JKLM','exp':int(time.time()*1000)-1000}); no('기한 지난 번호',O(T,{'uid':'thief','key':'ABCD-EFGH-JKLM','at':now})); O(S,{'uid':'ua','at':now})
new='newpatient00000000001'; yes('QR 새로 발급 (한꺼번에 옮기기)',req('PATCH','denticheck/clinics/A1234',{'patients/'+new:{'pid':new,'name':'김'},'patients/'+P:{'pid':P,'revoked':True},'messages/'+new:{'m1':{'id':'m1','from':'patient','text':'안녕','at':now,'type':'text'}},'messages/'+P:None,'history/'+new:{'h1':{'id':'h1','day':2,'at':now}},'history/'+P:None,'reports/r1/pid':new},auth=A)); no('예전 QR로 메시지',M(P,'m9')); yes('새 QR로 메시지',M(new,'m9'))
req('PUT','denticheck/billing/A1234',{'active':False},auth=S); no('이용 중지된 병원이 읽기',req('GET','denticheck/clinics/A1234',auth=A)); yes('중지된 병원이 이용 상태 확인',req('GET','denticheck/billing/A1234',auth=A)); no('병원이 스스로 재개',req('PUT','denticheck/billing/A1234',{'active':True},auth=A)); yes('운영자 읽기',req('GET','denticheck/clinics',auth=S)); no('운영자 추가 시도',req('PUT','denticheck/admins/ua',True,auth=A)); no('운영자 계정이 운영자 추가',req('PUT','denticheck/admins/ua',True,auth=S))
sv={'.sv':'timestamp'}; q='denticheck/hq/'; req('PUT','denticheck/billing/A1234',{'active':True},auth=S)
L={'at':sv,'b':'1','p':3,'n':2,'c':1,'co':now,'m':0,'r':now,'t':1}
yes('병원이 상태 보내기',req('PUT',q+'live/A1234',L,auth=A)); no('다른 병원 상태 꾸미기',req('PUT',q+'live/A1234',L,auth=Bt)); no('로그인 없이 상태 꾸미기',req('PUT',q+'live/A1234',L)); no('상태에 환자 정보 넣기',req('PUT',q+'live/A1234',{**L,'name':'김'},auth=A)); no('시각 속이기',req('PUT',q+'live/A1234',{**L,'at':1},auth=A)); no('없는 병원 상태',req('PUT',q+'live/C1234',L,auth=tok('uc','c1234@denticheck.clinic')))
no('병원이 관제 자료 보기',req('GET','denticheck/hq',auth=A)); no('외부인이 관제 자료 보기',req('GET','denticheck/hq')); yes('운영자가 관제 자료 보기',req('GET','denticheck/hq',auth=S))
nt={'id':'n1','text':'점검 안내','level':'info','at':1,'until':2}
yes('운영자 병원 공지',req('PUT',q+'control/notice/clinic',nt,auth=S)); yes('운영자 환자 공지',req('PUT',q+'control/notice/patient',nt,auth=S)); no('병원이 공지 쓰기',req('PUT',q+'control/notice/patient',nt,auth=A)); no('외부인이 공지 쓰기',req('PUT',q+'control/notice/patient',nt)); yes('환자가 환자 공지 읽기',req('GET',q+'control/notice/patient')); no('환자가 병원 공지 읽기',req('GET',q+'control/notice/clinic')); yes('병원이 병원 공지 읽기',req('GET',q+'control/notice/clinic',auth=A)); yes('공지 내리기',req('DELETE',q+'control/notice/patient',auth=S))
er=lambda i,**k:req('PUT',q+'err/'+i,{**{'at':sv,'app':'patient','msg':'x is not defined','code':'A1234','b':'1','ua':'Chrome'},**k})
yes('앱 오류 알리기',er('e1')); no('오류 기록 덮어쓰기',er('e1')); no('아주 긴 오류',er('e2',msg='x'*301)); no('없는 병원 이름으로 오류',er('e3',code='Z9999')); no('외부인이 오류 읽기',req('GET',q+'err')); no('외부인이 오류 지우기',req('DELETE',q+'err/e1')); yes('운영자가 오류 지우기',req('DELETE',q+'err/e1',auth=S))
au={'at':sv,'by':'boss@x.kr','act':'suspend','code':'A1234'}; yes('운영자 조작 기록',req('PUT',q+'audit/a1',au,auth=S)); no('조작 기록 고치기',req('PUT',q+'audit/a1',{**au,'act':'x'},auth=S)); no('조작 기록 지우기',req('DELETE',q+'audit/a1',auth=S)); no('병원이 조작 기록 쓰기',req('PUT',q+'audit/a2',au,auth=A))
dy={'n':3,'c':1,'o':2,'w':40,'x':30}; yes('병원이 날짜별 건수 보내기',req('PATCH',q+'day/A1234',{'20261226':dy,'20261225':dy},auth=A)); no('다른 병원 건수 꾸미기',req('PATCH',q+'day/A1234',{'20261226':dy},auth=Bt)); no('건수에 환자 정보 넣기',req('PATCH',q+'day/A1234',{'20261226':{**dy,'name':'김'}},auth=A)); no('날짜가 아닌 칸',req('PATCH',q+'day/A1234',{'memo':dy},auth=A)); no('외부인이 건수 보기',req('GET',q+'day'))
yes('운영자 경고 확인',req('PUT',q+'ack/k1',{'at':sv,'by':'boss@x.kr'},auth=S)); no('병원이 경고 확인',req('PUT',q+'ack/k2',{'at':sv,'by':'x'},auth=A))
cm={'stage':'pilot','fee':49000,'next':'2027-01-05','what':'전화','memo':'메모'}; yes('운영자 병원 메모',req('PATCH',q+'crm/A1234',cm,auth=S)); yes('운영자 연락 기록',req('PUT',q+'crm/A1234/log/l1',{'at':1,'text':'통화함','by':'boss@x.kr'},auth=S)); no('병원이 운영자 메모 보기',req('GET',q+'crm/A1234',auth=A)); no('병원이 운영자 메모 고치기',req('PATCH',q+'crm/A1234',cm,auth=A)); no('없는 단계',req('PATCH',q+'crm/A1234',{'stage':'x'},auth=S))
yes('운영자 할 일',req('PUT',q+'todo/t1',{'at':1,'text':'전화','due':'2027-01-05','done':False},auth=S)); no('병원이 할 일 쓰기',req('PUT',q+'todo/t2',{'at':1,'text':'x'},auth=A)); yes('운영자 영업 병원',req('PUT',q+'lead/v1',{'at':1,'name':'새치과','tel':'033','stage':'call','next':'','memo':''},auth=S)); no('외부인이 영업 병원 보기',req('GET',q+'lead')); no('병원이 영업 병원 보기',req('GET',q+'lead',auth=A)); yes('할 일 지우기',req('DELETE',q+'todo/t1',auth=S))
D1=tok('ud','d1234@denticheck.clinic'); cf={'code':'D1234','clinicName':'새 병원'}; req('PUT',q+'control/signup',False,auth=S); no('가입을 닫았을 때 새 병원 등록',req('PUT','denticheck/clinics/D1234/config',cf,auth=D1)); yes('가입을 닫아도 기존 병원은 사용',req('PATCH',c+'config',{'clinicName':'가치과'},auth=A)); req('PUT',q+'control/signup',True,auth=S); yes('가입을 열면 새 병원 등록',req('PUT','denticheck/clinics/D1234/config',cf,auth=D1)); no('병원이 가입 열고 닫기',req('PUT',q+'control/signup',True,auth=A))
print(f'\n{sum(R)} / {len(R)} 통과'); sys.exit(0 if all(R) else 1)
