'use strict';
/* 덴티체크 관제: 운영자가 병원 접속, 처리 안 된 긴급 기록, 오류를 실시간으로 보고 직접 조작하는 화면.
   환자 이름, 증상, 사진은 읽지 않는다. 병원 화면이 보내는 건수와, 기록 번호에 들어 있는 시각만 쓴다. */
const DB='https://denticheak-pilot-default-rtdb.asia-southeast1.firebasedatabase.app';
const KEY='AIzaSyC8_Qpz02BtanDQ5Bb5TT7TXMPXvedE6Us', SITE='https://toegeunads.github.io/denticheck/', GH='https://api.github.com/repos/toegeunads/toegeunads.github.io/';
const LIVE_MS=130000, CRIT_MS=10*60000, IDLE_MS=10*60000;
const $=s=>document.querySelector(s), esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const get=(k,d)=>{try{const v=localStorage.getItem(k);return v==null?d:JSON.parse(v);}catch(e){return d;}}, set=(k,v)=>{try{localStorage.setItem(k,JSON.stringify(v));}catch(e){}};
const T={hq:{},billing:{},cfg:{},owners:{},off:{},rep:{},repAt:{},svc:{},conn:{hq:0,billing:0},view:'now',open:null,q:'',flt:'all',sort:'need',range:30,only:'',aq:'',locked:false,dirty:true,first:Date.now()};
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
const send=m=>(p,v)=>api(p,{method:m,headers:{'Content-Type':'application/json'},body:JSON.stringify(v)}), put=send('PUT'), mend=send('PATCH'), del=p=>api(p,{method:'DELETE'});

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

