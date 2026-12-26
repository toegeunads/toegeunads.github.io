"""관제 화면 점검: 가짜 실시간 서버로 확인. python test.py [스크린샷 폴더]"""
import random,asyncio,http.server,json,os,sys,threading,time,datetime
from urllib.parse import urlparse,parse_qs,unquote
from playwright.async_api import async_playwright
H=os.path.dirname(os.path.abspath(__file__)); OUT=sys.argv[1] if len(sys.argv)>1 else '/tmp'; now=lambda:int(time.time()*1000); iso=lambda ago:datetime.datetime.fromtimestamp(time.time()-ago,datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z')
def b36(n):
    n=int(n)
    s=''
    while n: n,r=divmod(n,36); s='0123456789abcdefghijklmnopqrstuvwxyz'[r]+s
    return s
L=lambda **k:{**{'at':now(),'b':'202612270100','p':12,'n':0,'c':0,'co':'','m':0,'r':iso(3000),'t':3},**k}
DB={'denticheck':{'billing':{'C3003':{'active':False,'memo':'계약 종료'}},'owners':{'A1234':{'uid':'u'}},'hq':{'live':{'A1234':L(n=4,c=1,co=iso(1500),m=2),'B2002':L(p=31),'C3003':L(at=now()-9e8),'D4004':L(at=now()-7200000,p=5)},'control':{'signup':True},'err':{'e1':{'at':now()-60000,'app':'patient','msg':'x is not defined @12','code':'A1234'}}},
 'clinics':{c:{'config':{'code':c,'clinicName':n,'clinicPhone':'033-000-0000','createdAt':iso(d)},'reports':{'r'+b36(now()-m)+'abcdefgh':1 for m in ms+([random.Random(c+str(i)).randint(1,60*864)*100000 for i in range({'A1234':170,'B2002':90,'D4004':0}.get(c,8))])}} for c,n,d,ms in (('A1234','예시바른치과',9e6,[1500000]),('B2002','가나다치과의원',8e6,[9e6]),('C3003','옛날치과',2e7,[]),('D4004','라마바치과',4000,[600000,1200000]))}}}
DB['denticheck']['hq'].update({'day':{'A1234':{time.strftime('%Y%m%d',time.localtime(time.time()+32400-86400*k)):{'n':4,'c':k%5==0,'o':3,'w':60+40*(k%4),'x':90} for k in range(14)}},'crm':{'A1234':{'stage':'paid','fee':49000,'next':'2026-01-02','what':'사용 소감 묻기'},'D4004':{'stage':'pilot'},'B2002':{'stage':'demo'}},'todo':{'t1':{'at':1,'text':'리플렛 인쇄 맡기기','due':'2026-01-01','done':False}},'lead':{'v1':{'at':1,'name':'새봄치과','stage':'meet','next':'2027-01-08','memo':'원장님 소개로 연락'}}})
CV=threading.Condition(); V=[0]; DOWN=[False]; PUTS=[]
def node(p):
    n=DB
    for k in p: n=n.get(k) if isinstance(n,dict) else None
    return n
class S(http.server.SimpleHTTPRequestHandler):
    protocol_version='HTTP/1.1'
    def __init__(s,*a,**k): super().__init__(*a,directory=H+'/public',**k)
    def log_message(s,*a): pass
    def end_headers(s):
        for h in json.load(open(H+'/firebase.json'))['hosting']['headers'][0]['headers']: s.send_header(h['key'],h['value'].replace('https://denticheak-pilot-default-rtdb.asia-southeast1.firebasedatabase.app',"'self'"))
        super().end_headers()
    def out(s,b,t='application/json',c=200): s.send_response(c); s.send_header('Content-Type',t); s.send_header('Content-Length',str(len(b))); s.end_headers(); s.wfile.write(b)
    def pth(s): u=urlparse(s.path); return [unquote(x) for x in u.path[:-5].strip('/').split('/')],parse_qs(u.query)
    def do_GET(s):
        if urlparse(s.path).path=='/core.js': return s.out(open(H+'/public/core.js',encoding='utf-8').read().replace('https://denticheak-pilot-default-rtdb.asia-southeast1.firebasedatabase.app','').encode(),'text/javascript')
        if not s.path.startswith('/denticheck/'): return super().do_GET()
        p,q=s.pth()
        if DOWN[0]: return s.out(b'{}',c=503)
        if 'event-stream' in s.headers.get('Accept',''):
            s.send_response(200); s.send_header('Content-Type','text/event-stream'); s.send_header('Connection','close'); s.end_headers(); seen=None
            try:
                while not DOWN[0]:
                    d=json.dumps({'path':'/','data':node(p)}); s.wfile.write(('event: put\ndata: '+d+'\n\n').encode() if d!=seen else b'event: keep-alive\ndata: null\n\n'); s.wfile.flush(); seen=d
                    with CV: CV.wait(1)
            except OSError: pass
            s.close_connection=True; return
        v=node(p); s.out(json.dumps({k:True for k in v} if 'shallow' in q and isinstance(v,dict) else v).encode())
    def wr(s,v):
        p,_=s.pth(); n=DB
        for k in p[:-1]: n=n.setdefault(k,{})
        if isinstance(v,dict) and v.get('at')=={'.sv':'timestamp'}: v['at']=now()
        if v is None: n.pop(p[-1],None)
        else: n[p[-1]]=v
        PUTS.append(('/'.join(p[1:]),v))
        with CV: CV.notify_all()
        s.out(json.dumps(v).encode())
    def do_PUT(s): s.wr(json.loads(s.rfile.read(int(s.headers['Content-Length']))))
    def do_PATCH(s): v=json.loads(s.rfile.read(int(s.headers['Content-Length']))); p,_=s.pth(); o=dict(node(p) or {}); o.update(v); s.wr({k:x for k,x in o.items() if x is not None})
    def do_DELETE(s): s.wr(None)
srv=http.server.ThreadingHTTPServer(('127.0.0.1',8790),S); srv.daemon_threads=True; threading.Thread(target=srv.serve_forever,daemon=True).start()
R=[]
def ok(n,c,i=''): R.append(bool(c)); print(('통과  ' if c else '실패  ')+n+('' if c else f'  → {i}'),flush=True)
async def until(g,js,ms=9000):
    for _ in range(ms//100):
        if await g.evaluate(js): return True
        await asyncio.sleep(.1)
    return False
async def main():
    async with async_playwright() as p:
        x=os.environ.get('CHROME'); b=await p.chromium.launch(args=['--no-sandbox'],**({'executable_path':x} if x else {})); E=[]
        async def new(w,h):
            g=await (await b.new_context(viewport={'width':w,'height':h},locale='ko-KR',timezone_id='Asia/Seoul')).new_page(); g.on('pageerror',lambda e:E.append(str(e))); g.on('console',lambda m:E.append(m.text) if 'Content Security' in m.text else None)
            async def au(r): d=r.request.post_data or ''; bad='"password":"wrong"' in d; await r.fulfill(status=400 if bad else 200,json={'error':{'message':'INVALID_LOGIN_CREDENTIALS'}} if bad else {'idToken':'t','refreshToken':'r','expiresIn':'3600'},headers={'access-control-allow-origin':'*'})
            await g.route('**/*googleapis.com/**',au); await g.route('https://toegeunads.github.io/**',lambda r:r.fulfill(json={'build':'202612270100'},headers={'access-control-allow-origin':'*'})); await g.route('https://api.github.com/**',lambda r:r.fulfill(json=[{'commit':{'message':'보안 강화\n\nx','committer':{'date':iso(90000)}}}] if '/commits' in r.request.url else {'workflow_runs':[{'conclusion':'failure' if k==6 else 'success','status':'completed','updated_at':iso(40000+86400*k)} for k in range(20)]},headers={'access-control-allow-origin':'*'}))
            await g.goto('http://127.0.0.1:8790/'); return g
        async def login(g,pw='right'): await g.fill('#email','boss@x.kr'); await g.fill('#pw',pw); await g.click('#loginForm button')
        T=lambda s:f"(document.querySelector('{s}')||{{innerText:''}}).innerText"
        g=await new(1366,850); await g.screenshot(path=OUT+'/hq_login.png'); await login(g,'wrong'); ok('틀린 비밀번호 거절',await until(g,T('#loginErr')+".includes('맞지 않습니다')")); await login(g)
        ok('실시간 연결',await until(g,T('#conn')+"==='실시간 연결됨'")); ok('접속 병원 수',await until(g,T('#now')+".includes('4곳 중 2곳')"),await g.inner_text('#now')); al=await g.inner_text('#alerts'); ok('오래된 긴급 경고','예시바른치과에 긴급 기록 1건' in al,al); ok('화면 꺼진 병원에 온 기록 경고',await until(g,T('#alerts')+".includes('라마바치과 화면이 꺼진 뒤 기록 2건')")); ok('새 병원 알림','새 병원이 등록했습니다: 라마바치과' in await g.inner_text('#alerts')); ok('점검 결과',await until(g,T('#svc')+".includes('통과')")); await g.wait_for_timeout(500); await g.screenshot(path=OUT+'/hq_main.png',full_page=True)
        ok('오늘 할 일','사용 소감 묻기' in await g.inner_text('#due') and '리플렛' in await g.inner_text('#due')); ok('병원 상태판에 이유',"처리하지 않음" in await g.inner_text('[data-k=tA1234]'))
        n0=await g.locator('.al').count(); await g.click('.al.crit [data-a=ack]'); ok('경고 확인하면 내려감',await until(g,f"document.querySelectorAll('.al').length==={n0-1}&&!!document.querySelector('.acked')")); ok('확인 기록',any(q[0].startswith('hq/ack/') for q in PUTS))
        DB['denticheck']['hq']['live']['B2002']=L(n=1,c=1,co=iso(5))
        with CV: CV.notify_all()
        ok('새 긴급이 새로고침 없이 바로 보임',await until(g,T('#now')+".includes('2건')",2500))
        V=lambda v:g.click(f'#nav [data-v={v}]')
        await V('clinics'); ok('병원 목록',await until(g,"document.querySelectorAll('#list .row').length===5")); await g.wait_for_timeout(200); await g.screenshot(path=OUT+'/hq_clinics.png',full_page=True); await g.click('[data-k=foff]'); ok('이용 중지만 보기',await until(g,"document.querySelectorAll('#list .row').length===2")); await g.click('[data-k=fall]'); await g.fill('#q','라마'); ok('검색',await until(g,"document.querySelectorAll('#list .row').length===2")); await g.wait_for_timeout(1300); ok('검색어가 지워지지 않음',await g.input_value('#q')=='라마'); await g.fill('#q','')
        async with g.expect_download() as d: await g.click('[data-a=csv]')
        t=open(await (await d.value).path(),encoding='utf-8-sig').read(); ok('엑셀용 파일','"예시바른치과"' in t and t.count('\n')==4,t[:200])
        await g.click('[data-k=rA1234]'); await g.wait_for_timeout(300); await g.screenshot(path=OUT+'/hq_clinic.png'); await g.select_option('#stage','pilot'); await g.fill('#fee','99,000'); await g.fill('#memo','원장님 화요일 휴무'); await g.fill('#paid','2027-01-10'); await g.wait_for_timeout(1300); await g.click('[data-a=save]'); ok('관리 정보 저장',await until(g,T('#toast')+".includes('저장했습니다')") and DB['denticheck']['hq']['crm']['A1234']['fee']==99000 and DB['denticheck']['billing']['A1234']['paidUntil']=='2027-01-10' and 'memo' not in {k:v for k,v in DB['denticheck']['billing']['A1234'].items() if v},DB['denticheck']['billing'])
        await g.fill('#ltx','통화함 <img src=x>'); await g.click('[data-a=crmLog]'); ok('연락 기록',await until(g,T('#clog')+".includes('통화함 <img')"))
        await g.click('[data-a=suspend]'); await g.click('#no'); ok('취소하면 그대로',DB['denticheck']['billing']['A1234'].get('active') is not False); await g.click('[data-k=rA1234]'); await g.click('[data-a=suspend]'); await g.click('#ok'); ok('이용 중지',await until(g,"!!document.querySelector('[data-k=rA1234].sus')")); await g.click('[data-k=rA1234]'); await g.click('[data-a=resume]'); ok('이용 재개',await until(g,"!document.querySelector('[data-k=rA1234].sus')"))
        await g.click('#leads [data-k=lv1]'); await g.select_option('#ls','trial'); await g.click('#ff .pri'); ok('영업 병원 고치기',await until(g,T('#leads')+".includes('시험 이용 논의')")); await g.click('section [data-a=lead]:not([data-i])'); await g.fill('#ln','하늘치과'); await g.click('#ff .pri'); ok('영업 병원 추가',await until(g,T('#leads')+".includes('하늘치과')"))
        await g.click('[data-k=rA1234]'); await g.click('[data-a=reset]'); await g.click('#ok'); ok('초기화 번호',await until(g,"/^[2-9A-Z]{4}-[2-9A-Z]{4}-[2-9A-Z]{4}$/.test((document.querySelector('.key')||{}).innerText||'')") and 'reset' in DB['denticheck']['owners']['A1234']); await g.click('[data-a=shut]')
        await V('trend'); ok('추이 차트',await until(g,"document.querySelectorAll('#cday .hit').length===30&&!!document.querySelector('#crsp .ln')&&document.querySelectorAll('#cheat rect').length===168")); await g.wait_for_timeout(200); await g.screenshot(path=OUT+'/hq_trend.png',full_page=True); await g.click('[data-k=g90]'); ok('90일로 바꾸기',await until(g,"document.querySelectorAll('#cday .hit').length===90")); await g.select_option('#only','B2002'); ok('병원 하나만',await until(g,T('#tsum')+".includes('91건')"),await g.inner_text('#tsum')); await g.hover('#cday .hit >> nth=80'); ok('숫자 풍선',await g.is_visible('#tip'))
        await V('service'); ok('서비스 상태',await until(g,"document.querySelectorAll('#sv .dot.on').length===5"),await g.inner_text('#sv')); ok('점검 이력',await until(g,"document.querySelectorAll('#cup .okb').length===19&&document.querySelectorAll('#cup .s2').length===1"),await g.inner_text('#cup')); ok('배포 기록',await until(g,T('#dep')+".includes('보안 강화')")); await g.screenshot(path=OUT+'/hq_service.png',full_page=True); await g.click('[data-a=errFix]'); await g.click('#ok'); ok('오류 해결 처리',await until(g,T('#ers')+".includes('없습니다')"))
        await V('ops'); await g.click('[data-k=su]'); ok('새 병원 가입 닫기',await until(g,"document.querySelector('[data-k=su]').getAttribute('aria-checked')==='false'") and DB['denticheck']['hq']['control']['signup'] is False); await g.click('[data-k=nclinic]'); await g.fill('#nt','<b>오늘 밤 11시</b> 점검합니다'); await g.wait_for_timeout(1300); ok('쓰는 중에 화면이 갱신돼도 글이 남음',await g.input_value('#nt')!=''); await g.click('#ff .pri'); ok('병원 공지',await until(g,T('#ctl')+".includes('<b>오늘 밤 11시</b>')")); await g.click('[data-k=nclinic]'); ok('공지 내리기',await until(g,"!"+T('#ctl')+".includes('오늘 밤')"))
        await g.click('[data-k=tn]'); await g.fill('#tt','견적 보내기'); await g.click('#ff .pri'); ok('할 일 추가',await until(g,T('#todo')+".includes('견적 보내기')")); await g.click('[data-k=ct1]'); ok('할 일 끝냄',await until(g,"!!document.querySelector('.todo.done')")); await g.click('[data-a=report][data-i="7"]'); rt=await g.input_value('#rt'); ok('주간 보고','회복 기록' in rt and '예시바른치과' in rt,rt); print(rt); await g.click('[data-a=shut]'); ok('조작 기록 남음','이용 중지' in await g.inner_text('#aud')); await g.wait_for_timeout(200); await g.screenshot(path=OUT+'/hq_ops.png',full_page=True)
        await g.evaluate("act=Date.now()-11*60000"); ok('10분 안 쓰면 조작 잠김',await until(g,"T.locked",2500)); n=len(PUTS); await g.click('[data-k=su]'); await g.fill('#upw','wrong'); await g.keyboard.press('Enter'); ok('잠기면 비밀번호 필요',await until(g,T('#uerr')+".includes('맞지 않습니다')") and len(PUTS)==n); await g.fill('#upw','right'); await g.keyboard.press('Enter'); ok('풀면 이어서 실행',await until(g,"!T.locked&&document.querySelector('[data-k=su]').getAttribute('aria-checked')==='true'"))
        await g.keyboard.press('1'); await g.click('#wall'); await g.wait_for_timeout(500); await g.screenshot(path=OUT+'/hq_wall.png'); ok('전광판',await g.evaluate("document.body.classList.contains('wall')")); await g.click('#wall'); ok('전광판 끝내기',await until(g,"!document.body.classList.contains('wall')"))
        DOWN[0]=True
        with CV: CV.notify_all()
        ok('서버가 끊기면 표시',await until(g,T('#conn')+"!=='실시간 연결됨'")); await g.evaluate("service()"); DOWN[0]=False; ok('저절로 다시 연결',await until(g,T('#conn')+"==='실시간 연결됨'",15000))
        ok('저장소에 로그인 정보가 남지 않음',await g.evaluate("!JSON.stringify(localStorage).includes('boss')"))
        m=await new(360,780); await login(m); await until(m,T('#now')+".includes('곳이 접속')"); await until(m,"T.rep.D4004"); await m.wait_for_timeout(400); await m.screenshot(path=OUT+'/hq_m.png',full_page=True); 
        for v in ('now','clinics','trend','service','ops'): await m.click(f'#nav [data-v={v}]'); await m.wait_for_timeout(350); await m.screenshot(path=OUT+f'/m_{v}.png',full_page=True); ok('휴대폰에서 가로로 안 넘침: '+v,await m.evaluate("document.documentElement.scrollWidth<=innerWidth"),await m.evaluate("document.documentElement.scrollWidth"))
        ok('오류 없음',not E,E[:3]); await b.close()
asyncio.run(main()); print(sum(R),'/',len(R),'통과'); sys.exit(0 if all(R) else 1)
