/* 개발판 전용: 실제 서버 대신 이 페이지 안의 가짜 서버를 쓴다. 어떤 자료도 밖으로 나가지 않는다 */
(function(){'use strict';
const L=parent.LAB, who=/clinic/.test(location.pathname)?'clinic':'patient', RD=Date, off=L.shift*864e5;
window.LABQ=()=>who==='patient'?'?c='+L.CODE+'&pid='+L.pid:'';
window.Date=class extends RD{constructor(...a){if(a.length)super(...a);else super(RD.now()+off);}static now(){return RD.now()+off;}};
/* 저장 공간: 환자마다 따로 */
const S=L.store[who==='clinic'?'clinic':L.pid]=L.store[who==='clinic'?'clinic':L.pid]||{},st={getItem:k=>k in S?S[k]:null,setItem:(k,v)=>{S[k]=String(v);L.save();},removeItem:k=>{delete S[k];L.save();},clear:()=>{for(const k in S)delete S[k];},key:i=>Object.keys(S)[i]||null,get length(){return Object.keys(S).length;}};
try{Object.defineProperty(window,'localStorage',{value:st});}catch(e){}
const J=(v,s)=>new Response(JSON.stringify(v===undefined?null:v),{status:s||200,headers:{'Content-Type':'application/json'}}), clean=v=>{if(v&&typeof v==='object'){if(v['.sv'])return Date.now();if(Array.isArray(v))return v.map(clean);const o={};for(const k in v){const x=clean(v[k]);if(x!==null&&x!==undefined)o[k]=x;}return Object.keys(o).length?o:null;}return v;};
const get=p=>p.reduce((n,k)=>n&&typeof n==='object'?n[k]:null,L.db), put=(p,v)=>{let n=L.db;p.slice(0,-1).forEach(k=>{n=n[k]=n[k]&&typeof n[k]==='object'?n[k]:{};});const k=p[p.length-1];v=clean(v);if(v===null)delete n[k];else n[k]=JSON.parse(JSON.stringify(v));L.save();L.changed();};
const real=window.fetch.bind(window);window.fetch=async function(u,o){const url=String(u&&u.url||u);o=o||{};
  if(/googleapis\.com/.test(url))return J({email:'lab',idToken:'h.'+btoa('{"user_id":"lab"}')+'.s',id_token:'h.'+btoa('{"user_id":"lab"}')+'.s',refreshToken:'r',refresh_token:'r',expiresIn:'3600',expires_in:'3600'});
  if(!/firebasedatabase\.app/.test(url))return real(u,o);
  await new Promise(r=>setTimeout(r,60));const x=new URL(url),p=x.pathname.replace(/\.json$/,'').split('/').filter(Boolean).map(decodeURIComponent),m=(o.method||'GET').toUpperCase();
  if(m==='GET'){let v=get(p);if(v===undefined)v=null;if(x.searchParams.get('shallow')&&v&&typeof v==='object'){const k={};Object.keys(v).forEach(i=>{k[i]=true;});v=k;}return J(v);}
  if(m==='PUT')put(p,JSON.parse(o.body));else if(m==='PATCH'){const b=JSON.parse(o.body);for(const k in b)put(p.concat(k.split('/')),b[k]);}else if(m==='DELETE')put(p,null);return J(o.body?JSON.parse(o.body):null);};
window.print=function(){};
if(who==='clinic'){const c=L.db.denticheck.clinics[L.CODE].config;if(!S['denticheck.config'])S['denticheck.config']=JSON.stringify(c);S['denticheck.auth']=JSON.stringify({email:L.CODE.toLowerCase()+'@denticheck.clinic',idToken:'h.'+btoa('{"user_id":"lab"}')+'.s',refreshToken:'r',exp:RD.now()+1e12});}
else if(!S['denticheck.patient.introSeen'])S['denticheck.patient.consent']=S['denticheck.patient.consent']||JSON.stringify({agreed:true,v:2,at:new Date().toISOString()});
})();
