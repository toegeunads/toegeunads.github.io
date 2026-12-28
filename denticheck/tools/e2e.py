"""덴티체크 송수신 점검: 환자 앱과 병원 관리 OS를 동시에 띄워 기록·메시지·예약을 주고받는다.
실제 서버(Firebase)에는 접속하지 않고, 보안 규칙을 흉내 낸 가짜 서버를 메모리에 둔다.
실행: python denticheck/tools/e2e.py [스크린샷 폴더]   (필요: pip install playwright, playwright install chromium)
"""
import asyncio,base64,json,os,re,sys,threading,functools,http.server
from urllib.parse import urlparse,unquote,parse_qs
from playwright.async_api import async_playwright
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),'..','..'))
OUT=sys.argv[1] if len(sys.argv)>1 else None
CODE='A1234'; MAIL='a1234@denticheck.clinic'
DB={}; DENIED=[]; OFF={'patient':False}
RESULT=[]
def ok(name,cond,info=''):
    RESULT.append(bool(cond)); print(('통과  ' if cond else '실패  ')+name+('' if cond or not info else '  → '+str(info)),flush=True)
def get(p):
    n=DB
    for k in p:
        if not isinstance(n,dict) or k not in n: return None
        n=n[k]
    return n
def put(p,v):
    n=DB
    for k in p[:-1]: n=n.setdefault(k,{})
    if v is None: n.pop(p[-1],None)
    else: n[p[-1]]=json.loads(json.dumps(v))
def prune(v):
    if isinstance(v,dict):
        o={k:prune(x) for k,x in v.items()}; o={k:x for k,x in o.items() if x not in (None,{},[])}; return o or None
    if isinstance(v,list): return [prune(x) for x in v] or None
    return v
def allowed(m,p,new,clinic):
    """database.rules.json 과 같은 판단"""
    if clinic:
        if p[:2]==['denticheck','owners']:
            d=get(p) or {}; new=new or {}
            return m=='PUT' and (not d or d.get('uid')==new.get('uid') or ('uid' not in d and d.get('reset') and d['reset']==new.get('key')))
        return p[:1]==['denticheck'] and (get(['denticheck','owners',CODE]) or {'uid':clinic}).get('uid')==clinic
    if m=='GET' and p in (['denticheck','hq','control','signup'],['denticheck','hq','control','notice','patient']): return True
    c=p[:3]; r=p[3:]
    if p[:2]!=['denticheck','clinics'] or not r: return False
    if m=='GET': return r==['config'] or (r[0] in('patients',) and len(r)==2) or (r[0] in('messages','history') and len(r)>=2 and len(r[1])>=16)
    if m!='PUT' or get(p) is not None or new is None: return False
    has=lambda pid:get(c+['patients',pid]) is not None and not get(c+['patients',pid]).get('revoked')
    if r[0]=='reports' and len(r)==2: return all(k in new for k in('id','code','createdAt')) and new['id']==r[1] and new['code']==p[2] and (not new.get('pid') or has(new['pid']))
    if r[0]=='messages' and len(r)==3: return new.get('from')=='patient' and has(r[1]) and new.get('id')==r[2] and 0<len(new.get('text',''))<=1000 and set(new)<={'id','from','text','at','type','want','handled','readAt'}
    if r[0]=='messages' and len(r)==4 and r[3]=='readAt': return (get(p[:-1]) or {}).get('from')=='clinic'
    if r[0]=='history' and len(r)==3: return has(r[1]) and all(k in new for k in('id','day','at'))
    return False
def tok(uid): return 'h.'+base64.urlsafe_b64encode(json.dumps({'user_id':uid}).encode()).decode().rstrip('=')+'.s'
def jwt_uid(qs):
    if 'auth' not in qs: return None
    b=qs['auth'][0].split('.')[1]; return json.loads(base64.urlsafe_b64decode(b+'='*(-len(b)%4)))['user_id']
USERS={MAIL:('u1','test-only')} # 가짜 로그인 서버
async def db_route(who,route):
    q=route.request; u=urlparse(q.url); m=q.method
    if OFF.get(who): return await route.abort()
    await asyncio.sleep(.04)
    p=[unquote(x) for x in u.path[:-5].strip('/').split('/')]; qs=parse_qs(u.query)
    body=prune(json.loads(q.post_data)) if q.post_data else None
    if not allowed(m,p,body,jwt_uid(qs)):
        DENIED.append((who,m,'/'.join(p[2:]))); return await route.fulfill(status=401,json={'error':'Permission denied'})
    if m=='GET':
        v=get(p)
        if 'shallow' in qs and isinstance(v,dict): v={k:True for k in v}
        return await route.fulfill(content_type='application/json',body=json.dumps(v))
    if m=='PUT': put(p,body)
    elif m=='PATCH':
        for k,v in json.loads(q.post_data).items(): put(p+k.split('/'),prune(v))
    elif m=='DELETE': put(p,None)
    await route.fulfill(content_type='application/json',body=json.dumps(body))
async def auth_route(route):
    q=route.request; u=q.url; d=json.loads(q.post_data) if q.post_data and q.post_data[0]=='{' else {}; m=d.get('email'); bad=lambda t:route.fulfill(status=400,json={'error':{'message':t}})
    if 'signInWithPassword' in u:
        if m not in USERS or USERS[m][1]!=d['password']: return await bad('INVALID_LOGIN_CREDENTIALS')
    elif 'signUp' in u:
        if m in USERS: return await bad('EMAIL_EXISTS')
        USERS[m]=('u'+str(len(DENIED)+len(USERS)+7),d['password'])
    t=tok(USERS.get(m or MAIL,USERS.get(MAIL,('gone',)))[0]); await route.fulfill(json={'email':MAIL,'idToken':t,'refreshToken':'r','expiresIn':'3600','id_token':t,'refresh_token':'r','expires_in':'3600'})
ERR=[]
async def page(b,who,w,h,**kw):
    c=await b.new_context(viewport={'width':w,'height':h},service_workers='block',locale='ko-KR',timezone_id='Asia/Seoul',**kw)
    await c.route('**/*firebasedatabase.app/**',functools.partial(db_route,who)); await c.route('**/*googleapis.com/**',auth_route)
    p=await c.new_page(); p.on('console',lambda m:ERR.append(who+' CSP: '+m.text[:200]) if 'Content Security' in m.text else None); p.on('pageerror',lambda e:ERR.append(who+': '+str(e))); p.on('requestfailed',lambda r:None)
    p.on('response',lambda r:ERR.append(f'{who}: {r.status} {r.url}') if r.status>=400 and 'firebasedatabase' not in r.url else None)
    return p
async def until(p,js,ms=9000):
    for _ in range(int(ms/100)): # wait_for_function 은 eval 을 써서 CSP에 막힘
        try:
            if await p.evaluate(js): return True
        except Exception: pass
        await asyncio.sleep(.1)
    return False
N=[0]
async def shot(p,name):
    N[0]+=1
    if OUT: await p.wait_for_timeout(700); await p.screenshot(path=os.path.join(OUT,f'{N[0]:02d}_{name}.png'))
async def layout(p,name):
    r=await p.evaluate("""()=>{const W=innerWidth,bad=[];document.querySelectorAll('body *').forEach(e=>{if(e.closest('svg,#splash,#intro,.card3d,#card3d,.jump')||!e.offsetParent)return;const b=e.getBoundingClientRect();
      if(b.width&&(b.right>W+2||b.left<-2)&&!e.closest('[style*=overflow],.tbl-wrap'))bad.push('넘침 '+e.className+' '+Math.round(b.right));
      if(/^(BUTTON|A|SPAN|B)$/.test(e.tagName)&&getComputedStyle(e).textOverflow!=='ellipsis'&&e.scrollWidth>e.clientWidth+2&&getComputedStyle(e).overflowX==='hidden')bad.push('잘림 '+e.innerText.slice(0,20))});
      return [document.documentElement.scrollWidth>W+1?['가로 스크롤 '+document.documentElement.scrollWidth]:[],bad.slice(0,4)].flat()}""")
    ok('화면 배치: '+name,not r,r)
