"""Real mobile Chromium acceptance for repair reception, refills and the internal showcase."""
import os, re, socket, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
OUTPUT=Path(os.getenv('UI_SCREENSHOTS','artifacts/ui'))

def login(page,origin,username,password):
    page.goto(origin)
    page.get_by_label('Логин').fill(username)
    page.locator('input[autocomplete=current-password]').fill(password)
    page.get_by_role('button',name='Войти').click()
    expect(page.locator('.main-surface')).to_be_visible()
    return page.context.request.get(origin+'/api/me').json()['csrf']

def capture(page,name):
    OUTPUT.mkdir(parents=True,exist_ok=True)
    page.screenshot(path=str(OUTPUT/(name+'.png')),animations='disabled')

def fits(page):
    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1'), 'Page overflows the viewport'
    for loc in page.locator('.work-drawer-content:visible').all():
        assert loc.evaluate('(el) => el.scrollWidth <= el.clientWidth + 1'), 'Drawer overflows the viewport'

def check(origin):
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or ('/usr/bin/chromium' if Path('/usr/bin/chromium').exists() else None),args=['--no-sandbox'])
        desktop=browser.new_context(viewport={'width':1440,'height':900})
        admin=desktop.new_page()
        csrf=login(admin,origin,'admin','test-password-123')
        def call(path,data):
            r=desktop.request.post(origin+path,headers={'X-CSRF-Token':csrf},data=data)
            assert r.ok,r.text()
            return r.json()
        call('/api/users',{'login':'engineer','name':'Инженер','password':'test-engineer-123','roles':['engineer']})
        call('/api/prices',{'category':'cartridge','model':'HP 85A','aliases':['CE285A'],'title':'Заправка','price':65000,'cost':20000})
        admin.locator('.sidebar').get_by_text('Витрина',exact=True).click()
        admin.get_by_role('button',name='Новый товар').click()
        admin.get_by_label('Название',exact=True).fill('Ноутбук Lenovo T480')
        admin.get_by_label('Артикул',exact=True).fill('T480-01')
        admin.get_by_label('Состояние',exact=True).click()
        admin.get_by_role('option',name='Б/у',exact=True).click()
        admin.get_by_label('Розничная цена, ₽').fill('25000')
        admin.get_by_label('Место хранения').fill('Полка 2')
        admin.get_by_role('button',name='Сохранить',exact=True).click()
        expect(admin.get_by_role('button',name='Ноутбук Lenovo T480')).to_be_visible()
        capture(admin,'showcase-desktop')
        call('/api/showcase',{'title':'Мышь Logitech M185','condition':'new','price':120000,'quantity':3})
        ctx=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,device_scale_factor=1)
        page=ctx.new_page();errors=[]
        page.on('pageerror',lambda err:errors.append(str(err)))
        try:
            login(page,origin,'engineer','test-engineer-123')
            dock=page.locator('.mobile-dock')
            expect(dock).to_be_visible()
            dock.get_by_role('button',name='Приём техники').click()
            expect(page.locator('.drawer-workspace').get_by_label('Телефон',exact=True)).to_be_visible()
            fits(page);capture(page,'repair-intake-mobile')
            page.locator('.drawer-tools').get_by_role('button',name='Закрыть').click()
            dock.get_by_role('button',name='Приём картриджей').click()
            drawer=page.locator('.drawer-workspace')
            drawer.get_by_label('Телефон',exact=True).fill('89000000055')
            drawer.get_by_label('Клиент',exact=True).fill('Тестовый клиент')
            row=drawer.locator('.refill-row').first
            row.get_by_label('Модель картриджа').fill('CE285A')
            row.get_by_label('Кол-во').fill('2')
            row.get_by_label('Услуга из прайса').click()
            page.get_by_role('option',name=re.compile('Заправка')).click()
            expect(row.get_by_label('Цена за шт., ₽')).to_have_value('650')
            drawer.get_by_role('button',name='Добавить картридж').click()
            row2=drawer.locator('.refill-row').nth(1)
            row2.get_by_label('Модель картриджа').fill('Canon 725')
            row2.get_by_label('Цена за шт., ₽').fill('700')
            fits(page);capture(page,'refill-intake-mobile')
            drawer.get_by_role('button',name='Принять картриджи').click()
            expect(drawer.get_by_role('heading',name='Картриджи приняты')).to_be_visible()
            assert drawer.get_by_role('button',name=re.compile('CE285A')).count()==2
            href=drawer.get_by_role('link',name='Печать квитанций').get_attribute('href')
            printed=ctx.request.get(origin+href)
            assert printed.ok and printed.text().count('<main class="paper">')==3
            capture(page,'refill-result-mobile')
            page.locator('.drawer-tools').get_by_role('button',name='Закрыть').click()
            dock.get_by_role('button',name='Витрина').click()
            expect(page.get_by_role('heading',name='Витрина',exact=True)).to_be_visible()
            expect(page.get_by_text('Ноутбук Lenovo T480',exact=True)).to_be_visible()
            expect(page.get_by_role('button',name='Новый товар')).to_have_count(0)
            for width,height in [(360,800),(390,844),(430,932)]:
                page.set_viewport_size({'width':width,'height':height})
                fits(page);capture(page,'showcase-mobile-'+str(width))
            page.get_by_label('Поиск товаров').fill('T480')
            expect(page.get_by_text('Мышь Logitech M185',exact=True)).to_have_count(0)
            page.get_by_text('Ноутбук Lenovo T480',exact=True).click()
            expect(page.get_by_text('Место хранения: Полка 2',exact=True)).to_be_visible()
            fits(page);capture(page,'product-mobile')
            assert not errors,errors
        except Exception:
            capture(page,'frontdesk-failure')
            raise
        finally:
            browser.close()


