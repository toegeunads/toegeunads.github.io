'use strict';
/* 덴티체크 관제: 운영자가 병원 접속, 처리 안 된 긴급 기록, 오류를 실시간으로 보고 직접 조작하는 화면.
   환자 이름, 증상, 사진은 읽지 않는다. 병원 화면이 보내는 건수와, 기록 번호에 들어 있는 시각만 쓴다. */
const DB='https://denticheak-pilot-default-rtdb.asia-southeast1.firebasedatabase.app';
const KEY='AIzaSyC8_Qpz02BtanDQ5Bb5TT7TXMPXvedE6Us', SITE='https://toegeunads.github.io/denticheck/', GH='https://api.github.com/repos/toegeunads/toegeunads.github.io/actions/workflows/denticheck-check.yml/runs?branch=main&per_page=1';
const LIVE_MS=130000, CRIT_MS=10*60000, IDLE_MS=10*60000;
const $=s=>document.querySelector(s), esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const get=(k,d)=>{try{const v=localStorage.getItem(k);return v==null?d:JSON.parse(v);}catch(e){return d;}}, set=(k,v)=>{try{localStorage.setItem(k,JSON.stringify(v));}catch(e){}};
const T={hq:{},billing:{},cfg:{},owners:{},off:{},svc:{},conn:{hq:0,billing:0},open:null,q:'',locked:false,first:Date.now()};
function toast(m){const t=$('#toast');t.textContent=m;t.classList.add('on');clearTimeout(toast.t);toast.t=setTimeout(()=>t.classList.remove('on'),3200);}
async function ft(u,o,ms){const a=new AbortController(),t=setTimeout(()=>a.abort(),ms||12000);try{return await fetch(u,Object.assign({cache:'no-store',signal:a.signal},o||{}));}finally{clearTimeout(t);}}

/* ---------- 로그인: 이 창을 닫으면 사라진다 ---------- */
const A={s:(()=>{try{return JSON.parse(sessionStorage.getItem('hq'));}catch(e){return null;}})(),
  keep(j,email){this.s={email,id:j.idToken||j.id_token,rt:j.refreshToken||j.refresh_token,exp:Date.now()+(Number(j.expiresIn||j.expires_in)||3600)*1000};try{sessionStorage.setItem('hq',JSON.stringify(this.s));}catch(e){}},
  async signIn(email,pw){const r=await ft('https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key='+KEY,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({email,password:pw,returnSecureToken:true})}),j=await r.json();if(!r.ok)throw new Error((j.error&&j.error.message)||r.status);return j;},
  async token(force){if(!this.s)throw new Error('AUTH');if(force||Date.now()>this.s.exp-120000){const r=await ft('https://securetoken.googleapis.com/v1/token?key='+KEY,{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:'grant_type=refresh_token&refresh_token='+encodeURIComponent(this.s.rt)}),j=await r.json();if(r.status>=400&&r.status<500){this.out();throw new Error('AUTH');}if(!r.ok)throw new Error('HTTP '+r.status);this.keep(j,this.s.email);}return this.s.id;},
  out(){this.s=null;try{sessionStorage.removeItem('hq');}catch(e){}location.reload();}};
const msg=e=>{const m=String(e&&e.message||'');return /INVALID|NOT_FOUND/.test(m)?'이메일 또는 비밀번호가 맞지 않습니다':/TOO_MANY/.test(m)?'시도가 너무 많습니다. 잠시 뒤에 다시 하세요':m==='DENIED'?'서버가 거절했습니다. 새 보안 규칙이 게시되었는지 확인하세요':'인터넷 연결을 확인하세요';};
async function api(p,o,q){const u=async f=>DB+'/denticheck/'+p+'.json?auth='+encodeURIComponent(await A.token(f))+(q?'&'+q:'');let r=await ft(await u(),o);if(r.status===401){r=await ft(await u(true),o);if(r.status===401)throw new Error('DENIED');}if(!r.ok)throw new Error('HTTP '+r.status);return r.json();}
const put=(p,v)=>api(p,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(v)});

