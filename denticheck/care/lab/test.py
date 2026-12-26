"""치료별 관리 점검: 개발판에서 치료 6가지를 환자가 보내고 병원이 보는 데까지. python denticheck/care/lab/test.py <개발판 폴더> [스크린샷 폴더]"""
import asyncio,functools,http.server,os,sys,threading
from playwright.async_api import async_playwright
O=sys.argv[1]; OUT=sys.argv[2] if len(sys.argv)>2 else None; R=[]; E=[]
def ok(n,c,i=''): R.append(bool(c)); print(('통과  ' if c else '실패  ')+n+('' if c else f'  → {i}'),flush=True)
async def until(f,js,ms=9000):
    for _ in range(ms//100):
        try:
            if await f.evaluate(js): return True
        except Exception: pass
        await asyncio.sleep(.1)
    return False
async def main():
    H=type('H',(http.server.SimpleHTTPRequestHandler,),{'log_message':lambda *a:None}); s=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(H,directory=O)); threading.Thread(target=s.serve_forever,daemon=True).start()
    async with async_playwright() as pw:
        b=await pw.chromium.launch(args=['--no-sandbox'],**({'executable_path':'/usr/bin/google-chrome'} if os.path.exists('/usr/bin/google-chrome') else {}))
        async def new(w,h): g=await (await b.new_context(viewport={'width':w,'height':h},locale='ko-KR',timezone_id='Asia/Seoul')).new_page(); g.on('pageerror',lambda e:E.append(str(e))); g.on('request',lambda q:E.append('밖으로 나감 '+q.url) if not q.url.startswith(('http://127','data:','blob:')) else None); await g.goto(f'http://127.0.0.1:{s.server_port}/'); return g
        g=await new(1760,960); fr=lambda n:next(f for f in g.frames if n in f.url)
        async def shot(n):
            if OUT: await g.wait_for_timeout(500); await g.screenshot(path=f'{OUT}/{n}.png')
        await until(fr('clinic'),"ST.conn==='ok'"); C=lambda:fr('clinic')
        ok('병원 화면 열림',await until(C(),"ST.conn==='ok'")); ok('치료별 관리 메뉴',await until(C(),"[...document.querySelectorAll('#nav button')].some(b=>b.innerText.includes('치료별 관리'))"))
        await g.wait_for_timeout(3500); await C().evaluate("go('treats')"); await g.wait_for_timeout(400); tx=await C().inner_text('#content'); ok('먼저 연락할 환자','한지우' in tx and '다음 예약이 없음' in tx and '14.5시간' in tx,tx[:500]); await shot('01_treats')
        ALL={'ortho':('labortho','교정'),'filling':('labfill','충치'),'root':('labroot','신경'),'crown':('labcrown','크라운'),'extract':('labextr','발치'),'gum':('labgumz','잇몸')}
        async def pick(pre):
            pid=await g.evaluate(f"Object.keys(LAB.db.denticheck.clinics.A1234.patients).find(p=>p.startsWith('{pre}'))"); await g.select_option('#who',pid); await g.wait_for_timeout(700); await until(fr('patient'),"!S.loading&&!!S.patient&&S.patient.pid==='"+pid+"'&&!document.body.classList.contains('booting')")
            f=fr('patient'); await f.evaluate("(()=>{const i=document.querySelector('#intro');i.classList.remove('on');i.innerHTML='';})()"); await g.wait_for_timeout(300); return f,pid
        for t,(pre,w) in ALL.items():
            f,pid=await pick(pre); h=await f.inner_text('#app'); ok(w+': 첫 화면',('해 주세요' in h and '피해 주세요' in h) and '수술' not in h and '임플란트' not in h,[x for x in h.split('\n') if '수술' in x or '임플란트' in x]); await shot('10_'+t)
            n0=await g.evaluate("Object.keys(LAB.db.denticheck.clinics.A1234.reports).length"); await f.click('[data-act=careGo]'); Q=await f.evaluate("TREAT.questions(S.patient.care).map(q=>[q.k,q.type||'opt',q.o?q.o[0].v:''])")
            for i,(k,ty,v) in enumerate(Q):
                await until(f,f"S.cq.i==={i}"); 
                if i==2: await shot('11_'+t+'_q')
                await f.click(f'[data-act=careAns][data-v="{ {"yn":"0","pain":"2"}.get(ty,v) }"]')
            await until(f,f"S.cq.i==={len(Q)}"); await f.fill('#cMemo','시험 '+t); await f.click('[data-act=careSend]'); ok(w+': 보내기',await until(f,"S.done&&S.done.state==='ok'")); r=await g.evaluate("Object.values(LAB.db.denticheck.clinics.A1234.reports).find(r=>r.memo==='시험 "+t+"')")
            ok(w+': 병원에 도착',r and r['care']==t and r['patientLevel']=='normal' and await g.evaluate("Object.keys(LAB.db.denticheck.clinics.A1234.reports).length")==n0+1,r); await f.click('[data-act=careHome]')
            ok(w+': 가로로 안 넘침',await f.evaluate("document.documentElement.scrollWidth<=innerWidth"))
        # 긴급: 119, 병원에 바로 전화
        f,pid=await pick('labextr'); await f.click('[data-act=careGo]'); await f.click('[data-act=careAns][data-v="1"]'); ok('숨쉬기 힘들면 119',await until(f,"document.querySelector('#app').innerText.includes('119에')")); await f.click('[data-act=careUndo]'); await f.click('[data-act=careAns][data-v="0"]')
        for i,v in enumerate(['much','5','more','0','1'],1): await until(f,f"S.cq.i==={i}"); await f.click(f'[data-act=careAns][data-v="{v}"]')
        await until(f,"S.cq.i===6"); await f.click('[data-act=careSend]'); ok('긴급이면 전화 안내',await until(f,"document.querySelector('#app').innerText.includes('바로 전화해 주세요')")); await shot('20_urgent')
        await C().evaluate("go('monitor')"); ok('병원에 긴급으로 뜸',await until(C(),"document.querySelector('#monH').innerText.includes('먼저 전화할 환자')&&!!document.querySelector('#list .g-crit')",12000)); await C().click('#list .item'); await g.wait_for_timeout(400); x=await C().inner_text('#insp'); ok('치료에 맞는 답만 보임','거즈로 눌러도' in x and '식립' not in x and '수술' not in x and await C().evaluate("document.querySelectorAll('#insp svg.tooth g.on').length")==1,[l for l in x.split('\n') if '수술' in l or '식립' in l]); await shot('21_monitor')
        await C().select_option('#fTreat','ortho'); ok('치료별로 거르기',await until(C(),"[...document.querySelectorAll('#list .meta')].every(m=>m.innerText.startsWith('교정'))")); await C().select_option('#fTreat','')
        # 교정: 착용 시간, 문제 해결, 날짜 넘기기
        f,pid=await pick('labortho'); await f.click('[data-act=wearTog]'); await f.click('[data-act=wearTog]'); ok('장치 뺀 시간 재기',await until(f,"document.querySelector('#app').innerText.includes('지금 빼 두었어요')")); await f.click('[data-act=wearTog]')
        await f.click('[data-act=careHelp][data-i="1"]'); ok('철사 찔림 도움말',await until(f,"document.querySelector('#overlay').innerText.includes('직접 자르지 말고')")); await g.wait_for_timeout(600); await shot('22_help'); await f.click('[data-act=careTell]'); await until(f,"S.cq.i===0"); ok('도움말에서 바로 알리기',await f.evaluate("S.cq.ans.dev")=='poke')
        t0=await g.evaluate("LAB.shift"); await g.click('#d7'); await g.wait_for_timeout(1500); f,_=await pick('labortho'); ok('일주일 뒤: 장치 단계가 넘어감',await until(f,"/[67]번째/.test(document.querySelector('#app').innerText)"),await f.inner_text('#app')); 
        # 병원에서 새 환자 등록
        await until(C(),"ST.conn==='ok'"); await C().evaluate("go('register')"); await C().click('[data-act=treat][data-v=root]'); await C().fill('[data-ff=name]','새환자'); await C().fill('[data-ff=phone]','010-1111-2222'); await C().fill('[data-cf=site]','46'); await C().fill('[data-cf=total]','3'); await C().fill('[data-cf=done]','1'); await shot('30_register'); y=await C().inner_text('#content'); ok('등록 화면에 임플란트 칸 없음','식립 정보' not in y and '시술 유형' not in y and '치료 시작일' in y)
        await C().click('[data-act=savePatient]'); ok('등록하고 QR',await until(C(),"!!document.querySelector('.joinbox')")); gt=await C().input_value('#guideTxt'); ok('안내문이 치료에 맞음','신경치료' in gt and '수술' not in gt and '임플란트' not in gt,gt); await C().click('[data-act=closeModal]'); await C().evaluate("go('treats')"); await C().click('tr:has-text("새환자") [data-act=visitDone]'); ok('1회 마침',await until(C(),"[...document.querySelectorAll('tr')].some(t=>t.innerText.includes('새환자')&&t.innerText.includes('2/3회'))"))
        await C().click('tr:has-text("새환자") [data-act=editPatient]'); ok('수정하면 값이 그대로',await until(C(),"document.querySelector('[data-cf=site]').value==='#46'&&document.querySelector('[data-cf=done]').value==='2'")); await C().evaluate("go('stats')"); ok('통계',"치료별 환자와 기록" in await C().inner_text('#content')); await C().evaluate("go('cards')"); ok('카드 메뉴에는 임플란트만',await C().evaluate("document.querySelectorAll('#plist .pitem').length")==1)
        # 임플란트 환자는 그대로
        f,_=await pick('labimplant'); h=await f.inner_text('#app'); ok('임플란트 환자 화면은 그대로','수술 후' in h and '내 임플란트 카드' in h and not await f.evaluate("isLife()")); await shot('40_implant')
        await g.click('#rs'); await g.wait_for_timeout(1200); ok('처음 상태로',await g.evaluate("LAB.shift")==0)
        m=await new(390,800); await m.wait_for_timeout(4500); ok('휴대폰에서 개발판',await m.evaluate("document.documentElement.scrollWidth<=innerWidth")); 
        if OUT: await m.screenshot(path=OUT+'/50_mobile.png')
        ok('오류 없음, 밖으로 나간 요청 없음',not E,E[:4]); await b.close()
asyncio.run(main()); print(sum(R),'/',len(R),'통과'); sys.exit(0 if all(R) else 1)
