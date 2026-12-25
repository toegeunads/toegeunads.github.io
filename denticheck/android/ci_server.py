"""앱 알림 시험용 가짜 서버(에뮬레이터 전용): 앱 화면 파일 + 메시지 저장소 + 실시간 스트림. 실제 서버에는 접속하지 않음"""
import http.server,json,os,sys,threading,time
from urllib.parse import urlparse,unquote
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),'..','..')); PID='testpatient00000001'
day=time.strftime('%Y-%m-%d',time.localtime(time.time()-2*86400))
P=['denticheck','clinics','A1234']
DB={'denticheck':{'clinics':{'A1234':{'config':{'code':'A1234','clinicName':'예시치과','clinicPhone':'033-000-0000'},'patients':{PID:{'pid':PID,'name':'가나다','phone':'010-0000-0000','surgeryDate':day,'implants':[{'site':'#46','maker':'오스템'}],'meds':{'start':day,'days':5,'times':['08:00','13:00','19:00']}}},'messages':{PID:{}}}}}}
CV=threading.Condition(); VER=[0]
def node(p,mk=False):
    n=DB
    for k in p:
        if mk: n=n.setdefault(k,{})
        elif not isinstance(n,dict) or k not in n: return None
        else: n=n[k]
    return n
class H(http.server.SimpleHTTPRequestHandler):
    protocol_version='HTTP/1.1'
    def __init__(s,*a,**k): super().__init__(*a,directory=ROOT,**k)
    def path_(s): return [unquote(x) for x in urlparse(s.path).path[:-5].strip('/').split('/')]
    def out(s,b,t='application/json',code=200):
        s.send_response(code); s.send_header('Content-Type',t); s.send_header('Content-Length',str(len(b))); s.send_header('Access-Control-Allow-Origin','*'); s.end_headers(); s.wfile.write(b)
    def do_GET(s):
        u=urlparse(s.path).path
        if u.startswith('/denticheck/clinics/') and u.endswith('.json'):
            p=s.path_()
            if 'event-stream' in s.headers.get('Accept',''):
                s.send_response(200); s.send_header('Content-Type','text/event-stream'); s.send_header('Connection','close'); s.end_headers(); print('stream open',flush=True); seen=-1
                try:
                    while True:
                        with CV:
                            if VER[0]==seen: CV.wait(20)
                            new=VER[0]!=seen; seen=VER[0]
                        s.wfile.write((('event: put\ndata: '+json.dumps({'path':'/','data':node(p)})) if new else 'event: keep-alive\ndata: null').encode()+b'\n\n'); s.wfile.flush()
                except OSError: print('stream closed',flush=True); return
            return s.out(json.dumps(node(p)).encode())
        if u.endswith('/patient/') or u.endswith('/patient/index.html'):
            h=open(ROOT+'/denticheck/patient/index.html',encoding='utf-8').read().replace('https://denticheak-pilot-default-rtdb.asia-southeast1.firebasedatabase.app','http://localhost').replace('<head>','<head><script>if(!localStorage.x){localStorage.x=1;localStorage.setItem("denticheck.patient.consent",JSON.stringify({agreed:true,v:2,at:"2026-12-01T00:00:00Z"}));localStorage.setItem("denticheck.patient.easy","false")}</script>',1)
            sys.path.insert(0,ROOT+'/denticheck/tools'); import csp; h=csp.apply(h,db='http://localhost',auth=False)
            return s.out(h.encode(),'text/html; charset=utf-8')
        super().do_GET()
    def do_PUT(s):
        b=json.loads(s.rfile.read(int(s.headers['Content-Length']))); p=s.path_()
        with CV: node(p[:-1],True)[p[-1]]=b; VER[0]+=1; CV.notify_all()
        print('PUT','/'.join(p[4:]),json.dumps(b,ensure_ascii=False),flush=True); s.out(json.dumps(b).encode())
    def do_OPTIONS(s):
        s.send_response(204); [s.send_header('Access-Control-Allow-'+k,v) for k,v in (('Origin','*'),('Methods','*'),('Headers','*'))]; s.send_header('Content-Length','0'); s.end_headers()
    def log_message(s,*a): pass
http.server.ThreadingHTTPServer(('0.0.0.0',80),H).serve_forever()