/* ---------- 실시간 연결 ---------- */
function patch(o,path,v,merge){const k=path.split('/').filter(Boolean);if(merge){for(const x in v)patch(o,path+'/'+x,v[x]);return;}
  if(!k.length){const d=o.d=v||{};return d;}let n=o.d=o.d&&typeof o.d==='object'?o.d:{};for(const x of k.slice(0,-1))n=n[x]=n[x]&&typeof n[x]==='object'?n[x]:{};if(v===null)delete n[k[k.length-1]];else n[k[k.length-1]]=v;}
function stream(name,on){let es,box={d:{}},t1,t2,wait=1500,last=0;
  const again=(ms,force)=>{T.conn[name]=0;if(es)es.close();clearTimeout(t1);clearTimeout(t2);t1=setTimeout(()=>go(force),ms);paint();};
  async function go(force){let tk;try{tk=await A.token(force);}catch(e){if(e.message==='AUTH')return;return again(wait=Math.min(wait*1.7,30000));}
    es=new EventSource(DB+'/denticheck/'+name+'.json?auth='+encodeURIComponent(tk));last=Date.now();
    const ev=m=>e=>{last=Date.now();const j=JSON.parse(e.data);if(j){patch(box,j.path,j.data,m);T.conn[name]=1;wait=1500;on(box.d);paint();}};
    es.addEventListener('put',ev(false));es.addEventListener('patch',ev(true));es.addEventListener('keep-alive',()=>{last=Date.now();T.conn[name]=1;});
    es.addEventListener('auth_revoked',()=>again(300,true));es.addEventListener('cancel',()=>{T.denied=true;again(20000);});
    es.onerror=()=>{again(wait=Math.min(wait*1.7,30000));};
    t2=setTimeout(()=>again(100,true),Math.max(60000,A.s.exp-Date.now()-180000));}
  setInterval(()=>{if(T.conn[name]&&Date.now()-last>95000)again(200);},10000);go();}

/* ---------- 병원 목록과 서비스 상태 ---------- */
async function clinics(){try{const [k,o]=await Promise.all([api('clinics',null,'shallow=true'),api('owners').catch(()=>null)]);T.owners=o||{};const L=Object.keys(k||{});
    await Promise.all(L.map(async c=>{T.cfg[c]=await api('clinics/'+c+'/config')||{};}));Object.keys(T.cfg).forEach(c=>{if(!L.includes(c))delete T.cfg[c];});T.loaded=true;
    /* 병원 화면이 꺼진 곳만: 기록 번호 목록(내용 없음)으로 그 사이 도착한 건수를 센다 */
    for(const c of L){const v=live(c);if(on(c)){delete T.off[c];continue;}const ids=Object.keys(await api('clinics/'+c+'/reports',null,'shallow=true')||{}).map(i=>/^r[0-9a-z]{8}/.test(i)?parseInt(i.slice(1,9),36):0).filter(t=>t>1.7e12&&t<Date.now()+6e5),from=v.at||0;T.off[c]={n:v.at?ids.filter(t=>t>from).length:0,last:ids.length?Math.max(...ids):0,total:ids.length};}
  }catch(e){if(e.message==='DENIED'&&!T.loaded){T.denied=true;}}paint();}
async function service(){const s=T.svc,t=performance.now();try{const r=await ft(DB+'/denticheck/hq/control/signup.json');s.ms=Math.round(performance.now()-t);s.db=r.ok||r.status===401;}catch(e){s.db=false;}
  try{const [a,b]=await Promise.all(['patient','clinic'].map(x=>ft(SITE+x+'/version.json?t='+Date.now()).then(r=>r.json())));s.site=true;s.pb=a.build;s.cb=b.build;}catch(e){s.site=false;}paint();}
async function checks(){try{const r=(await (await ft(GH)).json()).workflow_runs[0];T.svc.ck={ok:r.conclusion==='success',run:r.status!=='completed',at:+new Date(r.updated_at)};}catch(e){}paint();}

