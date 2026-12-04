"""Run the application as a real process and exercise HTTP on the default port."""
import os, subprocess, sys, tempfile, time, io
from pathlib import Path
import httpx
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]

def main():
    with tempfile.TemporaryDirectory(prefix='sc-http-') as tmp:
        env={**os.environ,'DATABASE_URL':'sqlite:///'+str(Path(tmp)/'test.db'),'BOOTSTRAP_PASSWORD':'test-password-123','BOOTSTRAP_LOGIN':'admin','COOKIE_SECURE':'0'}
        for args in [['-m','alembic','upgrade','head'],['-m','app.bootstrap']]: subprocess.run([sys.executable,*args],cwd=ROOT,env=env,check=True)
        port=int(os.environ.get('SMOKE_PORT','9232'));url=f'http://127.0.0.1:{port}'
        proc=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port',str(port),'--no-proxy-headers'],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            with httpx.Client(base_url=url,trust_env=False,timeout=3) as c:
                for _ in range(80):
                    if proc.poll() is not None: raise RuntimeError('server exited before startup; port may be in use')
                    try:
                        if c.get('/healthz').status_code==200: break
                    except httpx.RequestError: time.sleep(.1)
                else: raise RuntimeError('server did not start')
                assert 'Сервисный центр' in c.get('/').text
                assert c.get('/api/branding').json()['name']=='Сервисный центр'
                assert c.get('/static/app.js').status_code==200
                r=c.post('/api/login',headers={'Origin':url},json={'login':'admin','password':'test-password-123'});assert r.status_code==200,r.text
                c.headers.update({'X-CSRF-Token':r.json()['csrf'],'Origin':url})
                r=c.post('/api/orders',json={'name':'Smoke','phone':'89000000001','category':'pc','device':'Системный блок','issue':'Гудит'});assert r.status_code==201,r.text
                o=r.json()['order']; did=r.json()['document_id']; oid=o['id']
                r=c.get(f'/print/{did}');assert r.status_code==200 and 'data:image/png;base64' in r.text and 'Системный блок' in r.text
                buf=io.BytesIO();Image.new('RGB',(20,20)).save(buf,'PNG')
                r=c.post(f'/api/orders/{oid}/attachments',data={'kind':'signed_scan','document_id':did},files={'file':('scan.png',buf.getvalue(),'image/png')});assert r.status_code==201,r.text
                assert len(c.get(f'/api/orders/{oid}').json()['attachments'])==1
                assert c.post('/api/logout').status_code==200
                assert c.get('/api/orders').status_code==401
                print(f'PASS: actual HTTP process on port {port}, migrations, bootstrap, static files, authentication, intake, QR print, upload, logout')
        finally:
            proc.terminate()
            try: proc.wait(timeout=5)
            except subprocess.TimeoutExpired: proc.kill();proc.wait()
if __name__=='__main__': main()
