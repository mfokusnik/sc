"""Real HTTP + Chromium smoke test, isolated temporary SQLite DB. No Docker required."""
import os, subprocess, sys, tempfile, time, socket, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]

def run():
    with tempfile.TemporaryDirectory(prefix='sc-browser-') as tmp:
        env={**os.environ,'DATABASE_URL':'sqlite:///'+str(Path(tmp)/'test.db'),'BOOTSTRAP_PASSWORD':'test-password-123','BOOTSTRAP_LOGIN':'admin','COOKIE_SECURE':'0'}
        subprocess.run([sys.executable,'-m','alembic','upgrade','head'],cwd=ROOT,env=env,check=True)
        subprocess.run([sys.executable,'-m','app.bootstrap'],cwd=ROOT,env=env,check=True)
        with socket.socket() as s: s.bind(('127.0.0.1',0));port=s.getsockname()[1]
        origin=f'http://127.0.0.1:{port}'
        with open(Path(tmp)/'server.log','w+') as log:
            proc=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port',str(port),'--no-proxy-headers'],cwd=ROOT,env=env,stdout=log,stderr=log)
            try:
                for _ in range(100):
                    try:
                        with urllib.request.urlopen(origin+'/healthz',timeout=.5) as r: assert r.status==200
                        break
                    except OSError: time.sleep(.1)
                else: raise RuntimeError('server did not start')
                with sync_playwright() as p:
                    exe=os.environ.get('CHROMIUM_PATH') or ('/usr/bin/chromium' if Path('/usr/bin/chromium').exists() else None)
                    browser=p.chromium.launch(executable_path=exe,args=['--no-sandbox'])
                    ctx=browser.new_context(viewport={'width':1440,'height':900})
                    page=ctx.new_page(); errors=[]; page.on('pageerror',lambda e: errors.append(str(e)))
                    page.goto(origin+'/legacy');page.locator('#login_name').fill('admin');page.locator('#login_password').fill('test-password-123');page.get_by_role('button',name='Войти').click()
                    page.locator('#new').click();page.locator('#phone').fill('89000000001');page.locator('#name').fill('Тестовый клиент');page.locator('#device').fill('Чёрный системный блок');page.locator('#issue').fill('Гудит');page.get_by_role('button',name='Принять',exact=True).click()
                    page.get_by_role('heading',name='#000001 · Чёрный системный блок').wait_for()
                    page.locator('#o_status').select_option('diagnostics');page.locator('#diagnosis').fill('Шум вентилятора');page.locator('#edit button[type=submit]').click();page.locator('.pill.diagnostics').wait_for()
                    page.locator('summary').filter(has_text='Добавить произвольную работу').click();page.locator('#line_title').fill('Чистка');page.locator('#line_price').fill('1200');page.locator('#line button[type=submit]').click();page.get_by_text('Чистка',exact=True).wait_for()
                    page.locator('[data-doc=estimate]').click();page.get_by_text('Смета ремонта · v1',exact=True).wait_for()
                    with page.expect_popup() as pop:
                        page.locator('a[href="/print/2"]').click()
                    doc=pop.value;doc.wait_for_load_state();assert 'Чистка' in doc.locator('body').inner_text();assert doc.locator('img[alt="QR для сотрудника"]').evaluate('(x)=>x.naturalWidth')>0
                    doc.emulate_media(media='print');assert not doc.locator('button').is_visible();assert doc.pdf(format='A4').startswith(b'%PDF');doc.close()
                    page.locator('#part_title').fill('Вентилятор');page.locator('#part_price').fill('300');page.locator('#part button[type=submit]').click();page.get_by_text('Вентилятор × 1',exact=True).wait_for()
                    page.locator('[data-nav=parts]').click();page.locator('#ps1').select_option('approved');page.locator('#part1 button').click();page.locator('.pill.approved').wait_for()
                    page.locator('[data-nav=users]').click();page.locator('#uname').fill('Закупщик');page.locator('#ulogin').fill('buyer');page.locator('#upass').fill('test-buyer-123');page.locator('[name=role_buyer]').check();page.locator('#user button[type=submit]').click();page.get_by_text('buyer',exact=True).wait_for()
                    mobile=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True);buyer=mobile.new_page();buyer.on('pageerror',lambda e: errors.append(str(e)));buyer.goto(origin+'/legacy');buyer.locator('#login_name').fill('buyer');buyer.locator('#login_password').fill('test-buyer-123');buyer.get_by_role('button',name='Войти').click();buyer.locator('#ps1').select_option('purchased');buyer.locator('#pa1').fill('320');buyer.locator('#pp1').select_option('paid');buyer.locator('#part1 button').click();buyer.locator('.pill.purchased').wait_for();assert buyer.locator('[data-nav=orders]').count()==0
                    buyer.locator('#ps1').select_option('delivered');buyer.locator('#part1 button').click();buyer.locator('.pill.delivered').wait_for()
                    # A second page in the same staff session opens the QR link and uploads an image.
                    scan=ctx.new_page();scan.on('pageerror',lambda e: errors.append(str(e)));scan.goto(origin+'/legacy?scan=1');scan.locator('#scanfile').wait_for(); image=Path(tmp)/'paper.png';Image.new('RGB',(300,420),'white').save(image);scan.locator('#scanfile').set_input_files(str(image));scan.locator('#scan button[type=submit]').click();scan.get_by_text('Скан сохранён · #1',exact=True).wait_for();scan.close()
                    page.locator('[data-nav=orders]').click();page.locator('[data-order="1"]').click();page.get_by_text('Скан приложен',exact=False).first.wait_for();assert page.get_by_text('Доставлено',exact=True).count()>=1
                    assert not errors,errors
                    browser.close();print('PASS: browser login, intake, editing, print/PDF, procurement, buyer mobile, QR upload, document history; no JS page errors')
            except Exception:
                log.flush();log.seek(0);print(log.read());raise
            finally:
                proc.terminate()
                try: proc.wait(timeout=5)
                except subprocess.TimeoutExpired: proc.kill();proc.wait()
if __name__=='__main__': run()