def check_settings(origin):
    """Independent regression: page must render, save, upload and delete logo."""
    from io import BytesIO
    from PIL import Image
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or ('/usr/bin/chromium' if Path('/usr/bin/chromium').exists() else None),args=['--no-sandbox'])
        ctx=browser.new_context(viewport={'width':1440,'height':900})
        page=ctx.new_page();errors=[]
        page.on('pageerror',lambda err:errors.append(str(err)))
        try:
            login(page,origin,'admin','test-password-123')
            page.locator('.sidebar').get_by_text('Организация',exact=True).click()
            expect(page.get_by_role('heading',name='Организация',exact=True)).to_be_visible()
            name=page.get_by_role('textbox',name=re.compile('Название организации'))
            expect(name).to_be_visible()
            name.fill('Тестовый сервис приёмки')
            page.get_by_role('button',name='Сохранить',exact=True).click()
            expect(page.get_by_role('button',name='Сохранить',exact=True)).to_be_disabled()
            assert ctx.request.get(origin+'/api/branding').json()['name']=='Тестовый сервис приёмки'
            buf=BytesIO();Image.new('RGB',(32,32),'#236c55').save(buf,format='PNG')
            with page.expect_file_chooser() as chooser:
                page.get_by_role('button',name='Логотип / фавикон').click()
            chooser.value.set_files({'name':'logo.png','mimeType':'image/png','buffer':buf.getvalue()})
            expect(page.get_by_role('button',name='Удалить',exact=True)).to_be_visible()
            assert ctx.request.get(origin+'/api/branding').json()['icon']
            expect(page.locator('img[alt="Логотип"]')).to_be_visible()
            capture(page,'organization-desktop')
            page.get_by_role('button',name='Удалить',exact=True).click()
            expect(page.get_by_role('button',name='Удалить',exact=True)).to_have_count(0)
            assert ctx.request.get(origin+'/api/branding').json()['icon'] is None
            page.set_viewport_size({'width':390,'height':844})
            fits(page);capture(page,'organization-mobile')
            page.reload()
            expect(page.locator('.main-surface')).to_be_visible()
            page.get_by_role('button',name='Меню',exact=True).click()
            page.locator('.sidebar').get_by_text('Организация',exact=True).click()
            expect(page.get_by_role('textbox',name=re.compile('Название организации'))).to_have_value('Тестовый сервис приёмки')
            assert not errors,errors
        except Exception:
            capture(page,'organization-failure')
            raise
        finally:
            browser.close()

def main():
    if not (ROOT/'app/ui/index.html').is_file(): raise SystemExit('React build absent')
    with tempfile.TemporaryDirectory(prefix='sc-frontdesk-') as tmp:
        env={**os.environ,'DATABASE_URL':'sqlite:///'+str(Path(tmp)/'db.sqlite'),'BOOTSTRAP_PASSWORD':'test-password-123','BOOTSTRAP_LOGIN':'admin','COOKIE_SECURE':'0'}
        for cmd in [['-m','alembic','upgrade','head'],['-m','app.bootstrap']]:
            subprocess.run([sys.executable,*cmd],cwd=ROOT,env=env,check=True)
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        origin=f'http://127.0.0.1:{port}'
        with open(Path(tmp)/'server.log','w+') as log:
            proc=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port',str(port)],cwd=ROOT,env=env,stdout=log,stderr=log)
            try:
                for _ in range(100):
                    try:
                        with urllib.request.urlopen(origin+'/healthz',timeout=.5) as r: assert r.status==200
                        break
                    except OSError:time.sleep(.1)
                else:raise RuntimeError('Server did not start')
                if '--settings' in sys.argv:
                    check_settings(origin)
                    print('PASS: organization settings, branding upload/delete and mobile layout')
                else:
                    check(origin)
                    print('PASS: mobile repair intake, cartridge batch and showcase')
            except Exception:
                log.flush();log.seek(0);print(log.read());raise
            finally:
                proc.terminate()
                try:proc.wait(timeout=5)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()

if __name__=='__main__':main()