/* ---------- 계산 ---------- */
const live=c=>(T.hq.live&&T.hq.live[c])||{}, on=c=>Date.now()-(live(c).at||0)<LIVE_MS, ctl=()=>(T.hq.control)||{}, sus=c=>!!(T.billing[c]&&T.billing[c].active===false);
const name=c=>(T.cfg[c]&&T.cfg[c].clinicName)||c;
function ago(t){t=+new Date(t);if(!t)return '-';const m=Math.floor((Date.now()-t)/60000);return m<1?'방금':m<60?m+'분 전':m<1440?Math.floor(m/60)+'시간 전':Math.floor(m/1440)+'일 전';}
function hm(t){const d=new Date(t),n=new Date();return d.toDateString()===n.toDateString()?String(d.getHours()).padStart(2,'0')+':'+String(d.getMinutes()).padStart(2,'0'):(d.getMonth()+1)+'/'+d.getDate();}
function ymd(){const n=new Date();return n.getFullYear()+'-'+String(n.getMonth()+1).padStart(2,'0')+'-'+String(n.getDate()).padStart(2,'0');}
function alerts(){const L=[],add=(k,crit,b,s,c)=>L.push({k,crit,b,s,c});
  if(T.svc.db===false)add('db',1,'서버가 응답하지 않습니다','환자 기록이 병원에 도착하지 못할 수 있습니다');
  if(T.svc.site===false)add('site',1,'환자 앱 사이트가 열리지 않습니다','');
  if(T.svc.ck&&!T.svc.ck.run&&!T.svc.ck.ok)add('ck'+T.svc.ck.at,1,'자동 점검이 실패했습니다',ago(T.svc.ck.at));
  Object.keys(T.cfg).forEach(c=>{const v=live(c),n=name(c),w=v.co?Date.now()-new Date(v.co):0;if(sus(c))return;
    if(v.c&&w>CRIT_MS)add('c'+c+v.co,1,n+'에 긴급 기록 '+v.c+'건이 처리되지 않았습니다','가장 오래된 것 '+ago(v.co),c);
    const o=T.off[c];if(!on(c)&&o&&o.n)add('o'+c+o.last,1,n+' 화면이 꺼진 뒤 기록 '+o.n+'건이 도착했습니다','마지막 도착 '+ago(o.last),c);
    const at=+new Date(T.cfg[c].createdAt||0);if(Date.now()-at<864e5)add('s'+c,0,'새 병원이 등록했습니다: '+n,ago(at),c);
    const b=T.billing[c];if(b&&b.paidUntil&&b.paidUntil<ymd())add('p'+c+b.paidUntil,0,n+' 이용 기한이 지났습니다',b.paidUntil,c);});
  const E=Object.values(T.hq.err||{}).filter(e=>Date.now()-e.at<36e5);if(E.length)add('e'+Math.max(...E.map(e=>e.at)),0,'최근 1시간 화면 오류 '+E.length+'건',E[E.length-1].msg);
  return L.sort((a,b)=>b.crit-a.crit);}
const known=new Set();let ac;
function ring(L){const nw=L.filter(a=>!known.has(a.k));nw.forEach(a=>known.add(a.k));if(!nw.length||Date.now()-T.first<8000||!get('hq.sound',true))return;
  try{ac=ac||new AudioContext();[0,.18,.36].slice(0,nw.some(a=>a.crit)?3:1).forEach(d=>{const o=ac.createOscillator(),g=ac.createGain();o.frequency.value=880;o.connect(g);g.connect(ac.destination);g.gain.setValueAtTime(.16,ac.currentTime+d);g.gain.exponentialRampToValueAtTime(.001,ac.currentTime+d+.15);o.start(ac.currentTime+d);o.stop(ac.currentTime+d+.16);});}catch(e){}
  if(document.hidden&&'Notification' in window&&Notification.permission==='granted')try{new Notification('덴티체크 관제',{body:nw[0].b,icon:'icon-192.png',tag:nw[0].k});}catch(e){}}

