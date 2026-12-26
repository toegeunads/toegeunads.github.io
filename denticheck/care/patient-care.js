/* 덴티체크 환자 앱: 임플란트 말고 다른 치료 (개발 중, 운영 미반영)
   환자 정보에 care 가 있을 때만 화면을 바꾼다. 없으면 지금 앱과 똑같이 움직인다. */
(function(){'use strict';
const C=TREAT, on=()=>S.mode==='linked'&&!!S.patient&&!!C.of(S.patient.care), care=()=>S.patient.care, T=()=>C.of(care()), day=()=>curDay();
S.cq={i:-1,ans:{},pain:0,memo:'',photo:null,ok:false};
const css=document.createElement('style');css.textContent=`
.cphase{display:grid;gap:18px}.cphase h3{margin:0 0 8px;font-size:1rem}.cphase ul{list-style:none;margin:0;padding:0;display:grid;gap:9px}.cphase li{display:flex;gap:10px;line-height:1.5}.cphase li svg.i{flex:none;width:21px;height:21px;margin-top:2px}.cyes svg{color:#0B7A52}.cno svg{color:#C92A3E}
.cbig{display:flex;align-items:center;gap:15px;width:100%;min-height:88px;padding:16px 20px;border:0;border-radius:26px;text-align:left;color:#fff;background:var(--brand);box-shadow:0 18px 30px -18px rgba(36,89,232,.8);font:inherit;margin:14px 0}.cbig svg.i{width:30px;height:30px;flex:none}.cbig b{display:block;font-size:1.15rem}.cbig small{opacity:.92}.cbig.done{background:#E7F7EF;color:#05603F;box-shadow:none}
.cbar{height:12px;border-radius:6px;background:#E3E9F4;overflow:hidden;margin:12px 0 6px}.cbar i{display:block;height:100%;border-radius:6px;background:#2F6BEE}.cweek{display:flex;gap:6px;align-items:flex-end;height:64px;margin-top:14px}.cweek span{flex:1;text-align:center;font-size:.76rem;color:var(--sub)}.cweek i{display:block;border-radius:5px;background:#2F6BEE;margin-bottom:5px}.cweek .lo i{background:#B9C6DE}
.cnum{font-size:1.9rem;font-weight:700;letter-spacing:-.04em;color:var(--ink)}.cnum small{font-size:.95rem;font-weight:400;color:var(--sub);letter-spacing:0}
.chelp{display:grid;gap:10px;margin-top:12px}.chelp .btn{justify-content:space-between;text-align:left}.csteps{margin:14px 0;padding-left:22px;display:grid;gap:12px;font-size:1.04rem;line-height:1.55}
.cinfo2 div{display:flex;justify-content:space-between;gap:14px;padding:11px 0;border-bottom:1px solid var(--hair)}.cinfo2 span{color:var(--sub)}.cinfo2 b{text-align:right}`;document.head.appendChild(css);

const WK=()=>'denticheck.wear.'+S.pid, wear=()=>LS.get(WK(),null)||{since:0,out:0,off:{}}, mid=t=>{const d=new Date(t);d.setHours(0,0,0,0);return +d;};
/* 장치를 뺀 시간을 날짜별 분으로 쌓는다. 자정을 넘기면 나눠 적는다 */
function addOff(w,a,b){while(a<b){const e=Math.min(b,mid(a)+864e5),k=ymd(new Date(a));w.off[k]=(w.off[k]||0)+(e-a)/6e4;a=e;}const K=Object.keys(w.off).sort();while(K.length>60)delete w.off[K.shift()];}
function worn(k){const w=wear();if(!w.since)return null;const a=mid(parseDate(k)),s=Math.max(a,w.since),e=Math.min(a+864e5,Date.now());if(e<=s)return null;let off=w.off[k]||0;if(w.out){const x=Math.max(w.out,a);if(e>x)off+=(e-x)/6e4;}const full=(e-s)/36e5;return {h:Math.max(0,full-off/60),full:s===a&&e===a+864e5};}
const daysAgo=n=>{const d=new Date(today0());d.setDate(d.getDate()-n);return ymd(d);};
function wearAvg(){const L=[1,2,3,4,5,6,7].map(n=>worn(daysAgo(n))).filter(x=>x&&x.full).map(x=>x.h);return L.length?Math.round(L.reduce((a,b)=>a+b)/L.length*10)/10:null;}

const li=(a,c,i)=>'<ul class="'+c+'">'+a.map(x=>'<li>'+ic(i)+'<span>'+esc(x)+'</span></li>').join('')+'</ul>';
function phaseHtml(){const p=C.phase(care().type,day());return '<div class="cphase"><div><h3>해 주세요</h3>'+li(p.yes,'cyes','check')+'</div><div><h3>피해 주세요</h3>'+li(p.no,'cno','no')+'</div></div>';}
const phaseSay=()=>{const p=C.phase(care().type,day());return p.t+'. '+p.s+'. 해 주세요. '+p.yes.join('. ')+'. 피해 주세요. '+p.no.join('. ')+'.';};
const dayTxt=()=>{const d=day(),w=T().word;return d<=0?w+' 첫날':T().ongoing&&d>=30?w+' '+(Math.floor(d/30)+1)+'개월째':w+' '+d+'일째';};
function hero(){const p=C.phase(care().type,day()),nm=myName(),cn=S.clinic&&S.clinic.clinicName;return '<div class="hero">'+SWOOSH+'<img class="masc" src="img/mascot.png" alt=""><div class="ht"><p class="hg">'+(nm?esc(nm)+'님':'')+(cn?', '+esc(cn):'')+'</p><p class="hd">'+esc(p.t)+'</p><span class="pill">'+ic('cal')+esc(dayTxt())+'</span></div></div>';}
function checkBtn(){const n=C.nextCheck(care().type,day(),(S.hist||[]).map(x=>+x.day)),sent=sentToday();
  return '<button class="cbig'+(sent?' done':'')+'" data-act="careGo">'+ic(sent?'check':'pulse')+'<span><b>'+(sent?'오늘 상태를 보냈어요':'지금 상태 보내기')+'</b><small>'+(sent?'달라진 것이 있으면 다시 보내세요':n&&n.due?'오늘은 상태를 보내는 날이에요':n?'다음 확인은 '+(n.day-day())+'일 뒤예요. 불편하면 언제든 보내세요':'불편한 곳이 있으면 언제든 보내세요')+'</small></span></button>';}
function wearPanel(){const g=+care().goal||0;if(!g)return '';const w=wear(),t=worn(ymd(today0())),h=t?t.h:0,L=[6,5,4,3,2,1,0].map(n=>({n,x:worn(daysAgo(n)),w:WD[new Date(parseDate(daysAgo(n))).getDay()]}));
  return '<div class="glass panel"><div class="headrow" style="align-items:center"><h2 class="mt0">'+(care().kind==='braces'?'고무줄 끼운 시간':'장치 낀 시간')+'</h2><span class="badge">목표 '+g+'시간</span></div>'+
   (w.since?'<div class="cnum">'+(Math.floor(h*10)/10)+'시간 <small>오늘'+(w.out?', 지금 빼 두었어요':'')+'</small></div><div class="cbar"><i style="width:'+Math.min(100,h/g*100)+'%"></i></div>'+
    '<div class="cweek" aria-label="최근 7일 착용 시간">'+L.map(d=>'<span class="'+(d.x&&d.x.h>=g*.8?'':'lo')+'"><i style="height:'+(d.x?Math.max(3,Math.min(40,d.x.h/g*40)):3)+'px"></i>'+(d.n?d.w:'오늘')+'</span>').join('')+'</div>'
    :'<p class="sub">뺄 때와 다시 낄 때 한 번씩 누르면 하루에 몇 시간 꼈는지 저절로 계산해요.</p>')+
   '<button class="btn '+(w.since&&!w.out?'':'dark ')+'block" style="margin-top:14px" data-act="wearTog">'+ic(w.since&&!w.out?'timer':'check')+(!w.since?'지금 꼈어요, 시작하기':w.out?'다시 꼈어요':'지금 뺐어요')+'</button></div>';}
function stagePanel(){const c=care(),tr=c.tray;
  if(tr&&tr.total&&tr.days){const pass=Math.max(0,daysBetween(parseDate(tr.from||S.patient.surgeryDate),today0())),n=Math.min(tr.total,(tr.n||1)+Math.floor(pass/tr.days)),left=tr.days-pass%tr.days;
    return '<div class="glass panel"><h2 class="mt0">투명 장치 단계</h2><div class="cnum">'+n+'번째 <small>/ 모두 '+(+tr.total)+'개</small></div><div class="cbar"><i style="width:'+n/tr.total*100+'%"></i></div><p class="sub">'+(n>=tr.total?'마지막 장치예요. 병원 안내에 따라 주세요.':left+'일 뒤 '+(n+1)+'번째 장치로 바꾸는 날이에요. 헐겁지 않으면 바꾸기 전에 병원에 물어보세요.')+'</p></div>';}
  if(c.total)return '<div class="glass panel"><h2 class="mt0">치료 진행</h2><div class="cnum">'+(+c.done||0)+'번 <small>/ 모두 '+(+c.total)+'번 예정</small></div><div class="cbar"><i style="width:'+Math.min(100,(+c.done||0)/c.total*100)+'%"></i></div><p class="sub">'+(c.done>=c.total?'신경치료는 끝났어요. 씌우는 날을 병원과 정해 주세요.':'안 아파도 끝까지 받아야 다시 아프지 않아요.')+'</p></div>';
  return '';}
function helpPanel(){const H=T().help;return H.length?'<div class="glass panel"><h2 class="mt0">문제가 생겼나요?</h2><div class="chelp">'+H.map((x,i)=>'<button class="btn" data-act="careHelp" data-i="'+i+'">'+esc(x[0])+ic('right')+'</button>').join('')+'</div></div>':'';}
function careTip(){const L=T().tips,x=L[Math.floor(Date.now()/6048e5)%L.length];return '<div class="glass panel tipp"><div class="eyebrow">'+ic('info')+'이번 주 관리 습관</div><h2 style="margin-top:6px">'+esc(x[0])+'</h2><p class="sub">'+esc(x[1])+'</p></div>';}
const guidePanel=()=>{const p=C.phase(care().type,day());return '<div class="glass panel"><div class="headrow" style="align-items:center"><h2 class="mt0">지금 지킬 것</h2><button class="listen" data-act="careSay">'+ic('play')+'소리 듣기</button></div><p class="sub" style="margin-bottom:14px">'+esc(p.s)+'</p>'+phaseHtml()+'</div>';};
function home(){const un=unreadClinic(),ev=nextEvent(),end=C.ended(care().type,day()),easy=isEasy(),ph=S.clinic&&S.clinic.clinicPhone;let h=hero()+notifCard()+checkBtn();
  if(easy){h+='<div class="eztiles">'+(ph?'<a class="eztile" href="'+telHref(ph)+'">'+ic('phone')+'<b>병원에<br>전화하기</b></a>':'')+'<button class="eztile'+(un?' hot':'')+'" data-act="ezTab" data-tab="msg">'+ic('chat')+'<b>'+(un?'새 메시지<br>'+un+'개':'병원<br>메시지')+'</b></button></div>'+wearPanel()+guidePanel()+helpPanel();return h+'<div class="center" style="margin-top:22px"><button class="linkbtn" data-act="ezOff">보통 화면으로 바꾸기</button></div>'+disclaimer();}
  h+='<div class="tiles">'+[['msg','chat','메시지',un?'새 메시지 '+un+'개':'병원과 대화',un>0],['clinic','cal','다음 일정',ev?ev.t+', '+(ev.n===0?'오늘':ev.n+'일 뒤'):'예정된 일정 없음',ev&&ev.n<=3]].map(t=>'<button class="tile'+(t[4]?' hot':'')+'" data-act="tab" data-tab="'+t[0]+'">'+ic(t[1])+'<b>'+t[2]+'</b><small>'+esc(t[3])+'</small></button>').join('')+'</div>';
  h+=stagePanel()+wearPanel()+(end?brushPanel()+checkupRow()+careTip():guidePanel())+helpPanel()+(end?'':careTip());return h+disclaimer();}
function recover(){return hero()+checkBtn()+guidePanel()+wearPanel()+stagePanel()+helpPanel()+(T().ongoing||C.ended(care().type,day())?brushPanel()+checkupRow():'')+careTip()+disclaimer();}

/* ---------- 상태 보내기: 한 화면에 하나씩 ---------- */
const qs=()=>C.questions(care()), LAST=()=>qs().length;
function ask(){const Q=qs(),i=S.cq.i,q=Q[i],n=Q.length+1,ph=S.clinic&&S.clinic.clinicPhone;let h='<div class="ezprog"><span>'+(i+1)+' / '+n+'</span><div><i style="width:'+Math.round((i+1)/n*100)+'%"></i></div><button class="listen" data-act="careSay">'+ic('speaker')+'다시 듣기</button></div>';
  if(!q){const agreed=S.consent&&S.consent.agreed;h+='<h1 class="ezq">병원으로 보낼까요?</h1><p class="ezs">'+esc(myName())+'님의 '+esc(T().word)+' 상태를 '+esc((S.clinic&&S.clinic.clinicName)||'병원')+'에 보내요.</p><div class="glass panel"><label class="field"><span>병원에 하고 싶은 말 (선택)</span><textarea class="input" id="cMemo" maxlength="1000" placeholder="예: 저녁부터 조금 더 아팠어요">'+esc(S.cq.memo)+'</textarea></label>'+
     (S.r.photo?'<div class="photo-prev"><img src="'+S.r.photo+'" alt="붙인 사진"></div><button class="btn sm" style="margin-top:10px" data-act="photoRemove">사진 빼기</button>':'<button class="btn block" data-act="photoPick">'+ic('camera')+'사진 붙이기 (선택)</button>')+'</div>'+
     (agreed?'':'<div class="alert amber"><h2>'+ic('lock')+'동의가 필요해요</h2><p>상태를 병원에 보내려면 건강정보 수집·이용에 동의해 주셔야 해요.</p><button class="btn block" data-act="consentOpen">동의 화면 보기</button></div>')+
     '<div class="ezbar"><button class="btn back" data-act="carePrev">'+ic('left')+'이전</button><button class="btn dark" data-act="careSend"'+(agreed&&!S.sending?'':' disabled')+'>'+ic('send')+(S.sending?'보내는 중':'병원으로 보내기')+'</button></div>';return '<div class="ezask">'+h+'</div>';}
  if(q.k==='emergency'&&S.cq.ans.emergency===true)return '<div class="ezask"><div class="ezend urgent">'+ic('phone')+'<h1>지금 바로 119에<br>전화하세요</h1><p>앱에서 기다리지 마세요.</p></div><div class="ezans"><a class="ezbtn red" href="tel:119">'+ic('phone')+'<span><b>119에 전화하기</b></span></a>'+(ph?'<a class="ezbtn" href="'+telHref(ph)+'">'+ic('phone')+'<span><b>병원에 전화하기</b><small>'+esc(ph)+'</small></span></a>':'')+'</div><div class="ezbar"><button class="btn back" data-act="careUndo">잘못 눌렀어요</button><button class="btn" data-act="careNext">계속 답하기</button></div></div>';
  h+='<h1 class="ezq">'+esc(q.t)+'</h1><div class="ezans">';const cur=q.type==='pain'?S.cq.pain:S.cq.ans[q.k],b=(v,l,p,f)=>'<button class="ezopt" data-act="careAns" data-v="'+esc(v)+'" aria-pressed="'+p+'">'+(f||'<span class="ck">'+ic('check')+'</span>')+'<span>'+esc(l)+'</span></button>';
  if(q.type==='yn')h+='<div class="ezyn"><button class="ezopt yes" data-act="careAns" data-v="1" aria-pressed="'+(cur===true)+'">'+ic('check')+'<span>네</span></button><button class="ezopt no" data-act="careAns" data-v="0" aria-pressed="'+(cur===false)+'">'+ic('no')+'<span>아니요</span></button></div>';
  else if(q.type==='pain')h+='<div class="ezopts many">'+[1,2,3,4,5].map(n=>b(n,PAIN[n],cur===n,painFace(n))).join('')+'</div>';else h+='<div class="ezopts">'+q.o.map(x=>b(x.v,x.l,cur===x.v)).join('')+'</div>';
  const has=q.type==='pain'?!!S.cq.pain:cur!==undefined;return '<div class="ezask">'+h+'</div><div class="ezbar"><button class="btn back" data-act="carePrev">'+ic('left')+(i?'이전':'처음으로')+'</button>'+(has?'<button class="btn dark" data-act="careNext">다음'+ic('right')+'</button>':'')+'</div></div>';}
function say(){const q=qs()[S.cq.i];speak(S.cq.i<0?phaseSay():!q?'병원으로 보낼까요? 하고 싶은 말이나 사진을 붙이고, 병원으로 보내기를 눌러 주세요.':q.t+' '+(q.type==='yn'?'네, 또는 아니요를 눌러 주세요.':q.type==='pain'?'얼굴 그림에서 골라 주세요.':q.o.map(x=>x.l).join(', ')),S.cq.force);}
function step(i){S.cq.i=i;render();scrollTo(0,0);say();}
function start(preset){S.done=null;S.r.photo=null;S.cq={i:0,ans:Object.assign({},preset),pain:0,memo:''};if(isEasy())S.ezView='home';S.tab='recover';step(0);}
function build(){const p=S.patient,a=Object.assign({},S.cq.ans),v=wearAvg();if(+care().goal){a.goal=+care().goal;if(v!=null)a.wearAvg=v;}
  const r={id:'r'+Date.now().toString(36)+rand(8),code:S.code,pid:S.pid,source:'linked',name:p.name||'',phone:p.phone||'',site:care().site||'',procedure:care().type,care:care().type,ans:a,jaw:'',day:day(),bleeding:'',swelling:'',pain:S.cq.pain,signs:{emergency:a.emergency===true},med:'',rules:[],memo:S.cq.memo.trim(),photo:S.r.photo||null,patientLevel:'',consentAt:(S.consent&&S.consent.at)||'',createdAt:new Date().toISOString(),status:'new',clinicMemo:''};
  const l=C.triage(r).level;r.patientLevel=l==='critical'?'urgent':l;return r;}
function done(){const D=S.done,ph=S.clinic&&S.clinic.clinicPhone,call=ph?'<a class="btn dark block" href="'+telHref(ph)+'">'+ic('phone')+'병원에 전화하기 ('+esc(ph)+')</a>':'';let h;
  if(D.state==='fail')h='<div class="alert amber" style="margin-top:20px"><h2>'+ic('alert')+'아직 보내지 못했어요</h2><p>기록은 이 휴대폰에 보관했어요. 인터넷이 연결되면 저절로 보내요. 급하시면 병원에 바로 전화해 주세요.</p><div class="btns3"><button class="btn dark block" data-act="retry">'+ic('refresh')+'다시 보내기</button>'+call+'</div></div>';
  else if(D.level==='urgent')h='<div class="alert" role="alert" style="margin-top:20px"><h2>'+ic('phone')+'병원에 바로 전화해 주세요</h2><p>의료진이 먼저 확인해야 할 증상이 있어요. 기록은 전달되었지만, 기다리지 마시고 지금 전화해 주세요.</p><div class="btns3">'+call+(D.rep.signs.emergency?'<a class="btn rose block" href="tel:119">'+ic('phone')+'숨쉬기가 힘들면 119</a>':'')+'</div></div>';
  else h='<div class="alert '+(D.level==='caution'?'amber':'ok')+'" style="margin-top:20px"><h2>'+ic('check')+'병원에 잘 전달되었어요</h2><p>'+(D.level==='caution'?'의료진이 확인한 뒤 연락드릴 수 있어요. 그 사이 더 나빠지면 바로 전화해 주세요.':'담당 의료진이 확인할게요. 불편한 곳이 생기면 언제든 다시 보내 주세요.')+'</p></div>';
  return h+guidePanel()+'<button class="btn block" data-act="careHome">처음 화면으로</button>'+disclaimer();}
function card(){const c=care(),p=S.patient,cl=S.clinic||{},t=T(),K={braces:'붙이는 장치',aligner:'투명 장치',retainer:'유지장치'},R=[['치료',t.name],['부위',c.site],['장치 종류',K[c.kind]],['재료',c.material],[t.start,fmtDate(p.surgeryDate)],['담당',p.doctor],['다음 검진',p.nextCheckup?fmtShort(p.nextCheckup):''],['병원',cl.clinicName],['전화',cl.clinicPhone]].filter(x=>x[1]);
  return '<div class="card-top"><h1>내 치료 정보</h1></div><div class="glass panel cinfo2">'+R.map(x=>'<div><span>'+x[0]+'</span><b>'+esc(x[1])+'</b></div>').join('')+'<p class="sub" style="margin-top:14px;font-size:.88rem">다른 치과에 가실 때 이 화면을 보여 주세요.</p></div>'+stagePanel()+checkupRow()+idPanel()+disclaimer();}

/* ---------- 지금 앱에 끼워 넣기 ---------- */
const main=()=>on()&&!S.loading&&!S.loadError&&(isEasy()?S.ezView!=='tab':S.tab==='home'||S.tab==='recover');
const wrap=(f,g)=>function(){return on()?g.apply(this,[f].concat([].slice.call(arguments))):f.apply(this,arguments);};
const _render=render;render=function(){if(!main()){_render();return;}updateHeader();const E=isEasy(),d=document.documentElement;d.classList.toggle('easy',E);d.classList.toggle('xl',E&&!!S.a11y.xl);$('#app').innerHTML=S.done?done():S.cq.i>=0?ask():S.tab==='recover'&&!E?recover():home();animView();};
viewKey=wrap(viewKey,f=>f()+'|c'+S.cq.i+(S.cq.ans.emergency?1:0));isLife=wrap(isLife,()=>false);renderCard=wrap(renderCard,card);
updateHeader=wrap(updateHeader,f=>{f();const x=$('#tabRecover span');if(x)x.textContent='오늘 관리';});
renderLog=wrap(renderLog,f=>f().replace('내 회복 기록','내 치료 기록').replace('[회복 확인]','[오늘 관리]'));
stepSpeech=wrap(stepSpeech,f=>S.done?f():(S.cq.i>=0?(qs()[S.cq.i]||{t:''}).t:C.phase(care().type,day()).t));
dayLabel=wrap(dayLabel,()=>dayTxt());guardianSms=wrap(guardianSms,(f,g)=>f(g).replace(encodeURIComponent('수술 후 회복 상태'),encodeURIComponent('치료 뒤 상태')));
buildReminders=wrap(buildReminders,f=>{const L=f().filter(x=>x.kind!=='check').map(x=>Object.assign(x,{body:x.body.replace('임플란트 주변을 ','')})),P=remindPrefs(),d=day(),n=T().every?56:0;
  if(P.check)C.checkDays(care().type,d+n).filter(k=>k>=d).forEach(k=>{const t=at(addDaysS(S.patient.surgeryDate,k),'10:00');if(t>Date.now()+3e4)L.push({kind:'check',at:t,title:'오늘 상태를 보내 주세요',body:T().word+' 뒤 상태를 확인하는 날이에요. 1분이면 끝나요.'});});
  return L.sort((a,b)=>a.at-b.at).slice(0,60).map((x,i)=>Object.assign(x,{id:1000+i}));});
const _hist=loadHist;loadHist=async function(){const a=JSON.stringify(S.hist||[]),r=await _hist.apply(this,arguments);if(main()&&S.cq.i<0&&JSON.stringify(S.hist||[])!==a&&canRedraw())redraw();return r;};
const keep=()=>{const m=$('#cMemo');if(m)S.cq.memo=m.value;};document.addEventListener('input',e=>{if(e.target.id==='cMemo')S.cq.memo=e.target.value;});
Object.assign(ACT,{careGo(){start();},careSay(){listen(()=>{S.cq.force=true;say();S.cq.force=false;});},careNext(){keep();step(Math.min(LAST(),S.cq.i+1));},carePrev(){keep();if(S.cq.i<=0){S.cq.i=-1;render();scrollTo(0,0);return;}step(S.cq.i-1);},careUndo(){delete S.cq.ans.emergency;render();},
  careAns(t){const q=qs()[S.cq.i],v=t.dataset.v;if(q.type==='pain')S.cq.pain=+v;else S.cq.ans[q.k]=q.type==='yn'?v==='1':v;render();if(q.k==='emergency'&&S.cq.ans.emergency){speak('지금 바로 119에 전화하세요. 앱에서 기다리지 마세요.');return;}const i=S.cq.i;clearTimeout(S.cq.t);S.cq.t=setTimeout(()=>{if(S.cq.i===i)step(i+1);},320);},
  careSend(){keep();if(!(S.consent&&S.consent.agreed)){openConsent();return;}const Q=qs(),m=Q.findIndex(q=>q.type==='pain'?!S.cq.pain:S.cq.ans[q.k]===undefined);if(m>=0){toast('빠진 질문이 있어요');step(m);return;}submit(build());S.cq.i=-1;render();},
  careHome(){S.done=null;S.cq.i=-1;S.tab='home';S.ezView='home';render();scrollTo(0,0);},
  careHelp(t){const x=T().help[+t.dataset.i],ph=S.clinic&&S.clinic.clinicPhone;$('#overlay').innerHTML='<div class="sheet"><div class="grab"></div><h1>'+esc(x[0])+'</h1><ol class="csteps">'+x[2].map(s=>'<li>'+esc(s)+'</li>').join('')+'</ol><div class="btns3">'+(ph?'<a class="btn dark" href="'+telHref(ph)+'">'+ic('phone')+'병원에 전화하기</a>':'')+'<button class="btn" data-act="careTell" data-i="'+t.dataset.i+'">'+ic('camera')+'사진과 함께 병원에 알리기</button><button class="btn" data-act="closeOverlay">닫기</button></div></div>';$('#overlay').classList.add('on');speak(x[0]+'. '+x[2].join(' '));},
  careTell(t){const v=T().help[+t.dataset.i][1],q=T().qs.find(z=>z.o&&z.o.some(y=>y.v===v)&&z.k!=='cold');closeOverlay();start(q?{[q.k]:v}:{});},
  wearTog(){const w=wear(),n=Date.now();if(!w.since)w.since=n;else if(w.out){addOff(w,w.out,n);w.out=0;}else w.out=n;LS.set(WK(),w);render();toast(w.out?'뺀 시간을 재고 있어요. 다시 끼면 눌러 주세요':'좋아요. 낀 시간을 재고 있어요');}});
const _restart=ACT.restart;ACT.restart=function(){if(on())ACT.careHome();else _restart.apply(this,arguments);};
setInterval(()=>{if(main()&&S.cq.i<0&&!S.done&&+care().goal&&canRedraw())redraw();},60000);
if(on())render();
})();