async def report(p,memo,pain='2',yes=(),step2=('stopped','swollen')):
    """보통 화면에서 기록 한 번 보내기"""
    await p.evaluate("dcTab('recover')"); 
    if await p.query_selector('[data-act=restart]'): await p.click('[data-act=restart]')
    if await p.get_attribute('[data-act=confirmId]','aria-pressed')!='true': await p.click('[data-act=confirmId]')
    await p.click('[data-act=next]')
    await p.click(f'[data-k=bleeding][data-v={step2[0]}]'); await p.click(f'[data-k=swelling][data-v={step2[1]}]'); await p.click(f'[data-k=pain][data-v="{pain}"]'); await p.click('[data-act=next]')
    for k in await p.evaluate("signQs().map(q=>q[0])"): await p.click(f'[data-act=sign][data-k={k}][data-v={"yes" if k in yes else "no"}]')
    await p.click('[data-act=next]'); await p.click('[data-k=med][data-v=yes]'); await p.fill('[data-field=memo]',memo); await p.click('[data-act=submit]')
async def main():
    H=type('H',(http.server.SimpleHTTPRequestHandler,),{'log_message':lambda *a:None})
    s=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(H,directory=ROOT)); threading.Thread(target=s.serve_forever,daemon=True).start()
    base=f'http://localhost:{s.server_port}/denticheck/'
    put(['denticheck','clinics',CODE,'config'],{'code':CODE,'clinicName':'점검용 예시치과','clinicPhone':'033-000-0000','createdAt':'2026-12-01T00:00:00Z','hours':'평일 09:30 ~ 18:30\n점심 13:00 ~ 14:00\n토요일 09:30 ~ 14:00\n일요일·공휴일 휴진'}); put(['denticheck','billing',CODE],{'active':True})
    async with async_playwright() as pw:
        exe='/usr/bin/google-chrome'; b=await pw.chromium.launch(args=['--no-sandbox'],**({'executable_path':exe} if os.path.exists(exe) else {}))
        # 1. 병원 로그인, 환자 등록
        c=await page(b,'clinic',1366,768); await c.goto(base+'clinic/'); await c.wait_for_timeout(2600)
        await c.fill('#lCode',CODE); await c.fill('#lPw','test-only'); await c.click('[data-act=loginGo]')
        ok('병원 로그인',await until(c,"ST.conn==='ok'&&!document.body.classList.contains('gating')"))
        async def reg(name,easy):
            await c.evaluate("go('register')"); await c.fill('[data-ff=name]',name); await c.fill('[data-ff=phone]','010-0000-0000')
            d=await c.evaluate("addDays(ymd(today0()),-3)"); await c.fill('[data-ff=surgeryDate]',d); await c.fill('[data-imp="0"][data-f=site]','46'); await c.fill('[data-imp="0"][data-f=maker]','오스템 (Osstem)')
            await c.fill('[data-ff=gName]','보호자'); await c.fill('[data-ff=gPhone]','010-1111-1111')
            if easy: await c.click('.easyc')
            await c.click('[data-act=savePatient]'); await until(c,"document.querySelector('#guideTxt')")
            link=re.search(r'http\S+pid=\S+',await c.input_value('#guideTxt')).group(0); await c.click('[data-act=closeModal]'); return link
        L1=await reg('가나다',False); L2=await reg('라마바',True); pid=L1.split('pid=')[1]; pid2=L2.split('pid=')[1]
        ok('환자 등록과 개인 링크',get(['denticheck','clinics',CODE,'patients',pid]) and get(['denticheck','clinics',CODE,'patients',pid2]))
        await c.evaluate("go('monitor')")
        # 2. 환자(보통 화면): 연결, 동의, 정상 기록
        a=await page(b,'patient',390,844); await a.goto(L1); await a.wait_for_timeout(3200)
        await a.click('[data-act=introGo][data-ez="0"]'); await a.wait_for_selector('#consentChk'); await a.wait_for_timeout(700); await a.click('#consentChk'); await a.click('[data-act=consentAgree]'); await a.wait_for_timeout(500)
        ok('환자 앱에 병원 이름과 카드 연결',await a.evaluate("S.clinic.clinicName==='점검용 예시치과'&&S.patient.name==='가나다'"))
        await layout(a,'환자 홈'); await shot(a,'patient_home')
        await report(a,'첫 기록'); ok('기록 전송 완료 화면',await until(a,"S.done&&S.done.state==='ok'")); await shot(a,'patient_done')
        ok('병원 명단에 기록 도착 (9초 안)',await until(c,"document.querySelector('#list').innerText.includes('가나다')"))
        ok('회복 추이 저장',await until(a,"1") and len([k for k in (get(['denticheck','clinics',CODE,'history',pid]) or {}) if k[0]!='_'])==1)
        # 3. 긴급 기록
        await report(a,'냄새가 나요','4',('infection',)); ok('환자에게 전화 안내',await until(a,"document.querySelector('#app').innerText.includes('바로 전화')")); await shot(a,'patient_urgent')
        ok('병원에 긴급 알림 띠',await until(c,"document.querySelector('#alertbar').classList.contains('on')")); await shot(c,'clinic_alert')
        ok('안 연 기록은 새 기록으로 표시',await c.evaluate("document.querySelectorAll('.item.fresh').length===2")); await shot(c,'clinic_fresh')
        await c.click('[data-act=goMonitorAlert]'); await c.click('.item'); ok('환자가 쓴 말이 기록지에 보임',await until(c,"document.querySelector('#insp').innerText.includes('냄새가 나요')"))
        ok('알림 띠가 사라짐',not await c.evaluate("document.querySelector('#alertbar').classList.contains('on')")); await layout(c,'병원 기록지'); await shot(c,'clinic_sheet')
        await c.fill('#cmemo','쓰는 중인 메모'); await c.wait_for_timeout(5000); ok('자동 조회 중에도 쓰던 메모 유지',await c.input_value('#cmemo')=='쓰는 중인 메모')
        same=await c.evaluate("new Promise(r=>{const e=document.querySelector('.item');setTimeout(()=>r(e.isConnected),9000)})"); ok('자동 조회가 명단을 다시 그려 클릭을 끊지 않음',same)
        ok('연 기록은 새 기록 표시가 사라지고 서버에 남음',await c.evaluate("reportList().filter(isFresh).length===1") and any(x.get('openedAt') for x in get(['denticheck','clinics',CODE,'reports']).values())); await shot(c,'clinic_opened')
        await c.click('[data-act=saveMemo]'); await c.click('[data-act=status][data-s=called]'); await c.wait_for_timeout(500)
        await shot(c,'clinic_done')
        ok('처리 상태와 메모 저장',any(r.get('status')=='called' and r.get('clinicMemo')=='쓰는 중인 메모' for r in get(['denticheck','clinics',CODE,'reports']).values()))
        # 4. 메시지 왕복
        await a.evaluate("ACT.restart();dcTab('home')"); await c.evaluate(f"sendMsg('{pid}','배너 확인용',true)"); ok('앱을 보는 중 새 메시지 배너',await until(a,"document.querySelector('#dcb').classList.contains('on')",22000)); await layout(a,'메시지 배너'); await shot(a,'patient_banner'); await a.click('#dcb'); await a.wait_for_timeout(400); ok('배너를 누르면 메시지가 열림',await a.evaluate("!!document.querySelector('#bubs')"))
        await a.evaluate("dcTab('msg')"); await a.fill('#msgText','밥 먹어도 되나요?'); await a.click('[data-act=msgSend]'); ok('환자 메시지 전송',await until(a,"document.querySelector('#bubs').innerText.includes('밥 먹어도')"))
        ok('병원에 안 읽은 메시지 표시 (13초 안)',await until(c,f"unreadOf('{pid}')===1",13500))
        await c.evaluate(f"ST.msgSel='{pid}';go('messages')"); await c.fill('#mtext','내일부터 드셔도 됩니다'); await c.click('[data-act=msgSend]')
        ok('환자가 메시지를 보고 있을 때 답장 도착 (8초 안)',await until(a,"document.querySelector('#bubs').innerText.includes('내일부터')",8000)); await a.wait_for_timeout(300)
        ok('환자 화면의 병원 확인 표시 (8초 안)',await until(a,"document.querySelector('#bubs').innerText.includes('병원 확인')",8000))
        ok('병원 화면의 읽음 표시 (8초 안)',await until(c,"document.querySelector('#mbody').innerText.includes('· 읽음')",8000)); await layout(a,'환자 메시지'); await layout(c,'병원 메시지'); await shot(a,'patient_msg'); await shot(c,'clinic_msg')
        # 5. 예약
        await a.click('[data-act=bookOpen]'); await a.wait_for_timeout(500); await layout(a,'예약 창')
        T="[...document.querySelectorAll('.bkg:not(.one) .bkt')].map(b=>+b.dataset.v)"
        async def day(n): return await a.evaluate("n=>{const d=today0();do d.setDate(d.getDate()+1);while(d.getDay()!==n);const e=document.querySelector('#bkDate');e.value=ymd(d);e.dispatchEvent(new Event('change',{bubbles:true}));return "+T+"}",n)
        wed=await day(3); ok('평일 예약 시간이 진료 시간과 맞음',wed[0]==570 and wed[-1]==1080 and 780 not in wed and 810 not in wed and 840 in wed,wed); sat=await day(6); ok('토요일은 오후 2시 전까지만',sat[-1]==750,sat)
        ok('쉬는 날은 시간을 고를 수 없음',await day(0)==[] and '쉬는 날' in await a.inner_text('#bkTimes')); await day(3); await a.click('[data-act=bookSend]'); ok('시간을 안 고르면 보내지 않음',await a.evaluate("!!document.querySelector('#bkTimes')"))
        await a.click('.bkt[data-v="870"]'); await shot(a,'booking'); await a.click('[data-act=bookSend]'); ok('예약 요청이 평생 관리에 표시',await until(c,"bookingsOpen().length===1",13500))
        ok('병원에 희망 시간이 보임','오후 2:30' in await c.evaluate("bookingsOpen()[0].want")); await c.evaluate("go('care')"); await shot(c,'clinic_care'); await c.click('[data-act=bookDone]')
        ok('환자 화면의 예약 처리됨 표시 (8초 안)',await until(a,"document.querySelector('#bubs').innerText.includes('예약 처리됨')",8000))
        # 6. 인터넷 끊김
        OFF['patient']=True; await report(a,'끊긴 상태에서 보낸 기록','3'); ok('끊김 안내',await until(a,"S.done&&S.done.state==='fail'")); await shot(a,'patient_offline')
        await a.reload(); await a.wait_for_timeout(2500); ok('인터넷 없이 카드 보기',await a.evaluate("!!S.patient&&!S.loadError"))
        n0=len(get(['denticheck','clinics',CODE,'reports'])); OFF['patient']=False; await a.reload(); ok('앱을 다시 열면 못 보낸 기록 자동 전송',await until(a,"!LS.get('denticheck.patient.pending',null)",9000) and any(r.get('memo')=='끊긴 상태에서 보낸 기록' for r in get(['denticheck','clinics',CODE,'reports']).values()))
        await a.wait_for_timeout(1500); ok('다시 보낸 기록이 중복되지 않음',len(get(['denticheck','clinics',CODE,'reports']))==n0+1)
        OFF['clinic']=True; ok('병원 화면에 연결 끊김 표시',await until(c,"document.querySelector('#tbConn').innerText.includes('끊겼습니다')")); await layout(c,'병원 연결 끊김'); OFF['clinic']=False; ok('연결 자동 회복',await until(c,"ST.conn==='ok'"))
        # 7. 어르신 화면
        e=await page(b,'patient',360,740); await e.goto(L2); await e.wait_for_timeout(3300); ok('병원에서 지정한 어르신 화면 적용',await e.evaluate("isEasy()")); await layout(e,'어르신 홈'); await shot(e,'easy_home')
        for w in (320,360,412):
            await e.set_viewport_size({'width':w,'height':740}); await e.wait_for_timeout(250); g=await e.evaluate("(()=>{const r=document.createRange();r.selectNodeContents(document.querySelector('.brand b'));return document.querySelector('#btnBig').getBoundingClientRect().left-r.getBoundingClientRect().right})()"); ok(f'어르신 화면 상단 글자와 버튼 간격 ({w}px)',g>=6,g); await layout(e,f'어르신 홈 {w}px')
        await e.set_viewport_size({'width':360,'height':740})
        await e.click('[data-act=ezStart]')
        for i in range(20):
            await e.wait_for_timeout(700); k=await e.evaluate("(ezQs()[S.ezI]||{}).k")
            if i in(1,4): await layout(e,'어르신 질문 '+k)
            if k=='send': break
            if k=='consent': await e.click('[data-act=ezConsent][data-v="1"]')
            elif k=='confirm': await e.click('[data-act=ezYN][data-v="1"]')
            elif k.startswith('sign_'): await e.click('[data-act=ezYN][data-v="0"]')
            else: await e.click('[data-act=ezPick] >> nth=0')
            await until(e,f"(ezQs()[S.ezI]||{{}}).k!=='{k}'",6000)
        await layout(e,'어르신 보내기 확인'); await e.click('[data-act=ezSend]'); ok('어르신 화면에서 전송',await until(e,"S.done&&S.done.state==='ok'")); await shot(e,'easy_done')
        ok('병원에 도착',await until(c,"reportList().some(r=>r.name==='라마바')"))
        await e.click('[data-act=ezHomeDone]'); await c.evaluate(f"sendMsg('{pid2}','검진 안내입니다',true)")
        ok('어르신 홈에 새 메시지 표시 (22초 안)',await until(e,"document.querySelector('#app').innerText.replace(/\\s+/g,' ').includes('새 메시지 1개')",22000))
        await e.evaluate("dcTab('msg')"); await e.wait_for_timeout(500); ok('메시지 알림을 누르면 메시지가 열림',await e.evaluate("!!document.querySelector('#bubs')&&document.querySelector('#bubs').innerText.includes('검진 안내')")); await layout(e,'어르신 메시지'); await shot(e,'easy_msg')
        await e.evaluate("ACT.ezHome();ACT.ezStart()"); await e.wait_for_timeout(500); ok('두 번째부터 본인 확인 생략',await e.evaluate("ezQs()[0].k==='bleeding'&&!ezQs().some(q=>q.k==='day')"))
        await e.evaluate("ezGo(ezQs().findIndex(q=>q.k==='sign_emergency'))"); await e.click('[data-act=ezYN][data-v="1"]'); await e.wait_for_timeout(500)
        ok('응급이면 119 버튼이 화면 안에 보임',await e.evaluate("(()=>{const r=document.querySelector('a[href=\"tel:119\"]').getBoundingClientRect(),b=document.querySelector('.ezbar').getBoundingClientRect();return r.top>0&&r.bottom<=b.top})()")); await shot(e,'easy_119'); await e.click('[data-act=ezUndo]'); ok('잘못 눌렀어요로 되돌리기',await until(e,"!!document.querySelector('[data-act=ezYN]')"))
        for w,h in ((320,640),(360,740),(412,915)):
            await e.set_viewport_size({'width':w,'height':h})
            for k in ('bleeding','pain','sign_infection','med','send'):
                await e.evaluate("k=>{S.r.bleeding='stopped';S.r.swelling='better';S.r.pain=1;S.r.med='yes';ezGo(ezQs().findIndex(q=>q.k===k))}",k); await e.wait_for_timeout(750)
                g=await e.evaluate("(()=>{window.scrollTo(0,9e9);const a=[...document.querySelectorAll('.ezans button,.ezsum button')].pop().getBoundingClientRect(),b=document.querySelector('.ezbar').getBoundingClientRect();window.scrollTo(0,0);return b.top-a.bottom})()"); 
                if g<0 or (w,k)==(412,'send'): ok(f'어르신 {k} {w}px 답 버튼이 아래 줄에 가리지 않음',g>=0,g)
            await layout(e,f'어르신 질문 {w}px')
        await e.set_viewport_size({'width':360,'height':740}); await e.evaluate("ACT.ezHome()")
        # 듣기 버튼: 누르면 읽고, 한 번 더 누르면 멈춤
        await e.evaluate("S.a11y.voice=false;hush();ezGo(ezQs().findIndex(q=>q.k==='sign_emergency'))"); await e.wait_for_timeout(700); L="document.querySelector('[data-act=ezRepeat]').innerText"
        await e.click('[data-act=ezRepeat]'); ok('다시 듣기를 누르면 읽고 멈추기로 바뀜',await until(e,"_spk&&_va&&!_va.paused&&"+L+".includes('멈추기')",3000)); await layout(e,'읽는 중'); await shot(e,'easy_listen')
        await e.click('[data-act=ezRepeat]'); await e.wait_for_timeout(1200); ok('한 번 더 누르면 멈춤',await e.evaluate("!_spk&&!_va&&"+L+".includes('다시 듣기')"))
        await e.click('[data-act=ezRepeat]'); ok('끝까지 읽으면 버튼이 저절로 돌아옴',await until(e,"_spk",2000) and await until(e,"!_spk&&"+L+".includes('다시 듣기')",25000))
        await e.click('[data-act=ezRepeat]'); await until(e,"_va",2000); await e.evaluate("ACT.ezHome()"); await e.wait_for_timeout(400); ok('다른 화면으로 가면 소리가 멈춤',await e.evaluate("!_spk&&!_va"))
        await e.evaluate("dcTab('card')"); await e.wait_for_timeout(700); await e.click('[data-act=speakCard]'); await e.wait_for_timeout(150); on=await e.evaluate("document.querySelector('[data-act=speakCard]').innerText"); await e.evaluate("if(_spk)ACT.speakCard()"); ok('카드 음성도 한 번 더 누르면 멈춤',await e.evaluate("!_spk&&document.querySelector('[data-act=speakCard]').innerText.includes('음성으로 듣기')"),on)
        await e.evaluate("S.a11y.voice=true;ACT.ezHome()")
        # 8. 병원에서 정보 수정 → 열려 있는 환자 앱
        await c.evaluate(f"Store.patch('patients','{pid}',{{nextCheckup:'2027-06-30'}})"); await c.wait_for_timeout(300)
        await a.evaluate("window.__t=Date.now;Date.now=()=>__t()+120000;document.dispatchEvent(new Event('visibilitychange'))"); ok('앱으로 돌아오면 바뀐 검진일 반영',await until(a,"S.patient.nextCheckup==='2027-06-30'",6000))
        # 10. QR 등록: 병원 화면의 QR을 실제로 읽어 새 휴대폰에서 등록
        await c.evaluate(f"go('register');openLinkModal('{pid2}')"); await c.wait_for_timeout(500); await layout(c,'병원 등록 QR 창'); await shot(c,'clinic_qr')
        png=re.sub('^data:image/png;base64,','',await c.evaluate("document.querySelector('.joinbox img').src")); import base64; buf=base64.b64decode(png)
        n=await page(b,'patient',360,740); await n.goto(base+'patient/'); await n.wait_for_timeout(3300); await layout(n,'처음 연 앱'); await shot(n,'join_intro')
        await n.click('#intro [data-act=scanOpen]'); await n.wait_for_timeout(1500); ok('카메라를 못 쓰면 다른 방법 안내',await until(n,"document.querySelector('#scMsg').innerText.includes('기본 카메라')")); await layout(n,'QR 찍기 화면'); await shot(n,'join_scan')
        await n.set_input_files('#scFile',{'name':'q.png','mimeType':'image/png','buffer':buf}); ok('QR을 읽어 이름 확인',await until(n,"document.querySelector('#join').innerText.includes('라마바님')")); await n.wait_for_timeout(900); await layout(n,'등록 확인'); await shot(n,'join_ask')
        ok('확인 전에는 등록하지 않음',await n.evaluate("!LS.get('denticheck.patient.link',null)") and not get(['denticheck','clinics',CODE,'history',pid2,'_join']))
        await n.click('[data-act=joinYes]'); ok('병원 창에 등록 완료 표시 (6초 안)',await until(c,"document.querySelector('#joinSt').innerText.includes('등록 완료')",6500)); await shot(c,'clinic_joined')
        await n.click('[data-act=joinStart]'); await n.wait_for_timeout(600); ok('등록 뒤 어르신 화면으로 시작, 본인 확인 생략',await n.evaluate("isEasy()&&!document.querySelector('#join').classList.contains('on')&&!ezQs().some(q=>q.k==='confirm')")); await n.reload(); await n.wait_for_timeout(2500); ok('다시 열어도 등록 유지',await n.evaluate("S.patient&&S.patient.name==='라마바'"))
        ok('등록 표시가 회복 기록에 섞이지 않음',await n.evaluate("!S.hist.some(h=>h.id[0]==='_')"))
        m=await page(b,'patient',360,740); await m.goto(L1+'&j=1'); await m.wait_for_selector('[data-act=joinNo]'); await m.click('[data-act=joinNo]'); await m.click('[data-act=joinClose]'); await m.wait_for_timeout(2500); ok('아니에요를 누르면 연결이 남지 않음',await m.evaluate("S.mode==='direct'&&!Object.keys(localStorage).some(k=>k.startsWith('denticheck.card.'))"))
        await c.click('[data-act=closeModal]'); ok('환자 명단에 휴대폰 등록됨',await until(c,"document.querySelector('#track').innerText.includes('휴대폰 등록됨')")); await c.evaluate("window.print=()=>{window._pr=1}"); await c.click('[data-act=printLeaflet]'); ok('리플렛 인쇄',await until(c,"window._pr===1&&document.querySelectorAll('.leaf').length===2"))
        src=await c.evaluate("document.querySelector('.lp .q').src"); ok('리플렛 QR 주소',await n.evaluate("async s=>{const i=new Image();i.src=s;await i.decode();return qrRead(i,i.width,i.height)}",src)==base+'start/?c='+CODE)
        await m.goto(base+'start/?c='+CODE); ok('안내 페이지에 병원 이름',await until(m,"document.querySelector('#cn').textContent==='점검용 예시치과'")); await m.wait_for_timeout(300); await layout(m,'안내 페이지'); await shot(m,'start')
        # 관제로 보내는 상태와 공지
        lv=lambda:get(['denticheck','hq','live',CODE]) or {}
        for _ in range(80):
            if lv().get('p')==2: break
            await asyncio.sleep(.1)
        v=lv(); ok('관제에 건수만 보냄',set(v)<={'at','b','p','n','c','co','m','r','t'} and v.get('p')==2 and v.get('t',0)>=1,v)
        await c.evaluate("HQ.day()"); dd=get(['denticheck','hq','day',CODE]) or {}; ok('날짜별 건수만 보냄',dd and all(set(x)=={'n','c','o','w','x'} for x in dd.values()) and sum(x['n'] for x in dd.values())>=1,dd)
        put(['denticheck','hq','control','notice'],{'clinic':{'id':'k1','text':'병원 공지 시험','level':'warn','at':1},'patient':{'id':'k2','text':'환자 공지 시험','level':'info','at':1}}); await c.evaluate("HQ.notice()"); await n.evaluate("hqNotice()"); await c.wait_for_timeout(500)
        ok('병원 화면에 공지',await c.is_visible('#hqNote') and '병원 공지 시험' in await c.inner_text('#hqNote')); await layout(c,'병원 공지'); await shot(c,'clinic_notice'); await c.click('[data-act=noticeOk]'); await c.evaluate("HQ.notice()"); await c.wait_for_timeout(300); ok('확인한 병원 공지는 다시 안 뜸',not await c.is_visible('#hqNote'))
        ok('환자 앱에 공지','환자 공지 시험' in await n.inner_text('#hqn')); await layout(n,'환자 공지'); await shot(n,'patient_notice'); await n.click('#hqn button'); ok('환자 공지 닫기',not await n.is_visible('#hqn')); get(['denticheck','hq','control']).pop('notice')
        # 11. 보안
        ok('병원 계정이 주인으로 등록됨',(get(['denticheck','owners',CODE]) or {}).get('uid')=='u1')
        await c.evaluate("window._x=0"); evil='"><img src=x onerror="window._x=1"><script>window._x=1</script>'
        put(['denticheck','clinics',CODE,'reports','r"><img src=x onerror=window._x=1>'],{'id':'r"><img src=x onerror=window._x=1>','code':CODE,'pid':pid2,'name':evil,'phone':evil,'site':evil,'procedure':evil,'jaw':evil,'day':evil,'bleeding':evil,'swelling':evil,'pain':evil,'med':evil,'memo':evil,'signs':{'numb':True,evil:True},'rules':[evil],'heard':[evil],'photo':'x" onerror="window._x=1','status':'new','createdAt':evil,'patientLevel':evil,'source':evil})
        put(['denticheck','clinics',CODE,'messages',pid2,'evil'],{'id':'evil','from':'patient','text':evil,'at':evil,'type':'booking','want':evil})
        for pg in ('today','monitor','messages','register','cards','care','stats','settings'):
            await c.evaluate(f"sync(true).then(()=>go('{pg}'))"); await c.wait_for_timeout(500)
            await c.evaluate("(()=>{const r=Object.values(ST.reports).find(x=>String(x.name).includes('onerror'));if(r&&ST.page==='monitor'){ST.sel=r.id;renderList();renderInsp();}const m=document.querySelector('[data-act=msgSel],[data-act=openMsg]');if(m)m.click()})()"); await c.wait_for_timeout(400)
        ok('나쁜 코드를 넣은 기록과 메시지가 실행되지 않음',await c.evaluate("window._x===0&&!document.querySelector('img[onerror],[onerror]')")); ERR[:]=[e for e in ERR if '/clinic/x' not in e]
        await c.evaluate("(()=>{const s=document.createElement('script');s.textContent='window._x=2';document.body.appendChild(s);const d=document.createElement('div');d.innerHTML='<img src=\"data:,\" onerror=\"window._x=3\">';document.body.appendChild(d);setTimeout(()=>{s.remove();d.remove()},200)})()"); await c.wait_for_timeout(400); ok('혹시 끼어든 코드도 브라우저가 막음',await c.evaluate("window._x===0")); ERR[:]=[e for e in ERR if 'CSP' not in e]
        k=['denticheck','clinics',CODE]; get(k+['reports']).pop('r"><img src=x onerror=window._x=1>'); get(k+['messages',pid2]).pop('evil'); await c.evaluate("sync(true)")
        # 화면 잠금
        await c.evaluate("go('monitor')"); await c.click('[data-act=lock]'); await c.wait_for_timeout(300); await shot(c,'clinic_lock'); ok('잠그면 환자 이름이 안 보임','라마바' not in await c.inner_text('body') and await c.is_visible('#lockPw')); await c.reload(); await c.wait_for_timeout(2600); ok('새로고침해도 잠겨 있음',await c.is_visible('#lockPw') and not await c.is_visible('.shell'))
        await c.fill('#lockPw','wrong'); await c.keyboard.press('Enter'); ok('틀린 비밀번호로는 안 풀림',await until(c,"document.querySelector('#lockMsg').innerText.includes('맞지 않습니다')")); await c.fill('#lockPw','test-only'); await c.keyboard.press('Enter'); ok('맞는 비밀번호로 풀림',await until(c,"!document.body.classList.contains('locked')&&ST.conn==='ok'"))
        await c.evaluate("LS.set('denticheck.idle',5);_act=Date.now()-6*60000"); await c.wait_for_timeout(5600); ok('자리를 비우면 저절로 잠김',await c.is_visible('#lockPw')); await c.fill('#lockPw','test-only'); await c.keyboard.press('Enter'); await until(c,"!document.body.classList.contains('locked')")
        # QR 새로 발급
        nm=len(get(k+['messages',pid2]) or {}); await c.evaluate(f"go('register');openLinkModal('{pid2}')"); await c.evaluate("document.querySelectorAll('.joinmore').forEach(d=>d.open=true)"); await layout(c,'QR 창 (모두 펼침)'); await c.click('[data-act=rekey]'); await c.click('[data-act=rekey]'); ok('QR 새로 발급',await until(c,f"!ST.patients['{pid2}']&&Object.values(ST.patients).some(p=>p.name==='라마바')"))
        np=await c.evaluate("Object.values(ST.patients).find(p=>p.name==='라마바').pid"); ok('메시지와 기록은 새 번호로 이어짐',len(get(k+['messages',np]) or {})==nm and not get(k+['messages',pid2]) and get(k+['patients',pid2])=={'pid':pid2,'revoked':True} and not any(r.get('pid')==pid2 for r in get(k+['reports']).values())); await shot(c,'clinic_rekey'); await c.click('[data-act=closeModal]')
        await n.reload(); ok('예전 QR로 연결한 휴대폰은 끊기고 정보가 지워짐',await until(n,"S.mode==='direct'&&document.querySelector('#overlay').innerText.includes('더 이상 쓸 수 없어요')&&!Object.values(localStorage).some(v=>v.includes('라마바'))")); await layout(n,'연결 끊김 안내'); await shot(n,'revoked')
        # 비밀번호 초기화
        for w,m in (('short1','10자'),('onlyletters','영문과 숫자'),('a1234xxkkpp9','병원코드'),('qwer98zmkpl','쉬운')): ok('약한 비밀번호 거절: '+m,await c.evaluate("([w])=>pwWeak(w,'A1234')",[w])!='' )
        USERS.pop(MAIL); put(['denticheck','owners',CODE],{'reset':'K7PM-3XQT-9WRD','exp':9e12}); t=await page(b,'clinic',1366,768); await t.goto(base+'clinic/'); await t.wait_for_timeout(2600); await t.evaluate("setupTab('reset')"); await t.wait_for_timeout(300); await shot(t,'clinic_reset')
        await t.fill('#rCode',CODE); await t.fill('#rKey','AAAA-BBBB-CCCC'); await t.fill('#rPw','kiwi7river9x'); await t.fill('#rPw2','kiwi7river9x'); await t.click('[data-act=resetGo]'); ok('초기화 번호가 틀리면 자료를 못 봄',await until(t,"document.querySelector('#toast').innerText.includes('초기화 번호가 맞지')") and await t.evaluate("!CFG&&!Object.keys(ST.patients).length"))
        await t.fill('#rKey','K7PM-3XQT-9WRD'); await t.click('[data-act=resetGo]'); ok('맞는 번호로 이어서 사용',await until(t,"ST.conn==='ok'&&Object.values(ST.patients).some(p=>p.name==='라마바')")); await t.close(); USERS[MAIL]=(get(['denticheck','owners',CODE])['uid'],'test-only')
        await c.evaluate("LS.set('denticheck.lock',false)"); await c.reload(); await c.wait_for_timeout(2500); ERR[:]=[e for e in ERR if '400 ' not in e]; DENIED.clear()
        # 9. 나머지 화면 배치
        for t in ['home','recover','log','card','clinic','settings']:
            await a.evaluate("t=>{S.done=null;S.tab=t;render()}",t); await a.wait_for_timeout(500); await layout(a,'환자 '+t)
        for t in ['today','monitor','register','cards','care','stats','settings']:
            await c.evaluate("t=>go(t)",t); await c.wait_for_timeout(300); await layout(c,'병원 '+t)
        # 10. 병원별 내원 순서
        await c.evaluate("go('settings')"); await c.click('[data-act=flowPre][data-n="0"]'); ok('예시: 뼈이식과 상악동은 실밥 14일째',await c.evaluate("(d=>d.normal===7&&d.nerve===7&&d.gbr===14&&d.sinus===14)(ST.flow.s.find(s=>s.k==='suture').d)")); await c.fill('[data-fl="1"][data-fk=sinus]','14'); await c.click('[data-act=flowAdd]'); await c.fill('[data-fl="2"][data-fk=t]','코 상태 확인'); await c.fill('[data-fl="2"][data-fk=sinus]','4')
        await c.evaluate("document.querySelector('#flowCard').scrollIntoView()"); await layout(c,'내원 순서 설정'); await shot(c,'clinic_flow'); await c.click('[data-act=flowSave]')
        await c.wait_for_timeout(700); ok('내원 순서가 서버에 저장됨', len(get(['denticheck','clinics',CODE,'config','flow','s']) or [])==3)
        fl=lambda sd,pr: c.evaluate("([s,p])=>{const v=flowDates(s,p);return [v.suture,v.visits.map(x=>x.date+x.memo)]}",[sd,pr])
        ok('시술마다 다른 날짜',(await fl('2027-01-05','sinus'))==['2027-01-19',['2027-01-06소독과 상처 확인','2027-01-09코 상태 확인']] and (await fl('2027-01-05','normal'))==['2027-01-12',['2027-01-06소독과 상처 확인']])
        await c.click('[data-act=flowShut][data-n="0"]'); await c.click('[data-act=flowSave]'); await c.wait_for_timeout(300)
        ok('쉬는 요일이면 다음 진료일로 미룸',(await fl('2027-01-02','normal'))[1]==['2027-01-04소독과 상처 확인'])
        await c.click('[data-act=flowShut][data-n="0"]'); await c.click('[data-act=flowSave]'); await c.wait_for_timeout(300)
        async def reg2(name,ago,proc='normal'):
            await c.evaluate("go('register')"); await c.fill('[data-ff=name]',name); await c.fill('[data-ff=phone]','010-0000-0000'); await c.select_option('[data-ff=procedure]',proc)
            await c.fill('[data-ff=surgeryDate]',await c.evaluate(f"addDays(ymd(today0()),{-ago})")); await c.fill('[data-imp="0"][data-f=site]','46')
        await reg2('내일소독',0); await c.evaluate("document.querySelector('#visRows').scrollIntoView({block:'center'})"); await shot(c,'clinic_reg_visits')
        ok('등록할 때 방문일 자동 입력',await c.evaluate("ST.form.visits.length===1&&ST.form.visits[0].date===addDays(ymd(today0()),1)&&ST.form.sutureDate===addDays(ymd(today0()),7)"))
        await c.click('[data-act=savePatient]'); await until(c,"document.querySelector('#guideTxt')"); g=await c.input_value('#guideTxt'); ok('안내 문자에 오실 날이 들어감','[오실 날]' in g and '소독과 상처 확인' in g); V1=re.search(r'http\S+pid=\S+',g).group(0); await c.click('[data-act=closeModal]')
        await reg2('오늘소독',1); await c.click('[data-act=savePatient]'); await until(c,"document.querySelector('#guideTxt')"); V2=re.search(r'http\S+pid=\S+',await c.input_value('#guideTxt')).group(0); await c.click('[data-act=closeModal]')
        await reg2('안오심',3); await c.click('[data-act=savePatient]'); await until(c,"document.querySelector('#guideTxt')"); await c.click('[data-act=closeModal]')
        v=await page(b,'patient',390,844); await v.goto(V1); await v.wait_for_timeout(3200); await v.click('[data-act=introGo][data-ez="0"]'); await v.wait_for_selector('#consentChk'); await v.wait_for_timeout(700); await v.click('#consentChk'); await v.click('[data-act=consentAgree]'); await v.wait_for_timeout(500)
        await v.evaluate("dcTab('home')"); ok('환자 첫 화면에 내일 방문 안내','내일 병원에 오시는 날이에요' in await v.inner_text('body')); await layout(v,'방문 안내'); await shot(v,'patient_visit')
        r=await v.evaluate("buildReminders().map(x=>[x.kind,x.title,new Date(x.at).getHours(),Math.round((new Date(new Date(x.at).toDateString())-today0())/864e5)])")
        ok('방문 알림 시간, 오는 날에는 상태 알림을 쉼',any(x[0]=='visit' and x[2]==8 and x[3]==1 for x in r) and not any(x[0]=='check' and x[3] in (1,7) for x in r) and any(x[0]=='check' and x[3]==3 for x in r),r)
        z=await page(b,'patient',390,844); await z.goto(V2); await z.wait_for_timeout(3200); await z.click('[data-act=introGo][data-ez="1"]'); await z.wait_for_timeout(1200); await z.evaluate("S.ezView='home';render()"); await z.wait_for_timeout(400)
        ok('어르신 화면에 오늘 방문 안내',await z.evaluate("(document.querySelector('.ezvis')||{}).innerText||''")!='' ); await layout(z,'어르신 방문 안내'); await shot(z,'easy_visit')
        await c.evaluate("go('visits')"); await c.wait_for_timeout(400); await layout(c,'내원 일정'); await shot(c,'clinic_visits')
        w=lambda n,x: f"tr:has-text('{n}') [data-act=visMark][data-v={x}]"
        await c.click(w('오늘소독','came')); await until(c,"Object.values(ST.patients).find(p=>p.name==='오늘소독').visits[0].done==='came'"); await z.reload(); await z.wait_for_timeout(3000)
        ok('다녀감을 누르면 환자 앱 안내가 사라짐',await until(z,"S.patient&&S.patient.visits[0].done==='came'&&!document.querySelector('.ezvis')"))
        await c.click(w('안오심','missed')); await c.click("tr:has-text('안오심') [data-act=visAsk]"); q=await c.evaluate("Object.values(ST.patients).find(p=>p.name==='안오심').pid")
        await c.wait_for_timeout(800); ok('안 오신 환자에게 날짜 묻기',any('뵙지 못했습니다' in m['text'] for m in (get(['denticheck','clinics',CODE,'messages',q]) or {}).values())); await shot(c,'clinic_visits_done')
        # 11. 오늘 할 일, 한눈에 보기, 전화 응대, 증상별 안내
        P=['denticheck','clinics',CODE,'patients']; await reg2('전화할분',1); await c.click('[data-act=savePatient]'); await until(c,"document.querySelector('#guideTxt')"); await c.click('[data-act=closeModal]')
        q1=await c.evaluate("(()=>{const p=Object.values(ST.patients).find(p=>p.name==='전화할분');delete p.visits;return p.pid})()"); get(P+[q1]).pop('visits',None); await c.evaluate("go('today')"); await c.wait_for_timeout(400)
        cr="section:has-text('안부 전화') .tdr:has-text('전화할분')"; ok('회신도 내원도 없는 1일째 환자가 안부 전화에 나옴',await c.locator(cr).count()==1 and '감각' in await c.inner_text(cr)); await layout(c,'오늘 할 일'); await shot(c,'clinic_today')
        n0=await c.evaluate("todayCount()"); await c.click(cr+" [data-v=miss]"); await until(c,"document.querySelector('#content').innerText.includes('부재중')"); ok('부재중이면 목록에 남음',(get(P+[q1,'calls','d1']) or {}).get('r')=='miss' and await c.evaluate("todayCount()")==n0)
        await c.click(cr+" [data-v=done]"); await until(c,"!callDue().some(x=>x.p.name==='전화할분')"); ok('통화하면 목록에서 빠지고 횟수가 남음',(get(P+[q1,'calls','d1']) or {}).get('n')==2 and await c.evaluate("todayCount()")==n0-1)
        await c.evaluate(f"ACT.editPatient({{dataset:{{pid:'{q1}'}}}})"); await c.click('[data-act=savePatient]'); await until(c,"document.querySelector('#guideTxt')"); await c.click('[data-act=closeModal]'); ok('환자 정보를 고쳐도 통화 기록이 남음',(get(P+[q1,'calls','d1']) or {}).get('r')=='done')
        await c.evaluate("go('today')"); await c.click('[data-act=callBook]'); await c.fill('#cqQ','나사'); ok('전화 응대에서 찾기',await c.evaluate("(n=>n>0&&n<4)(document.querySelectorAll('#cqL .cq').length)")); await c.fill('#cqQ','얼얼'); await c.wait_for_timeout(200); await shot(c,'clinic_callbook'); await layout(c,'전화 응대'); await c.click('.dlg [data-act=closeModal]')
        gp=await c.evaluate("(()=>{const m={};reportList().forEach(r=>{if(r.pid&&ST.patients[r.pid])m[r.pid]=(m[r.pid]||0)+1});return Object.entries(m).sort((a,b)=>b[1]-a[1])[0][0]})()"); await c.evaluate(f"sumOpen('{gp}')"); await c.wait_for_timeout(300)
        ok('한눈에 보기: 기록이 모두 나옴',await c.evaluate(f"document.querySelectorAll('.smt tbody tr').length===reportList().filter(r=>r.pid==='{gp}').length")); await layout(c,'한눈에 보기'); await shot(c,'clinic_summary')
        ct=await c.evaluate(f"chartText(ST.patients['{gp}'])"); ok('차트용 문장에 경과와 식립 정보','환자가 앱으로 보고' in ct and '일째' in ct and '통증' in ct and '#46' in ct,ct); print(ct)
        await c.click('[data-act=watchSet]'); await until(c,"document.querySelector('.smh .badge.blue')"); ok('챙겨 볼 환자 표시',get(P+[gp,'watch'])==True); await c.click('[data-act=watchSet]'); await until(c,"!document.querySelector('.smh .badge.blue')"); ok('챙겨 볼 환자 표시 끄기',not get(P+[gp,'watch'])); await c.click('.smw [data-act=closeModal]')
        await v.evaluate("dcTab('home')"); await v.wait_for_timeout(300); ok('환자 첫 화면에 증상별 안내',await v.locator('.hchips button').count()>=7 and '코피' not in await v.inner_text('.hchips')); await v.evaluate("document.querySelector('.helpp').scrollIntoView({block:'center'})"); await shot(v,'patient_help_home'); await layout(v,'증상별 안내 단추')
        await v.evaluate("S.clinic.hours='평일 09:00 ~ 18:00\\n점심 13:00 ~ 14:00\\n토요일 09:00 ~ 13:00\\n일요일 휴진'"); op=await v.evaluate("['2027-01-05T10:00','2027-01-05T13:30','2027-01-05T19:00','2027-01-09T12:00','2027-01-10T10:00'].map(x=>clinicOpen(new Date(x)))"); ok('진료 시간 판단',op==[True,False,False,True,False],op)
        await v.evaluate("clinicOpen=()=>false"); await v.click('.hchips [data-k=numb]'); await v.wait_for_timeout(700); x=await v.inner_text('#overlay'); ok('얼얼할 때 안내와 진료 시간 밖 안내','다음 날까지 기다리지 말고' in x and '119' in x and '응급의료포털' in x); await layout(v,'증상 안내'); await shot(v,'patient_help')
        for kk in await v.evaluate("HELP.concat(HELP_LIFE).map(x=>x[0])"): ok('증상 안내 빈칸 없음: '+kk,await v.evaluate("k=>{const x=HELP.concat(HELP_LIFE).find(y=>y[0]===k),t=helpSay(x);return !/undefined|\\.\\./.test(t)&&x[4].length>8}",kk))
        await v.click('[data-act=helpSend]'); await v.wait_for_timeout(700); ok('증상 안내에서 상태 보내기로 이동',await v.evaluate("S.tab==='recover'&&!document.querySelector('#overlay').classList.contains('on')"))
        await z.evaluate("S.ezView='home';render()"); await z.wait_for_timeout(300); await z.evaluate("document.querySelector('.ezhelp').scrollIntoView({block:'center'})"); await layout(z,'어르신 증상 안내 단추'); await shot(z,'easy_help_home'); await z.click('.ezhelp'); await z.wait_for_timeout(700); await layout(z,'어르신 증상 목록'); await shot(z,'easy_help_list'); await z.click('#overlay [data-k=swell]'); await z.wait_for_timeout(700); await layout(z,'어르신 증상 안내'); await shot(z,'easy_help'); await z.click('#overlay [data-act=closeOverlay]'); await z.wait_for_timeout(500)
        await c.evaluate("go('visits')"); await c.wait_for_timeout(300)
        await c.evaluate(f"document.querySelector('[data-act=editPatient][data-pid=\"{q}\"]').click()"); await c.wait_for_timeout(300); await c.click('[data-act=savePatient]'); await c.wait_for_timeout(600)
        ok('환자를 수정해도 방문 표시가 남음',get(['denticheck','clinics',CODE,'patients',q,'visits'])[0].get('done')=='missed')
        # 11. 조사 결과 파일과 봉합 방식
        await c.click('[data-act=closeModal]')
        await c.evaluate("go('settings')"); ok('조사 결과가 예시와 안내에 나옴',await until(c,"FLOW_NOTE.length>20&&document.querySelector('#flowCard').innerText.includes('공개 안내를 확인')&&document.querySelectorAll('[data-act=flowPre]').length===FLOW_PRE.length"))
        await c.evaluate("document.querySelector('#flowCard').scrollIntoView()"); await layout(c,'내원 순서 예시'); await shot(c,'clinic_flow_note')
        LK={}
        for nme,st in (('무절개','none'),('녹는실','melt')):
            await reg2(nme,5); await c.select_option('[data-ff=stitch]',st); await c.evaluate("document.querySelector('[data-ff=stitch]').scrollIntoView({block:'center'})"); await layout(c,'등록 봉합 '+nme); await shot(c,'clinic_stitch_'+st)
            await c.click('[data-act=savePatient]'); await until(c,"document.querySelector('#guideTxt')"); g=await c.input_value('#guideTxt'); LK[st]=re.search(r'http\S+pid=\S+',g).group(0); await c.click('[data-act=closeModal]')
            ok('안내 문자 봉합 방식: '+nme,('실밥 제거' not in g) and (('녹는 실 확인' in g) if st=='melt' else True))
            await v.goto(LK[st]); await v.wait_for_timeout(3000)
            gi=await v.evaluate("JSON.stringify([gItems(GUIDE.d47),gItems(GUIDE.d8),rulesNow(),schedule(),buildReminders().map(x=>x.title)])")
            ok('환자 앱 봉합 방식: '+nme,('실밥' not in gi) if st=='none' else ('실밥 뽑는 날' not in gi and '실 확인하는 날' in gi),gi[:300])
        # 12. 개인정보: 동의, 보관과 삭제, 암호 백업, 자동 잠금
        K=['denticheck','clinics',CODE]; H=lambda p,x: [y for y in (get(K+['history',p]) or {}).values() if str(y.get('via','')).endswith(x)]
        await reg2('동의시험',2); await c.click('[data-act=savePatient]'); await until(c,"document.querySelector('#guideTxt')"); L=re.search(r'http\S+pid=\S+',await c.input_value('#guideTxt')).group(0); gp=L.split('pid=')[1]; await c.click('[data-act=closeModal]')
        y=await page(b,'patient',390,844); await y.goto(L); await y.wait_for_timeout(3200); await y.click('[data-act=introGo][data-ez="0"]'); await y.wait_for_selector('#consentChk'); await y.wait_for_timeout(700); await layout(y,'동의서'); await y.click('[data-act=consentDecline]'); await y.wait_for_timeout(500)
        ok('동의 안 하면 앱 안쪽에서도 전송 거절',await y.evaluate("sendPatientMsg('몰래')")==False and not get(K+['messages',gp]))
        await y.evaluate("dcTab('msg')"); await y.wait_for_timeout(300); await layout(y,'동의 전 메시지'); await shot(y,'patient_msg_noconsent'); await y.fill('#msgText','밥 먹어도 되나요?'); await y.click('[data-act=msgSend]'); await y.wait_for_selector('#consentChk'); await y.wait_for_timeout(600)
        ok('동의 전에는 메시지 대신 동의서가 열림',not get(K+['messages',gp])); await y.click('#consentChk'); await y.click('[data-act=consentAgree]'); await until(y,"(S.msgs||[]).length===1")
        ok('동의하면 적어 둔 메시지가 이어서 전송됨',[m['text'] for m in (get(K+['messages',gp]) or {}).values()]==['밥 먹어도 되나요?']); await y.wait_for_timeout(400); ok('동의한 시각이 병원에 남음',len(H(gp,':yes'))==1)
        await y.evaluate("ACT.consentOpen()"); await y.wait_for_timeout(500); await y.click('[data-act=consentDecline]'); await y.wait_for_timeout(700); ok('동의를 거두면 시각이 남고 더 보내지 않음',len(H(gp,':no'))==1 and await y.evaluate("sendPatientMsg('x')")==False)
        await y.click('#overlay [data-act=closeOverlay]') if await y.query_selector('#overlay.on [data-act=closeOverlay]') else None; await y.evaluate("dcTab('home')"); await y.evaluate("ACT.bookOpen({dataset:{k:'visit'}})"); await y.wait_for_selector('#consentChk'); await y.wait_for_timeout(600); await y.click('#consentChk'); await y.click('[data-act=consentAgree]'); ok('동의하면 예약 화면이 이어서 열림',await until(y,"document.querySelector('#bkDate')")); await y.wait_for_timeout(500); await y.click('#overlay [data-act=closeOverlay]'); await y.wait_for_timeout(500)
        await report(y,'지울 기록'); await until(y,"S.done&&S.done.state==='ok'"); RP=lambda p: [r for r in get(K+['reports']).values() if r.get('pid')==p]
        await c.evaluate("sync(true)"); await c.evaluate("go('register')"); await until(c,f"reportList().some(r=>r.pid==='{gp}')"); await c.evaluate(f"sumOpen('{gp}')"); ok('한눈에 보기에 동의 시각',await until(c,"/개인정보 동의 20/.test(document.querySelector('#smCons').textContent)")); await c.click('.smw [data-act=closeModal]')
        # 백업과 복원
        await c.evaluate("window._dl=null;const _d=downloadFile;downloadFile=(n,t)=>{window._dl=t}"); await c.evaluate("go('stats')"); await c.click('[data-act=backup]'); await layout(c,'백업 창'); await shot(c,'clinic_backup'); await c.fill('#bkPw','kiwi7river9x'); await c.fill('#bkPw2','kiwi7river9x'); await c.click('[data-act=backupGo]'); await until(c,"window._dl",20000)
        bk=await c.evaluate("window._dl"); ok('백업 파일에 환자 이름과 내용이 안 보임',json.loads(bk)['denticheck']=='locked' and all(w not in bk for w in ('동의시험','reports','01000000000','010-0000')))
        ok('틀린 비밀번호로는 못 엶',await c.evaluate("openData(JSON.parse(window._dl),'wrong-pass-1').then(()=>false,()=>true)")); ok('맞는 비밀번호로 모두 돌아옴',await c.evaluate(f"openData(JSON.parse(window._dl),'kiwi7river9x').then(o=>o.patients['{gp}'].name==='동의시험'&&Object.values(o.reports).some(r=>r.memo==='지울 기록')&&!!o.messages['{gp}']&&!!o.history['{gp}'])"))
        # 보관
        await c.evaluate("go('register')"); dl=f"[data-act=delPatient][data-pid='{gp}']"; await c.click(dl); await layout(c,'지우기 창'); await shot(c,'clinic_delete'); await c.click('#delGo'); await until(c,"Object.values(ST.closed).some(p=>p.name==='동의시험')"); cp=await c.evaluate("Object.values(ST.closed).find(p=>p.name==='동의시험').pid")
        ok('보관: 옛 연결은 끊기고 기록은 새 번호로 남음',get(K+['patients',gp])=={'pid':gp,'revoked':True,'gone':True} and len(RP(cp))==1 and len(get(K+['messages',cp]) or {})==1 and not get(K+['messages',gp]) and await c.evaluate("!patientList().some(p=>p.name==='동의시험')&&!orphans().some(r=>r.memo==='지울 기록')"))
        await y.reload(); ok('보관하면 환자 휴대폰의 정보가 지워짐',await until(y,"document.querySelector('#overlay').innerText.includes('앱 연결을 마쳤어요')&&!Object.values(localStorage).some(v=>v.includes('동의시험'))&&!S.consent")); await shot(y,'patient_gone')
        await c.evaluate("document.querySelector('#closedBox').open=true"); await c.evaluate("document.querySelector('#closedBox').scrollIntoView()"); await layout(c,'보관한 환자'); await shot(c,'clinic_closed'); await c.evaluate(f"sumOpen('{cp}')"); ok('보관한 환자의 메시지도 볼 수 있음',await until(c,"document.querySelector('.smw').innerText.includes('밥 먹어도 되나요?')")); await c.click('.smw [data-act=closeModal]')
        await c.click(f"[data-act=reopen][data-pid='{cp}']"); ok('명단으로 되돌리기',await until(c,"patientList().some(p=>p.name==='동의시험')") and not get(K+['patients',cp]).get('closed'))
        # 완전 삭제
        await c.click(f"[data-act=delPatient][data-pid='{cp}']"); await c.click('[data-act=delPick][data-v=all]'); ok('확인 표시 전에는 못 지움',await c.is_disabled('#delGo')); await shot(c,'clinic_delete_all'); await c.click('#delChk'); await c.click('#delGo'); await until(c,"!patientList().some(p=>p.name==='동의시험')")
        ok('모두 지우면 서버에 아무것도 안 남음',get(K+['patients',cp])=={'pid':cp,'revoked':True,'gone':True} and not RP(cp) and not get(K+['messages',cp]) and not get(K+['history',cp]) and '지울 기록' not in json.dumps(DB,ensure_ascii=False) and '동의시험' not in json.dumps(DB,ensure_ascii=False))
        await c.evaluate("restoreData.toString()"); await c.evaluate("window.confirm=()=>true"); await c.evaluate("openData(JSON.parse(window._dl),'kiwi7river9x').then(restoreData)"); ok('암호 백업에서 환자, 기록, 메시지 복원',await until(c,"patientList().some(p=>p.name==='동의시험')",15000) and len(RP(gp))==1 and get(K+['messages',gp]) and get(K+['history',gp]))
        put(K+['patients',gp],None); await c.evaluate("sync(true)"); await c.evaluate("go('stats')"); ok('예전에 지운 환자의 남은 기록을 찾음',await c.evaluate("orphans().length")>=1); await shot(c,'clinic_orphan'); await layout(c,'남은 기록'); await c.click('[data-act=orphanAsk]'); await c.click('[data-act=orphanGo]'); await until(c,"orphans().length===0"); ok('남은 기록만 지움',not RP(gp) and len(get(K+['reports']) or {})>0)
        await c.click('[data-act=csvAsk][data-v=r]'); ok('엑셀 파일은 받기 전에 경고','암호 없이' in await c.inner_text('#dlg')); await c.click('#dlg [data-act=closeModal]')
        await c.evaluate("go('settings')"); ok('자동 잠금은 기본 10분, 끌 수 없음',await c.evaluate("(()=>{LS.del('denticheck.idle');const a=idleMin();LS.set('denticheck.idle',0);const b=idleMin();LS.del('denticheck.idle');return a===10&&b===10&&!document.querySelector('[data-act=idleSet][data-v=\"0\"]')})()"))
        # 로그아웃하면 다음 사람은 동의를 새로 한다
        await a.evaluate("doLogout()"); await a.wait_for_timeout(900); ok('로그아웃하면 동의도 지워짐',await a.evaluate("!S.consent&&!localStorage.getItem('denticheck.patient.consent')")); await y.close()
        await v.close(); await z.close()
        ok('서버가 거절한 요청 없음',not DENIED,DENIED[:5]); ERR[:]=[e for e in ERR if '/clinic/x%22%20onerror' not in e]; ok('화면 오류 없음',not ERR,ERR[:5])
        await b.close()
    print(f'\n{sum(RESULT)} / {len(RESULT)} 통과'); sys.exit(0 if all(RESULT) else 1)
asyncio.run(main())