/* ---------- 화면 ---------- */
const ACTS={suspend:'이용 중지',resume:'이용 재개',billing:'이용 기한·메모 저장',reset:'초기화 번호 발급',signupOn:'새 병원 가입 열기',signupOff:'새 병원 가입 닫기',notice:'공지 올림',noticeOff:'공지 내림',errClear:'오류 기록 비움',login:'관제 로그인'};
function html(sel,h){const e=$(sel);if(e._h!==h){const f=document.activeElement&&e.contains(document.activeElement)&&document.activeElement.dataset.k;e.innerHTML=h;e._h=h;if(f){const x=e.querySelector('[data-k="'+CSS.escape(f)+'"]');if(x)x.focus();}}}
let pq;function paint(){if(pq)return;pq=requestAnimationFrame(()=>{pq=0;draw();});setTimeout(()=>{if(pq){cancelAnimationFrame(pq);pq=0;draw();}},400);}
function draw(){if($('#hq').hidden)return;
  const C=Object.keys(T.cfg).sort((a,b)=>(live(b).c||0)-(live(a).c||0)||on(b)-on(a)||a.localeCompare(b)),O=C.filter(c=>on(c)&&!sus(c)),sum=k=>C.reduce((n,c)=>n+(+live(c)[k]||0),0),up=T.conn.hq&&T.conn.billing;
  const p=$('#conn');p.className='pill '+(up?'on':'bad');p.textContent=up?'실시간 연결됨':T.denied?'서버 규칙 게시 필요':'다시 연결하는 중';
  $('#clock').textContent=new Date().toLocaleTimeString('ko-KR',{hour:'2-digit',minute:'2-digit',second:'2-digit'});$('#snd').textContent=get('hq.sound',true)?'알림음 켜짐':'알림음 꺼짐';$('#lockBtn').textContent=T.locked?'조작 잠금 풀기':'조작 잠그기';
  const c=sum('c'),n=sum('n');html('#now',!T.loaded?'<h1>병원 상태를 불러오고 있습니다</h1>':'<h1>'+(C.length?'병원 '+C.length+'곳 중 '+O.length+'곳이 접속해 있습니다.':'아직 등록된 병원이 없습니다.')+'<br>'+(c?'<em>처리 안 한 긴급 기록이 '+c+'건 있습니다.</em>':'처리 안 한 긴급 기록은 없습니다.')+'</h1><p>오늘 도착한 기록 '+C.reduce((a,x)=>a+(on(x)?+live(x).t||0:0),0)+'건, 처리 전 '+n+'건, 답을 기다리는 메시지 '+sum('m')+'건</p>');
  const L=alerts();ring(L);document.title=(L.filter(a=>a.crit).length?'('+L.filter(a=>a.crit).length+') ':'')+'덴티체크 관제';
  html('#alerts',L.map(a=>'<div class="al'+(a.crit?' crit':'')+'"><b>'+esc(a.b)+'</b><span>'+esc(a.s)+'</span>'+(a.c?'<button type="button" data-a="open" data-c="'+a.c+'">열기</button>':'')+'</div>').join(''));
  const z=(v,k)=>v?'<span class="'+k+'">'+v+'</span>':'<span class="z">0</span>',Q=T.q.toLowerCase();
  html('#list','<div class="row th"><span>병원</span><span>병원 화면</span><span>긴급</span><span>처리 전</span><span>메시지</span><span>환자</span><span>마지막 기록</span></div>'+(C.filter(x=>!Q||(x+name(x)).toLowerCase().includes(Q)).map(x=>{const v=live(x),o=T.off[x];return '<button type="button" class="row'+(sus(x)?' sus':'')+'" data-a="open" data-k="r'+x+'" data-c="'+x+'"><span><strong>'+esc(name(x))+'</strong><small>'+x+'</small></span><span class="st"><i class="dot '+(on(x)?'on':'off')+'"></i>'+(sus(x)?'이용 중지':on(x)?'접속 중':v.at?ago(v.at):'기록 없음')+'</span><span>'+z(v.c,'c')+'</span><span class="hm">'+z(v.n,'n')+'</span><span class="hm">'+z(v.m,'n')+'</span><span class="hm">'+(v.p==null?'-':v.p)+'</span><span class="hm">'+ago((o&&o.last)||v.r)+'</span></button>';}).join('')||'<p class="mt">'+(T.loaded?'해당하는 병원이 없습니다.':'불러오는 중')+'</p>'));
  const s=T.svc,d=(a,b,k)=>'<div><dt>'+a+'</dt><dd>'+(k==null?'':'<i class="dot '+(k?'on':'bad')+'"></i>')+b+'</dd></div>',bv=b=>b?b.slice(4,6)+'/'+b.slice(6,8)+' '+b.slice(8,10)+':'+b.slice(10):'-',old=O.filter(x=>s.cb&&live(x).b&&live(x).b!==s.cb).length;
  html('#svc','<h2>서비스 상태</h2><dl>'+d('데이터 서버',s.db==null?'확인 중':s.db?'정상, '+s.ms+'ms':'응답 없음',s.db)+d('환자 앱·병원 사이트',s.site==null?'확인 중':s.site?'정상':'열리지 않음',s.site)+d('매일 자동 점검',s.ck?(s.ck.run?'점검 중':s.ck.ok?'통과, '+ago(s.ck.at):'실패, '+ago(s.ck.at)):'확인 중',s.ck?s.ck.ok||s.ck.run:null)+d('환자 앱 버전',bv(s.pb))+d('병원 화면 버전',bv(s.cb)+(old?' (예전 버전 '+old+'곳)':''))+'</dl>');
  const k=ctl(),N=k.notice||{},su=k.signup!==false,nl=(w,l)=>{const m=N[w],a=m&&(!m.until||m.until>Date.now());return '<div class="sw"><p>'+l+'<small>'+(a?esc(m.text):'올린 공지 없음')+'</small></p><button type="button" data-k="n'+w+'" data-a="'+(a?'noticeOff':'notice')+'" data-w="'+w+'">'+(a?'내리기':'쓰기')+'</button></div>';};
  html('#ctl','<h2>전체 조작</h2><div class="sw"><p>새 병원 가입 받기<small>'+(su?'누구나 새 병원을 등록할 수 있습니다':'새 병원 등록을 막았습니다')+'</small></p><button type="button" class="tg" role="switch" data-k="su" data-a="signup" aria-checked="'+su+'" aria-label="새 병원 가입 받기"></button></div>'+nl('clinic','병원 화면 공지')+nl('patient','환자 앱 공지'));
  const E=Object.values(T.hq.audit||{}).map(a=>({at:a.at,t:(a.code?name(a.code)+': ':'')+(ACTS[a.act]||a.act)+(a.note?' ('+a.note+')':'')})).concat(Object.values(T.hq.err||{}).map(e=>({at:e.at,bad:1,t:(e.app==='clinic'?'병원 화면':'환자 앱')+' 오류, '+name(e.code)+': '+e.msg})),C.filter(x=>live(x).r).map(x=>({at:+new Date(live(x).r),t:name(x)+'에 회복 기록 도착'})),C.filter(x=>T.cfg[x].createdAt).map(x=>({at:+new Date(T.cfg[x].createdAt),t:'병원 등록: '+name(x)}))).sort((a,b)=>b.at-a.at).slice(0,25);
  html('#feed','<h2>최근 일</h2>'+(E.map(e=>'<div class="ev'+(e.bad?' bad':'')+'"><time>'+hm(e.at)+'</time><p>'+esc(e.t)+'</p></div>').join('')||'<p class="mt">아직 기록이 없습니다.</p>')+(Object.keys(T.hq.err||{}).length?'<p class="mt"><button type="button" data-a="errClear">오류 기록 비우기</button></p>':''));
  if(T.open)head();}
