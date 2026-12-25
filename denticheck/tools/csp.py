"""페이지에 '우리 코드만 실행' 규칙(CSP)을 넣는다. 화면 안의 스크립트를 고친 뒤에는 꼭 다시 실행해야 한다.
python denticheck/tools/csp.py         모든 페이지에 다시 계산해 넣기
python denticheck/tools/csp.py --check 맞는지만 확인 (자동 점검에서 사용)
"""
import base64,glob,hashlib,os,re,sys
DIR=os.path.abspath(os.path.join(os.path.dirname(__file__),'..'))
DB='https://denticheak-pilot-default-rtdb.asia-southeast1.firebasedatabase.app'
META=re.compile(r'<meta http-equiv="Content-Security-Policy"[^>]*>\n?')
def apply(h,db=DB,auth=True):
    h=META.sub('',h)
    js=[m.group(2) for m in re.finditer(r'<script([^>]*)>(.*?)</script>',h,re.S) if 'src=' not in m.group(1) and 'ld+json' not in m.group(1)]
    hs=' '.join("'sha256-"+base64.b64encode(hashlib.sha256(x.encode()).digest()).decode()+"'" for x in js)
    con="'self' "+db+(' https://identitytoolkit.googleapis.com https://securetoken.googleapis.com' if auth else '')
    csp=f"default-src 'none'; script-src 'self' {hs}; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' data: blob:; font-src 'self' data:; connect-src {con}; manifest-src 'self'; worker-src 'self'; base-uri 'none'; form-action 'none'"
    return re.sub(r'(<meta charset="[^"]*">\n?)',lambda m:m.group(1)+f'<meta http-equiv="Content-Security-Policy" content="{csp}">\n',h,count=1,flags=re.I)
def pages(): return sorted(f for f in glob.glob(DIR+'/**/index.html',recursive=True))
if __name__=='__main__':
    bad=0
    for f in pages():
        s=open(f,encoding='utf-8',newline='').read(); n=apply(s,auth='identitytoolkit' in s)
        if 'Content-Security-Policy' not in n: print('넣을 자리를 못 찾음',f); bad+=1
        if s!=n:
            if '--check' in sys.argv: print('다시 계산 필요:',os.path.relpath(f,DIR)); bad+=1
            else: open(f,'w',encoding='utf-8',newline='').write(n); print('갱신',os.path.relpath(f,DIR))
    print('CSP','문제 있음' if bad else '정상'); sys.exit(1 if bad else 0)
