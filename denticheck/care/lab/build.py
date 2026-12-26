"""개발판 만들기: 지금 브랜치의 병원 화면과 환자 앱을 가짜 서버에 연결한 묶음으로 내보낸다. python denticheck/care/lab/build.py <폴더>"""
import os,re,shutil,sys
D=os.path.abspath(os.path.join(os.path.dirname(__file__),'..','..')); O=sys.argv[1]; shutil.rmtree(O,ignore_errors=True); os.makedirs(O+'/care')
for f in ('care.js','patient-care.js','clinic-care.js'): shutil.copy(f'{D}/care/{f}',O+'/care/')
for f in ('index.html','lab.js','seed.js'): shutil.copy(f'{D}/care/lab/{f}',O)
shutil.copytree(D+'/patient/img',O+'/img'); shutil.copytree(D+'/clinic/img',O+'/img',dirs_exist_ok=True); shutil.copytree(D+'/clinic/icons',O+'/icons')
for n in ('patient','clinic'):
    s=open(f'{D}/{n}/index.html',encoding='utf-8').read()
    def cut(p,c=1):
        global s
        s,k=re.subn(p,'',s,flags=re.S); assert k>=c,p
    cut(r'<meta http-equiv="Content-Security-Policy"[^>]*>\n?'); cut(r'<script>if\(top!==self\).*?</script>\n?'); cut(r'<link rel="manifest"[^>]*>\n?'); cut(r"\n[^\n]*serviceWorker' in navigator[^\n]*"); cut(r'<script>\s*/\* 새 버전 자동 반영.*?</script>\n?')
    s=s.replace('../care/','care/').replace('../patient/index.html','patient.html').replace('location.search','LABQ()').replace('<head>','<head>\n<script src="lab.js"></script>',1)
    open(f'{O}/{n}.html','w',encoding='utf-8').write(s)
print(sum(len(x[2]) for x in os.walk(O)),'개 파일')