function sheet(h,mid){$('#card').innerHTML=h;$('#sheet').className=mid?'mid':'';$('#sheet').hidden=false;const f=$('#card').querySelector('[autofocus],button,input');if(f)f.focus();}
function shut(){$('#sheet').hidden=true;$('#card').innerHTML='';T.open=null;}
function head(){const c=T.open,e=$('#dtl');if(!e)return;const v=live(c),o=T.off[c],d=(a,b)=>'<div><dt>'+a+'</dt><dd>'+b+'</dd></div>',ow=T.owners[c];
  html('#dtl','<dl>'+d('병원 화면',(on(c)?'접속 중':v.at?'꺼짐, '+ago(v.at):'접속 기록 없음')+(v.b&&T.svc.cb&&v.b!==T.svc.cb?' (예전 버전)':''))+d('긴급, 처리 전',(v.c||0)+'건'+(v.co?', 가장 오래된 것 '+ago(v.co):''))+d('처리 전 기록',(v.n||0)+'건')+d('답을 기다리는 메시지',(v.m||0)+'건')+d('등록 환자',v.p==null?'-':v.p+'명')+d('오늘 도착',(v.t||0)+'건')+(o&&o.n?d('꺼진 뒤 도착','<b>'+o.n+'건</b>'):'')+d('가입일',T.cfg[c].createdAt?new Date(T.cfg[c].createdAt).toLocaleDateString('ko-KR'):'-')+d('계정 보호',ow&&ow.uid?'주인 계정 등록됨':ow&&ow.reset?'비밀번호 초기화 중':'다음 로그인 때 등록')+'</dl>');}
