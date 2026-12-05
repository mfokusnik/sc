"""Playwright for the new React build; isolated SQLite, no real data.
Run after `npm run build` and copying frontend/dist to app/ui. Fails if legacy UI loaded.
"""
import os, re, socket, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from PIL import Image
from review_data import seed_review_data
ROOT=Path(__file__).resolve().parents[1]


def open_section(page,label):
    admin={'Организация','Прайс-лист','Коммерческая политика','Сотрудники','Почта','Импорт Excel','Приёмка и хранение','Статусы заявок','Правила и архив','Правила вознаграждения'}
    manager={'Отчёты','Ежедневная отчётность','Расчёты с сотрудниками','Доступ инженеров'}
    if label in admin or label in manager:
        hub='Настройки' if label in admin else 'Управление'
        page.locator('.sidebar').get_by_text(hub,exact=True).click()
        page.locator('.settings-entry').get_by_text(label,exact=True).click()
    else:page.locator('.sidebar').get_by_text(label,exact=True).click()

def main():
    if not (ROOT/'app/ui/index.html').is_file():
        raise SystemExit('Build React first (see README); app/ui/index.html is absent')
    with tempfile.TemporaryDirectory(prefix='sc-ui-') as tmp:
        env={**os.environ,'DATABASE_URL':'sqlite:///'+str(Path(tmp)/'test.db'),'COOKIE_SECURE':'0'}
        for cmd in [['-m','alembic','upgrade','head'],['-m','scripts.seed_test_admin']]:
            subprocess.run([sys.executable,*cmd],cwd=ROOT,env=env,check=True)
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0)); port=sock.getsockname()[1]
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
                    browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or ('/usr/bin/chromium' if Path('/usr/bin/chromium').exists() else None),args=['--no-sandbox'])
                    ctx=browser.new_context(viewport={'width':1440,'height':900});page=ctx.new_page(); errors=[]
                    def watch(pg):
                        pg.on('pageerror',lambda e:errors.append(str(e)))
                        pg.on('console',lambda m:errors.append(m.text) if m.type=='error' and ('Content Security Policy' in m.text or 'Refused to' in m.text) else None)
                    watch(page);page.goto(origin);expect(page.locator('#root')).to_have_count(1)
                    expect(page.locator('input[autocomplete=current-password]')).to_be_visible()
                    if os.getenv('UI_SCREENSHOTS'):
                        output=Path(os.environ['UI_SCREENSHOTS']);output.mkdir(parents=True,exist_ok=True);page.screenshot(path=str(output/'login.png'),full_page=True)
                    page.get_by_label('Логин').fill('admin');page.locator('input[autocomplete=current-password]').fill('test-password-123');page.get_by_role('button',name='Войти').click()
                    expect(page.get_by_role('heading',name='Обзор работы')).to_be_visible();page.locator('.sidebar').get_by_text('Заявки',exact=True).click();expect(page.locator('.mantine-AppShell-main').get_by_role('heading',name='Заявки',exact=True)).to_be_visible();expect(page.locator('.ag-root')).to_be_visible()
                    page.get_by_role('button',name='Новая заявка',exact=True).click();page.get_by_label('Телефон',exact=True).fill('89000000001');page.get_by_label('Клиент',exact=True).fill('Тестовый клиент');page.get_by_role('textbox',name='Модель / описание',exact=True).fill('Чёрный системный блок');page.get_by_label('Неисправность со слов клиента',exact=True).fill('Гудит');page.get_by_label('Серийный номер / IMEI').fill('SC-TEST-582')
                    if os.getenv('UI_SCREENSHOTS'):
                        output=Path(os.environ['UI_SCREENSHOTS']);output.mkdir(parents=True,exist_ok=True);page.screenshot(path=str(output/'intake.png'),animations='disabled')
                    page.get_by_role('button',name='Принять',exact=True).click();expect(page.get_by_text('Заявка №000001 принята')).to_be_visible()
                    # Print page (without auto print to avoid modal in automation).
                    href=page.get_by_role('link',name='Печать квитанции').get_attribute('href');doc=ctx.new_page();doc.goto(origin+href.split('?')[0]);expect(doc.get_by_text('Чёрный системный блок',exact=False)).to_be_visible();doc.emulate_media(media='print');assert doc.pdf(format='A4').startswith(b'%PDF');doc.close()
                    page.get_by_role('button',name='Открыть заявку').click();expect(page.get_by_role('heading',name='#000001 · Чёрный системный блок')).to_be_visible()
                    page.get_by_label('Диагностика',exact=True).fill('Шум вентилятора');page.get_by_role('button',name='Сохранить',exact=True).click();expect(page.get_by_role('button',name='Сохранить',exact=True)).to_be_disabled()
                    page.get_by_role('tab',name='Смета (0)').click();page.get_by_label('Название',exact=True).fill('Чистка');page.get_by_label('Цена, ₽',exact=True).fill('1200');page.get_by_role('button',name='Добавить',exact=True).last.click();expect(page.get_by_role('cell',name=re.compile(r'^Чистка(?:\s|$)'))).to_be_visible()
                    
                    page.get_by_role('button',name='Гарантия: Чистка',exact=True).click()
                    page.get_by_role('menuitem',name='6 мес.',exact=True).click()
                    expect(page.get_by_role('button',name='Гарантия: Чистка',exact=True)).to_contain_text('6 мес.')
                    if os.getenv('UI_SCREENSHOTS'): page.screenshot(path=str(output/'estimate.png'),animations='disabled')
                    page.get_by_role('tab',name='Запчасти (0)').click();page.get_by_label('Запчасть',exact=True).fill('Вентилятор');page.get_by_label('Ожидаемая цена, ₽').fill('300');page.get_by_role('button',name='Рекомендовать',exact=True).click();expect(page.get_by_text('Вентилятор × 1')).to_be_visible();expect(page.get_by_text('Рекомендовано',exact=True)).to_be_visible();page.get_by_role('button',name='Отправить в закупки',exact=True).click();expect(page.get_by_text('Запрошено',exact=True)).to_be_visible()
                    
                    if os.getenv('UI_SCREENSHOTS'): page.screenshot(path=str(output/'order-parts.png'),animations='disabled')
                    page.get_by_role('tab',name='Документы (1)').click();page.get_by_role('button',name='Смета ремонта',exact=True).click();expect(page.get_by_role('tab',name='Документы (2)')).to_be_visible()
                    if os.getenv('UI_SCREENSHOTS'):
                        output=Path(os.environ['UI_SCREENSHOTS']);output.mkdir(parents=True,exist_ok=True);page.screenshot(path=str(output/'order-detail.png'),full_page=True)
                    page.get_by_role('tab',name='Работа',exact=True).click()
                    page.get_by_role('button',name='Отметить оплату',exact=True).click();page.get_by_role('dialog',name='Подтверждение оплаты').get_by_role('button',name='Отметить оплату',exact=True).click()
                    expect(page.get_by_role('button',name='Исправить отметку',exact=True)).to_be_visible()
                    if os.getenv('UI_SCREENSHOTS'): page.screenshot(path=str(output/'payment.png'),animations='disabled')
                    # Journal filter and row context survive opening/closing the drawer.
                    page.get_by_role('button',name='Закрыть',exact=True).click()
                    expect(page.locator('.mantine-AppShell-main').get_by_role('heading',name='Заявки',exact=True)).to_be_visible()
                    page.get_by_label('Поиск заявок').fill('Чёрный')
                    expect(page.locator('.ag-root').get_by_text('Чёрный системный блок',exact=True)).to_be_visible()
                    page.locator('.ag-root').get_by_text('Чёрный системный блок',exact=True).click()
                    expect(page.get_by_role('heading',name='#000001 · Чёрный системный блок')).to_be_visible()
                    page.get_by_role('button',name='Развернуть',exact=True).click()
                    expect(page.get_by_role('button',name='Свернуть',exact=True)).to_be_visible()
                    page.get_by_role('button',name='Закрыть',exact=True).click()
                    expect(page.get_by_label('Поиск заявок')).to_have_value('Чёрный')
                    if os.getenv('UI_SCREENSHOTS'): page.screenshot(path=str(output/'journal.png'),full_page=True)
                    page.get_by_role('button',name='Быстрый поиск').click()
                    page.get_by_role('textbox',name='Быстрый поиск').fill('SC-TEST-582')
                    expect(page.get_by_role('button',name='#000001 · Чёрный системный блок',exact=False)).to_be_visible()
                    expect(page.get_by_role('dialog',name='Быстрый поиск').get_by_text('Тестовый клиент',exact=True)).to_be_visible()
                    if os.getenv('UI_SCREENSHOTS'): page.screenshot(path=str(output/'global-search.png'),full_page=True)
                    page.get_by_role('textbox',name='Быстрый поиск').press('Enter')
                    expect(page.get_by_role('heading',name='#000001 · Чёрный системный блок')).to_be_visible()
                    # Staff scan page reached from QR.
                    scan=ctx.new_page();watch(scan);scan.goto(origin+'/?scan=1');image=Path(tmp)/'paper.png';Image.new('RGB',(300,420),'white').save(image);scan.locator('input[type=file]').set_input_files(str(image));scan.get_by_role('button',name='Сохранить скан').click();expect(scan.get_by_text('Скан сохранён · #1')).to_be_visible();scan.close()
                    # Linked client context and repeated intake must be real routes, not static mockups.
                    page.locator('.drawer-workspace').get_by_role('button',name='Тестовый клиент',exact=False).click()
                    expect(page.get_by_role('heading',name='История обслуживания')).to_be_visible()
                    if os.getenv('UI_SCREENSHOTS'): page.screenshot(path=str(output/'client-history.png'),full_page=True)
                    page.locator('.drawer-workspace').get_by_role('button',name='Новая заявка',exact=True).click()
                    expect(page.get_by_label('Клиент',exact=True)).to_have_value('Тестовый клиент')
                    expect(page.get_by_label('Телефон',exact=True)).to_have_value('89000000001')
                    page.get_by_role('button',name='К предыдущей записи').click()
                    expect(page.get_by_role('heading',name='История обслуживания')).to_be_visible()
                    page.get_by_role('button',name='Закрыть',exact=True).click()
                    # Seed a buyer and approve the part over the same authenticated API session.
                    me=ctx.request.get(origin+'/api/me').json();headers={'X-CSRF-Token':me['csrf']}
                    # Finish the original repair through the real API, then accept a return through the UI.
                    original=ctx.request.get(origin+'/api/orders/1').json()
                    for status in ('diagnostics','repair','ready','issued'):
                        response=ctx.request.patch(origin+'/api/orders/1',headers=headers,data={'version':original['version'],'status':status});assert response.ok,response.text();original=response.json()
                    page.get_by_role('button',name='Быстрый поиск').click()
                    page.get_by_role('textbox',name='Быстрый поиск').fill('SC-TEST-582')
                    page.get_by_role('dialog',name='Быстрый поиск').get_by_role('button',name='#000001 · Чёрный системный блок',exact=False).click()
                    drawer=page.locator('.drawer-workspace')
                    # Closed repair facts remain editable and old/new values are visible in history.
                    expect(drawer.get_by_label('Статус',exact=True)).to_have_value('Выдано')
                    drawer.get_by_label('Серийный номер / IMEI').fill('SC-TEST-583')
                    with page.expect_response(lambda r:r.url==origin+'/api/orders/1' and r.request.method=='PATCH') as saved:
                        drawer.get_by_role('button',name='Сохранить',exact=True).click()
                    assert saved.value.ok,saved.value.text()
                    expect(drawer.get_by_role('button',name='Сохранить',exact=True)).to_be_disabled()
                    revised=ctx.request.get(origin+'/api/orders/1').json()
                    assert revised['attributes']['serial_number']=='SC-TEST-583' and revised['status']=='issued'
                    assert any(h['detail'].get('serial_number')==['SC-TEST-582','SC-TEST-583'] for h in revised['history'])
                    drawer.get_by_role('tab',name='История',exact=True).click()
                    expect(drawer.get_by_text('SC-TEST-582 → SC-TEST-583',exact=True)).to_be_visible()
                    drawer.get_by_role('tab',name='Работа',exact=True).click()
                    drawer.get_by_role('button',name='Гарантийное обращение',exact=True).click()
                    expect(drawer.get_by_role('heading',name='Гарантийное обращение',exact=True)).to_be_visible()
                    expect(drawer.get_by_label('Клиент',exact=True)).to_have_value('Тестовый клиент')
                    expect(drawer.get_by_role('textbox',name='Модель / описание',exact=True)).to_have_value('Чёрный системный блок')
                    drawer.get_by_label('Позиция исходного ремонта').click()
                    page.get_by_role('option',name='Чистка',exact=False).click()
                    drawer.get_by_label('Неисправность со слов клиента',exact=True).fill('Повторный шум')
                    if os.getenv('UI_SCREENSHOTS'): page.screenshot(path=str(output/'warranty-intake.png'),animations='disabled')
                    drawer.get_by_role('button',name='Принять',exact=True).click()
                    expect(drawer.get_by_role('heading',name='Заявка №000002 принята',exact=True)).to_be_visible()
                    drawer.get_by_role('button',name='Открыть заявку').click()
                    expect(drawer.get_by_role('button',name='Исходная заявка #000001',exact=True)).to_be_visible()
                    drawer.get_by_label('Решение по гарантии').click()
                    page.get_by_role('option',name='Гарантийный ремонт',exact=True).click()
                    expect(drawer.get_by_label('Решение по гарантии')).to_have_value('Гарантийный ремонт')
                    assert ctx.request.get(origin+'/api/orders/2').json()['warranty_decision']=='covered'
                    if os.getenv('UI_SCREENSHOTS'): page.screenshot(path=str(output/'warranty-return.png'),animations='disabled')
                    page.get_by_role('button',name='Закрыть',exact=True).click()
                    assert ctx.request.post(origin+'/api/users',headers=headers,data={'login':'buyer','name':'Закупщик','password':'test-buyer-123','roles':['buyer']}).ok
                    return_order=ctx.request.get(origin+'/api/orders/2').json()
                    new_part=ctx.request.post(origin+'/api/orders/2/parts',headers=headers,data={'version':return_order['version'],'title':'Запчасть для повторного ремонта','estimated':32000,'status':'requested'});assert new_part.ok,new_part.text()
                    part=new_part.json()['parts'][0];approved=ctx.request.patch(origin+f'/api/parts/{part["id"]}',headers=headers,data={'version':part['version'],'status':'approved'});assert approved.ok,approved.text()
                    mobile=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True);buyer=mobile.new_page();watch(buyer);buyer.goto(origin);buyer.get_by_label('Логин').fill('buyer');buyer.locator('input[autocomplete=current-password]').fill('test-buyer-123');buyer.get_by_role('button',name='Войти').click();expect(buyer.get_by_role('heading',name='Закупки')).to_be_visible();
                    # Mobile front desk: narrow viewport, separate authenticated session.
                    phone=browser.new_context(viewport={'width':360,'height':780},is_mobile=True,has_touch=True)
                    front=phone.new_page();watch(front);front.goto(origin);front.get_by_label('Логин').fill('admin');front.locator('input[autocomplete=current-password]').fill('test-password-123');front.get_by_role('button',name='Войти').click()
                    dock=front.locator('.mobile-dock');expect(dock).to_be_visible();dock.get_by_role('button',name='Журнал заявок').click();expect(front.get_by_label('Поиск заявок')).to_be_visible()
                    assert front.locator('body').evaluate('(b)=>b.scrollWidth<=window.innerWidth+1')
                    front.get_by_label('Поиск заявок').fill('SC-TEST-583');front.locator('.directory-row').filter(has_text='Чёрный системный блок').first.click()
                    mobile_drawer=front.locator('.drawer-workspace');expect(mobile_drawer.get_by_label('Серийный номер / IMEI')).to_be_editable()
                    expect(mobile_drawer.get_by_role('link',name='Позвонить')).to_have_attribute('href','tel:89000000001')
                    assert front.locator('.work-drawer-content').evaluate('(b)=>b.scrollWidth<=b.clientWidth+1')
                    if os.getenv('UI_SCREENSHOTS'): front.screenshot(path=str(output/'mobile-order.png'),animations='disabled')
                    front.goto(origin+'/?order=1');expect(front.locator('.drawer-workspace').get_by_label('Серийный номер / IMEI')).to_have_value('SC-TEST-583')
                    label=phone.request.get(origin+'/print/label/1');assert label.ok and 'data:image/png;base64' in label.text()
                    phone.close()
                    if os.getenv('UI_SCREENSHOTS'): buyer.screenshot(path=str(output/'buyer-active.png'),animations='disabled')
                    assert buyer.locator('body').evaluate('(b)=>b.scrollWidth<=window.innerWidth+1')
                    buyer.locator('.procurement-card').filter(has=buyer.get_by_text('Запчасть для повторного ремонта',exact=True)).get_by_role('button',name='Открыть закупку',exact=True).click();buyer.get_by_role('textbox',name='Статус',exact=True).click();buyer.get_by_role('option',name='Заказано',exact=True).click();buyer.get_by_role('button',name='Сохранить',exact=True).click();expect(buyer.locator('.procurement-card').filter(has=buyer.get_by_text('Запчасть для повторного ремонта',exact=True)).get_by_text('Заказано',exact=True)).to_be_visible();buyer.locator('.procurement-card').filter(has=buyer.get_by_text('Запчасть для повторного ремонта',exact=True)).get_by_role('button',name='Куплено',exact=True).click();buyer.get_by_label('Фактическая стоимость, ₽').fill('320');buyer.get_by_label('Оплачено',exact=True).check();buyer.get_by_role('button',name='Сохранить',exact=True).click();buyer.get_by_role('textbox',name='Состояние закупки',exact=True).click();buyer.get_by_role('option',name='Куплено',exact=True).click();expect(buyer.locator('.procurement-card').filter(has=buyer.get_by_text('Запчасть для повторного ремонта',exact=True)).get_by_text('Куплено',exact=True)).to_be_visible();assert not errors,errors
                    if os.getenv('UI_SCREENSHOTS'):
                        output=Path(os.environ['UI_SCREENSHOTS']);output.mkdir(parents=True,exist_ok=True);page.screenshot(path=str(output/'order.png'),full_page=True);buyer.screenshot(path=str(output/'buyer.png'),full_page=True)
                    if os.getenv('UI_SCREENSHOTS'):
                        def call(method,path,data):
                            r=ctx.request.fetch(origin+path,method=method,headers=headers,data=data);assert r.ok,r.text();return r.json()
                        seed_review_data(call)
                        # Screens must be captured only after real data arrives. No artificial layout prototypes.
                        page.reload();expect(page.get_by_role('heading',name='Обзор работы')).to_be_visible();page.locator('.sidebar').get_by_text('Заявки',exact=True).click();expect(page.locator('.mantine-AppShell-main').get_by_role('heading',name='Заявки',exact=True)).to_be_visible()
                        expect(page.locator('.ag-root').get_by_text('HP LaserJet Pro M404',exact=True)).to_be_visible()
                        def capture(name):
                            page.locator('.mantine-AppShell-main').wait_for(state='visible')
                            assert page.locator('body').evaluate('(b)=>b.scrollWidth<=window.innerWidth+1'),name
                            page.screenshot(path=str(output/(name+'.png')),full_page=True,animations='disabled')
                        capture('journal-populated')
                        page.locator('.ag-root').get_by_text('HP LaserJet Pro M404',exact=True).click()
                        expect(page.get_by_role('heading',name='HP LaserJet Pro M404',exact=False)).to_be_visible();capture('order-work-populated')
                        page.get_by_role('tab',name='Смета (1)').click();expect(page.get_by_role('cell',name=re.compile(r'^Профилактическая чистка(?:\s|$)'))).to_be_visible();capture('order-estimate-populated')
                        page.get_by_role('tab',name='История').click();expect(page.get_by_text('История заявки',exact=True)).to_be_visible();capture('order-history')
                        page.get_by_role('button',name='Закрыть',exact=True).click()
                        views=[('Обзор','overview','Последние заявки'),('Клиенты','clients','Демо · Алексей'),('Закупки','parts','Разъём питания'),('Прайс-лист','pricing','Заправка картриджа'),('Коммерческая политика','rules','Комплект с бумагой'),('Отчёты','reports','Приём и выдача'),('Организация','settings','Реквизиты организации'),('Сотрудники','users','Закупщик')]
                        for label,filename,loaded in views:
                            open_section(page,label)
                            if label=='Закупки':
                                page.get_by_role('textbox',name='Состояние закупки',exact=True).click();page.get_by_role('option',name='Все',exact=True).click()
                            expect(page.get_by_role('heading',name='Обзор работы' if label=='Обзор' else label,exact=True)).to_be_visible()
                            expect(page.get_by_text(loaded,exact=True).first).to_be_visible();capture(filename)
                        page.locator('.sidebar').get_by_text('Заявки',exact=True).click();expect(page.locator('.ag-root')).to_be_visible()
                        page.get_by_role('button',name='Тема').click();page.get_by_role('menuitem',name='Тёмная').click();expect(page.locator('html')).to_have_attribute('data-mantine-color-scheme','dark');capture('journal-dark')
                        page.get_by_role('button',name='Скрыть меню').click();expect(page.get_by_role('button',name='Показать меню')).to_be_visible();capture('journal-hidden-sidebar')
                        page.reload();expect(page.get_by_role('button',name='Показать меню')).to_be_visible();expect(page.locator('html')).to_have_attribute('data-mantine-color-scheme','dark')
                        page.get_by_role('button',name='Показать меню').click();page.locator('.sidebar').get_by_text('Заявки',exact=True).click()
                        page.set_viewport_size({'width':1280,'height':720});capture('journal-1280')
                    assert not errors,errors
                    browser.close();print('PASS: React desktop, AG Grid, intake, document print, estimate, procurement, scan, buyer mobile and linked client')
            except Exception:
                log.flush();log.seek(0);print(log.read());raise
            finally:
                proc.terminate()
                try:proc.wait(timeout=5)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
if __name__=='__main__':main()