function openClinic(c){T.open=c;const g=T.cfg[c]||{},b=T.billing[c]||{},tel=String(g.clinicPhone||'').replace(/[^0-9+]/g,'');
  sheet('<div class="top"><h2>'+esc(name(c))+'<br><small class="note">'+c+(g.address?', '+esc(g.address):'')+'</small></h2><button type="button" data-a="shut">닫기</button></div>'+(sus(c)?'<p class="warn"><b>이용이 중지된 병원입니다.</b> 환자 앱은 계속 열리고 기록도 쌓입니다.</p>':'')+'<div id="dtl"></div>'+(tel?'<div class="act"><a href="tel:'+tel+'">'+esc(g.clinicPhone)+'</a></div>':'')+
   '<div class="two"><label>이용 기한<input type="date" id="paid" value="'+esc(b.paidUntil||'')+'"></label><label>메모<input id="memo" maxlength="200" value="'+esc(b.memo||'')+'"></label></div><div class="act"><button type="button" data-a="billing" data-c="'+c+'">기한과 메모 저장</button></div>'+
   '<div class="act"><button type="button" data-a="reset" data-c="'+c+'">비밀번호 초기화 번호</button>'+(sus(c)?'<button type="button" class="pri" data-a="resume" data-c="'+c+'">이용 재개</button>':'<button type="button" class="dan" data-a="suspend" data-c="'+c+'">이용 중지</button>')+'</div>');head();}
/* 확인 창과 조작 잠금 */
function ask(t,x,yes,dan){return new Promise(r=>{sheet('<h2>'+esc(t)+'</h2><p>'+esc(x)+'</p><div class="act"><button type="button" id="no">취소</button><button type="button" id="ok" class="'+(dan?'dan':'pri')+'">'+esc(yes)+'</button></div>',true);const f=v=>()=>{ask.no=null;shut();r(v);};$('#no').onclick=f(false);$('#ok').onclick=f(true);ask.no=f(false);});}
function unlock(){return new Promise(r=>{sheet('<form id="uf"><h2>조작 잠금 풀기</h2><p class="note">10분 동안 쓰지 않으면 조작이 잠깁니다. 상황은 계속 보입니다.</p><p>&nbsp;</p><label>비밀번호<input type="password" id="upw" autocomplete="current-password" autofocus></label><p class="err" id="uerr"></p><div class="act"><button type="button" id="no">취소</button><button class="pri" type="submit">풀기</button></div></form>',true);$('#no').onclick=()=>{ask.no=null;shut();r(false);};ask.no=$('#no').onclick;
  $('#uf').onsubmit=async e=>{e.preventDefault();try{A.keep(await A.signIn(A.s.email,$('#upw').value),A.s.email);T.locked=false;act=Date.now();ask.no=null;shut();draw();r(true);}catch(x){$('#uerr').textContent=/INVALID/.test(x.message)?'비밀번호가 맞지 않습니다':msg(x);}};});}
const log=(a,code,note)=>put('hq/audit/a'+Date.now().toString(36)+Math.random().toString(36).slice(2,7),Object.assign({at:{'.sv':'timestamp'},by:A.s.email,act:a},code?{code}:{},note?{note:note.slice(0,280)}:{})).catch(()=>toast('조작은 됐지만 기록을 남기지 못했습니다'));
const bill=(c,x)=>put('billing/'+c,Object.assign({},T.billing[c],x,{updatedAt:new Date().toISOString(),updatedBy:A.s.email}));
const DO={
  async suspend(c){if(!await ask(name(c)+' 이용을 중지할까요?','병원 화면이 몇 초 안에 잠깁니다. 환자 앱은 계속 열리고 기록도 쌓이지만, 병원이 볼 수 없습니다.','이용 중지',1))return;await bill(c,{active:false});log('suspend',c);toast(name(c)+' 이용을 중지했습니다');},
  async resume(c){await bill(c,{active:true});log('resume',c);shut();toast(name(c)+' 이용을 재개했습니다');},
  async billing(c){const p=$('#paid').value,m=$('#memo').value.trim();await bill(c,{paidUntil:p,memo:m});log('billing',c,p);toast('저장했습니다');},
  async reset(c){if(!await ask(name(c)+' 비밀번호를 초기화할까요?','가입 때 적은 대표번호로 먼저 전화해 본인 확인을 하세요. 지금부터 새 비밀번호를 정할 때까지 이 병원은 접속할 수 없습니다.','초기화 번호 만들기',1))return;
    const a='23456789ABCDEFGHJKLMNPQRSTUVWXYZ',k=[...crypto.getRandomValues(new Uint8Array(12))].map((x,i)=>(i&&i%4===0?'-':'')+a[x%32]).join('');await put('owners/'+c,{reset:k,exp:Date.now()+36e5,at:new Date().toISOString()});log('reset',c);clinics();
    sheet('<h2>'+esc(name(c))+' 초기화 번호</h2><p class="key">'+k+'</p><p>전화로만 알려 주세요. 1시간 동안 한 번 쓸 수 있습니다.</p><p class="note">이어서 Firebase의 Authentication에서 '+c.toLowerCase()+'@denticheck.clinic 계정을 삭제하면, 병원이 "비밀번호를 잊으셨나요?"에서 새 비밀번호를 정할 수 있습니다.</p><div class="act"><button type="button" class="pri" data-a="shut">닫기</button></div>',true);},
  async signup(){const v=ctl().signup===false;await put('hq/control/signup',v);log(v?'signupOn':'signupOff');toast(v?'새 병원 가입을 받습니다':'새 병원 가입을 닫았습니다');},
  async notice(_,t){const w=t.dataset.w,P=w==='patient';sheet('<form id="nf"><h2>'+(P?'환자 앱 공지':'병원 화면 공지')+'</h2><p class="note">'+(P?'앱을 열거나 다시 볼 때 모든 환자에게 보입니다.':'접속한 모든 병원에 1분 안에 보입니다.')+'</p><p>&nbsp;</p><label>내용<textarea id="nt" rows="4" maxlength="300" required autofocus></textarea></label><p>&nbsp;</p><div class="two"><label>종류<select id="nl"><option value="info">안내</option><option value="warn">주의</option></select></label><label>보이는 시간<select id="nh"><option value="3">3시간</option><option value="24" selected>하루</option><option value="72">3일</option><option value="168">일주일</option></select></label></div><p>&nbsp;</p><div class="act"><button type="button" data-a="shut">취소</button><button class="pri" type="submit">공지 올리기</button></div></form>',true);
    $('#nf').onsubmit=async e=>{e.preventDefault();const x=$('#nt').value.trim();if(!x)return;try{await put('hq/control/notice/'+w,{id:'n'+Date.now().toString(36),text:x,level:$('#nl').value,at:Date.now(),until:Date.now()+$('#nh').value*36e5});log('notice','',(P?'환자: ':'병원: ')+x);shut();toast('공지를 올렸습니다');}catch(er){toast(msg(er));}};},
  async noticeOff(_,t){await api('hq/control/notice/'+t.dataset.w,{method:'DELETE'});log('noticeOff','',t.dataset.w==='patient'?'환자':'병원');toast('공지를 내렸습니다');},
  async errClear(){if(!await ask('오류 기록을 비울까요?','지금까지 모인 화면 오류 '+Object.keys(T.hq.err||{}).length+'건을 지웁니다.','비우기',1))return;await Promise.all(Object.keys(T.hq.err||{}).map(i=>api('hq/err/'+i,{method:'DELETE'})));log('errClear');}
};
let act=Date.now(),busy=false;['pointerdown','keydown'].forEach(k=>document.addEventListener(k,()=>{if(!T.locked)act=Date.now();},true));
document.addEventListener('click',async e=>{if(e.target.id==='sheet'){(ask.no||shut)();return;}const t=e.target.closest('[data-a]');if(!t)return;const a=t.dataset.a;if(a==='open')return openClinic(t.dataset.c);if(a==='shut')return shut();
  if(!DO[a]||busy)return;const c=t.dataset.c,w={dataset:{w:t.dataset.w}};if(T.locked){if(!await unlock())return;if(a==='billing')return openClinic(c);}busy=true;try{await DO[a](c,w);}catch(x){toast(msg(x));}finally{busy=false;}paint();});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!$('#sheet').hidden)(ask.no||shut)();});
$('#q').addEventListener('input',e=>{T.q=e.target.value.trim();draw();});
$('#out').onclick=()=>A.out();$('#lockBtn').onclick=async()=>{if(T.locked)await unlock();else{T.locked=true;draw();}};
$('#snd').onclick=()=>{const v=!get('hq.sound',true);set('hq.sound',v);draw();if(v&&'Notification' in window&&Notification.permission==='default')Notification.requestPermission();};

function run(){$('#login').hidden=true;$('#hq').hidden=false;T.first=Date.now();draw();
  stream('hq',d=>{T.hq=d||{};Object.keys(T.hq.live||{}).some(c=>!T.cfg[c])&&T.loaded&&clinics();});stream('billing',d=>{T.billing=d||{};});
  clinics();service();checks();setInterval(clinics,60000);setInterval(service,30000);setInterval(checks,300000);
  setInterval(()=>{if(!T.locked&&Date.now()-act>IDLE_MS){T.locked=true;}draw();},1000);}
$('#loginForm').addEventListener('submit',async e=>{e.preventDefault();const b=e.target.querySelector('button');b.disabled=true;$('#loginErr').textContent='';
  try{const em=$('#email').value.trim();A.keep(await A.signIn(em,$('#pw').value),em);$('#pw').value='';try{await api('billing');}catch(x){if(x.message==='DENIED'){A.s=null;sessionStorage.removeItem('hq');throw new Error('NOADMIN');}throw x;}log('login');run();}
  catch(x){$('#loginErr').textContent=x.message==='NOADMIN'?'운영자 권한이 없는 계정입니다':msg(x);}finally{b.disabled=false;}});
if(A.s)run();else $('#login').hidden=false;
