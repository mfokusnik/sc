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


def open_section(page,label):
    admin={'Организация','Прайс-лист','Коммерческая политика','Сотрудники','Почта','Импорт Excel','Приёмка и хранение','Статусы заявок','Правила и архив','Правила вознаграждения'}
    manager={'Отчёты','Ежедневная отчётность','Расчёты с сотрудниками','Доступ инженеров'}
    if label in admin or label in manager:
        hub='Настройки' if label in admin else 'Управление'
        page.locator('.sidebar').get_by_text(hub,exact=True).click()
        page.locator('.settings-entry').get_by_text(label,exact=True).click()
    else:page.locator('.sidebar').get_by_text(label,exact=True).click()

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
        admin.get_by_role('textbox',name=re.compile('^Название')).fill('Ноутбук Lenovo T480')
        admin.get_by_label('Артикул',exact=True).fill('T480-01')
        admin.get_by_role('dialog',name='Новый товар').get_by_label('Состояние',exact=True).click()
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
            row.get_by_label('Модель картриджа').fill('CE285A,')
            row.get_by_label('Кол-во').fill('2')
            expect(row.get_by_label('Модель картриджа')).to_have_value('CE285A')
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
            drawer.get_by_role('button',name='Следующий приём',exact=True).click()
            expect(drawer.get_by_label('Телефон',exact=True)).to_have_value('')
            expect(drawer.get_by_label('Модель картриджа')).to_have_value('')
            expect(drawer.get_by_text('Сумма уточняется',exact=True)).to_be_visible()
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
            open_section(page,'Организация')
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
            open_section(page,'Организация')
            expect(page.get_by_role('textbox',name=re.compile('Название организации'))).to_have_value('Тестовый сервис приёмки')
            assert not errors,errors
        except Exception:
            capture(page,'organization-failure')
            raise
        finally:
            browser.close()


def check_price_navigation(origin):
    """Regression: revise an agreed quote, navigate both role views and keep the queue."""
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or ('/usr/bin/chromium' if Path('/usr/bin/chromium').exists() else None),args=['--no-sandbox'])
        ctx=browser.new_context(viewport={'width':1440,'height':900})
        page=ctx.new_page();errors=[]
        page.on('pageerror',lambda err:errors.append(str(err)))
        try:
            csrf=login(page,origin,'admin','test-password-123')
            headers={'X-CSRF-Token':csrf}
            def post(path,data):
                r=ctx.request.post(origin+path,headers=headers,data=data)
                assert r.ok,r.text()
                return r.json()
            post('/api/users',{'login':'buyer','name':'Закупщик','password':'test-buyer-123','roles':['buyer']})
            o=post('/api/orders',{'name':'Тестовый клиент','phone':'89000000099','category':'laptop','device':'Ноутбук тестовый','issue':'Матрица'})['order']
            path='/api/orders/'+str(o['id'])
            o=post(path+'/lines',{'version':o['version'],'title':'Замена матрицы','unit_price':100000,'warranty_months':6})
            doc=post(path+'/documents',{'version':o['version'],'kind':'estimate'})
            o=ctx.request.get(origin+path).json()
            o=post(path+'/parts',{'version':o['version'],'title':'Матрица тестовая','estimated':100000,'status':'requested'})
            order_no=str(o['id']).zfill(6)
            page.locator('.sidebar').get_by_text('Закупки',exact=True).click()
            page.get_by_label('Поиск закупок').fill('Матрица тестовая')
            page.get_by_role('button',name='Открыть ремонт №'+order_no).click()
            drawer=page.locator('.drawer-workspace')
            expect(drawer.get_by_role('heading',name='#'+order_no+' · Ноутбук тестовый')).to_be_visible()
            expect(drawer.get_by_role('tab',name='Запчасти (1)')).to_have_attribute('aria-selected','true')
            drawer.get_by_role('button',name='Изменить смету').click()
            drawer.get_by_role('button',name='Изменить позицию: Замена матрицы').click()
            modal=page.get_by_role('dialog',name='Изменить позицию сметы')
            modal.get_by_role('textbox',name=re.compile('Цена за единицу')).fill('2000')
            capture(page,'edit-price-desktop')
            modal.get_by_role('button',name='Сохранить цену').click()
            expect(modal).to_have_count(0)
            revised=ctx.request.get(origin+path).json()
            assert revised['total']==200000 and revised['lines'][0]['warranty_months']==6
            assert ctx.request.get(origin+'/api/documents/'+str(doc['id'])).json()['snapshot']['total']==100000
            page.locator('.drawer-tools').get_by_role('button',name='Закрыть').click()
            expect(page.get_by_label('Поиск закупок')).to_have_value('Матрица тестовая')
            page.get_by_role('button',name='Согласовать',exact=True).click()
            editor=page.get_by_role('dialog',name='Матрица тестовая')
            editor.get_by_role('textbox',name=re.compile('Плановая стоимость')).fill('2000')
            capture(page,'purchase-plan-desktop')
            editor.get_by_role('button',name='Сохранить',exact=True).click()
            expect(editor).to_have_count(0)
            purchase=ctx.request.get(origin+'/api/parts').json()[0]
            assert purchase['status']=='approved' and purchase['estimated']==200000
            # Buyer must open a linked repair context without customer data.
            mobile=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,device_scale_factor=1)
            buyer=mobile.new_page();buyer.on('pageerror',lambda err:errors.append(str(err)))
            login(buyer,origin,'buyer','test-buyer-123')
            buyer.get_by_role('button',name='Открыть ремонт №'+order_no).click()
            expect(buyer.locator('.drawer-workspace').get_by_role('heading',name='#'+order_no+' · Ноутбук тестовый')).to_be_visible()
            expect(buyer.get_by_text('Тестовый клиент',exact=True)).to_have_count(0)
            assert mobile.request.get(origin+path).status==403
            fits(buyer);capture(buyer,'buyer-repair-mobile')
            buyer.locator('.drawer-tools').get_by_role('button',name='Закрыть').click()
            expect(buyer.get_by_role('heading',name='Закупки',exact=True)).to_be_visible()
            # Same administrator on a narrow screen: edit an actual repair, not a mock.
            page.set_viewport_size({'width':390,'height':844})
            page.get_by_role('button',name='Открыть ремонт №'+order_no).click()
            drawer.get_by_role('button',name='Изменить смету').click()
            expect(drawer.get_by_role('button',name='Изменить',exact=True)).to_be_visible()
            fits(page);capture(page,'estimate-mobile-cards')
            drawer.get_by_role('button',name='Изменить',exact=True).click()
            expect(page.get_by_role('dialog',name='Изменить позицию сметы')).to_be_visible()
            capture(page,'edit-price-mobile')
            assert not errors,errors
        except Exception:
            capture(page,'price-navigation-failure')
            raise
        finally:
            browser.close()


def check_import_analytics(origin):
    from io import BytesIO
    from datetime import date,timedelta,datetime,timezone
    from zoneinfo import ZoneInfo
    from openpyxl import Workbook
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or ('/usr/bin/chromium' if Path('/usr/bin/chromium').exists() else None),args=['--no-sandbox'])
        ctx=browser.new_context(viewport={'width':1440,'height':900});page=ctx.new_page();errors=[]
        page.on('pageerror',lambda err:errors.append(str(err)))
        try:
            login(page,origin,'admin','test-password-123')
            book=Workbook();ws=book.active;ws.title='Архив'
            ws.append(['Номер заявки','ФИО','Телефон','Модель','Статус','Дата приёма','Дата выдачи','Сумма','Дата оплаты'])
            today=datetime.now(timezone.utc).astimezone(ZoneInfo('Asia/Novosibirsk')).date()
            day=(today-timedelta(days=3)).isoformat();end=(today-timedelta(days=1)).isoformat()
            ws.append(['LEG-001','Тестовый клиент','89000000123','Ноутбук','Выдано',day,end,2000,end])
            b=BytesIO();book.save(b);book.close()
            open_section(page,'Импорт Excel')
            page.get_by_role('textbox',name=re.compile('Источник базы')).fill('Тестовая CRM')
            page.locator('input[type=file]').set_input_files({'name':'old.xlsx','mimeType':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet','buffer':b.getvalue()})
            page.get_by_role('button',name='Продолжить',exact=True).click()
            expect(page.get_by_role('heading',name='Соответствие полей')).to_be_visible()
            capture(page,'import-mapping')
            page.get_by_role('button',name='Проверить данные').click()
            expect(page.get_by_role('button',name='Импортировать 1')).to_be_enabled()
            capture(page,'import-preview')
            page.get_by_role('button',name='Импортировать 1').click()
            page.get_by_role('dialog',name='Подтвердите действие').get_by_role('button',name='Подтвердить',exact=True).click()
            expect(page.get_by_role('heading',name='Импорт завершён')).to_be_visible()
            open_section(page,'Отчёты')
            expect(page.get_by_role('heading',name='Приём и выдача')).to_be_visible()
            expect(page.locator('.analytics-metric').first).to_contain_text('1')
            capture(page,'analytics-desktop')
            page.get_by_role('tab',name='Спрос').click()
            expect(page.get_by_role('heading',name='Популярные модели')).to_be_visible()
            expect(page.get_by_role('cell',name='Ноутбук',exact=True)).to_be_visible()
            page.set_viewport_size({'width':390,'height':844})
            page.get_by_role('tab',name='Динамика').click()
            fits(page);capture(page,'analytics-mobile')
            assert not errors,errors
        except Exception:
            capture(page,'import-analytics-failure');raise
        finally:browser.close()


def check_repeat_visit(page,origin,order):
    """Exercise the handoff from history to a refill on a narrow screen."""
    page.goto(origin)
    page.get_by_role('button',name='Меню',exact=True).click()
    page.locator('.sidebar').get_by_text('Клиенты',exact=True).click()
    page.get_by_label('Поиск клиентов').fill(order['client']['name'])
    page.locator('button.directory-row').filter(has_text=order['client']['name']).click()
    dialog=page.locator('.drawer-workspace')
    lookup=dialog.get_by_label('Поиск в истории клиента')
    lookup.fill(order['device'])
    result=dialog.locator('.directory-row').filter(has_text=order['device'])
    expect(result).to_have_count(1)
    result.click()
    page.get_by_role('button',name='К предыдущей записи').click()
    expect(lookup).to_have_value(order['device'])
    dialog.get_by_role('button',name='Принять картриджи').click()
    expect(dialog.get_by_label('Клиент',exact=True)).to_have_value(order['client']['name'])
    expect(dialog.get_by_label('Телефон',exact=True)).to_have_value(order['client']['phone'])
    fits(page)


def check_client_knowledge(origin):
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or ('/usr/bin/chromium' if Path('/usr/bin/chromium').exists() else None),args=['--no-sandbox'])
        ctx=browser.new_context(viewport={'width':1440,'height':900});page=ctx.new_page();errors=[]
        page.on('pageerror',lambda err:errors.append(str(err)))
        try:
            page.goto(origin)
            page.get_by_label('Логин').fill('admin')
            page.get_by_role('button',name='Помощь со входом',exact=True).click()
            login_help=page.get_by_role('dialog',name='Помощь со входом')
            expect(login_help.get_by_role('heading',name='Не получается войти или забыли пароль')).to_be_visible()
            expect(login_help.get_by_text('Все темы',exact=True)).to_have_count(0)
            login_help.get_by_role('button',name='Вернуться ко входу').click()
            expect(page.get_by_label('Логин')).to_have_value('admin')
            page.locator('input[autocomplete=current-password]').fill('test-password-123')
            page.get_by_role('button',name='Войти',exact=True).click()
            expect(page.locator('.main-surface')).to_be_visible()
            csrf=ctx.request.get(origin+'/api/me').json()['csrf']
            def call(path,data):
                r=ctx.request.post(origin+path,headers={'X-CSRF-Token':csrf},data=data)
                assert r.ok,r.text
                return r.json()
            existing=call('/api/orders',{'name':'Иван Петров','phone':'89001234567','category':'laptop','device':'ThinkPad T480','issue':'Не включается'})['order']
            page.locator('.sidebar').get_by_text('Заявки',exact=True).click()
            page.get_by_role('button',name='Новая заявка',exact=True).click()
            drawer=page.locator('.drawer-workspace')
            drawer.get_by_label('Телефон',exact=True).fill('+79001234567')
            expect(drawer.get_by_label('Клиент',exact=True)).to_have_value('Иван Петров')
            capture(page,'client-autofill-desktop')
            drawer.get_by_label('Телефон',exact=True).fill('89007654321')
            expect(drawer.get_by_label('Клиент',exact=True)).to_have_value('')
            drawer.get_by_role('button',name='Ноутбук',exact=True).click()
            drawer.get_by_role('textbox',name='Модель / описание',exact=True).fill('ThinkPad T480')
            drawer.get_by_label('Неисправность со слов клиента',exact=True).fill('Не включается')
            drawer.get_by_role('button',name='Диагностика и похожие ремонты').click()
            modal=page.get_by_role('dialog',name='Диагностика и похожие ремонты')
            expect(modal.get_by_text('Нет питания / нет запуска',exact=True)).to_be_visible()
            capture(page,'diagnostic-reference')
            modal.get_by_role('button',name='Закрыть справочник',exact=True).click()
            # Open context help while intake contains unsaved data; closing help must not reset it.
            # Documentation must remain available even when API requests are impossible.
            # Test direct routing of an actual server error in the current editor.
            page.evaluate("window.dispatchEvent(new CustomEvent('sc:error-help',{detail:'save-error'}))")
            error_help=page.get_by_role('dialog',name='Помощь по ошибке')
            expect(error_help.locator('.guide-article h2')).to_have_text('Не сохраняется заявка или изменения')
            error_help.get_by_role('button',name='Закрыть помощь').click()
            expect(drawer.get_by_role('textbox',name='Модель / описание',exact=True)).to_have_value('ThinkPad T480')
            page.route('**/api/guide',lambda route:route.abort())
            page.locator('.drawer-tools').get_by_role('button',name='Помощь по заявке').click()
            help_dialog=page.get_by_role('dialog',name='Помощь по текущему разделу')
            expect(help_dialog.get_by_role('heading',name='Помощь в текущем разделе')).to_be_visible()
            help_dialog.get_by_role('textbox',name='Поиск по руководству').fill('не сохраняется заявка')
            first=help_dialog.locator('.guide-result').first
            expect(first.get_by_role('heading')).to_have_text('Не сохраняется заявка или изменения')
            first.click()
            expect(help_dialog.locator('.guide-article h2')).to_have_text('Не сохраняется заявка или изменения')
            expect(help_dialog.get_by_text('Продолжить с моими изменениями',exact=True).first).to_be_visible()
            capture(page,'guide-context-desktop')
            help_dialog.get_by_role('button',name='Закрыть помощь').click()
            expect(drawer.get_by_role('textbox',name='Модель / описание',exact=True)).to_have_value('ThinkPad T480')
            expect(drawer.get_by_label('Неисправность со слов клиента',exact=True)).to_have_value('Не включается')
            page.locator('.drawer-tools').get_by_role('button',name='Закрыть').click()
            page.get_by_role('dialog',name='Несохранённые изменения').get_by_role('button',name='Не сохранять',exact=True).click()
            page.get_by_role('button',name='Профиль').click()
            page.get_by_role('menuitem',name='Руководство сотрудника').click()
            expect(page.get_by_role('heading',name='Руководство сотрудника',exact=True)).to_be_visible()
            page.get_by_role('textbox',name='Поиск по руководству').fill('гаранти')
            expect(page.get_by_role('heading',name='Повторное обращение по гарантии')).to_be_visible()
            page.locator('.guide-result').filter(has_text='Повторное обращение по гарантии').click()
            expect(page.locator('.guide-article h2')).to_have_text('Повторное обращение по гарантии')
            expect(page.locator('.guide-demo')).to_be_visible()
            expect(page.get_by_role('button',name='Открыть: Заявки')).to_be_visible()
            assert len(ctx.pages)==1
            capture(page,'guide-desktop')
            page.set_viewport_size({'width':390,'height':844})
            expect(page.get_by_role('button',name='Оглавление',exact=True)).to_be_visible()
            page.wait_for_function("document.documentElement.scrollWidth <= window.innerWidth + 1",timeout=2000)
            assert page.get_by_role('button',name='Профиль',exact=True).bounding_box()['x'] + page.get_by_role('button',name='Профиль',exact=True).bounding_box()['width'] <= 391
            fits(page)
            page.get_by_role('button',name='Оглавление',exact=True).click()
            expect(page.get_by_role('navigation',name='Темы документации')).to_be_visible()
            page.locator('.guide-nav').get_by_role('button',name='Приём техники',exact=True).click()
            expect(page.locator('.guide-article h2')).to_have_text('Приём техники')
            expect(page.locator('.guide-demo')).to_be_visible()
            fits(page);capture(page,'guide-mobile')
            page.get_by_role('button',name='Тема',exact=True).click()
            page.get_by_role('menuitem',name='Тёмная',exact=True).click()
            expect(page.locator('html')).to_have_attribute('data-mantine-color-scheme','dark')
            fits(page);capture(page,'guide-mobile-dark')
            page.locator('.mobile-dock').get_by_role('button',name='Приём картриджей').click()
            drawer.get_by_label('Телефон',exact=True).fill('89001234567')
            expect(drawer.get_by_label('Клиент',exact=True)).to_have_value('Иван Петров')
            fits(page);capture(page,'client-autofill-refill-mobile')
            page.locator('.drawer-tools').get_by_role('button',name='Помощь по заявке').click()
            help_dialog=page.get_by_role('dialog',name='Помощь по текущему разделу')
            help_dialog.get_by_role('textbox',name='Поиск по руководству').fill('нет тарифа')
            expect(help_dialog.locator('.guide-result').first.get_by_role('heading')).to_have_text('Приём на заправку')
            help_dialog.locator('.guide-result').first.click()
            fits(page);capture(page,'guide-context-mobile')
            help_dialog.get_by_role('button',name='Закрыть помощь').click()
            expect(drawer.get_by_label('Клиент',exact=True)).to_have_value('Иван Петров')
            check_repeat_visit(page,origin,existing)
            assert not errors,errors
        except Exception:
            capture(page,'client-knowledge-failure');raise
        finally:browser.close()


def check_collaboration_sales(origin):
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or ('/usr/bin/chromium' if Path('/usr/bin/chromium').exists() else None),args=['--no-sandbox'])
        admin_ctx=browser.new_context(viewport={'width':1440,'height':900})
        admin=admin_ctx.new_page();csrf=login(admin,origin,'admin','test-password-123')
        def call(path,data,method='POST'):
            r=admin_ctx.request.fetch(origin+path,method=method,headers={'X-CSRF-Token':csrf},data=data)
            assert r.ok,r.text();return r.json()
        for role in ('engineer','buyer'):
            call('/api/users',{'login':role,'name':role,'password':'test-password-123','roles':[role]})
        o=call('/api/orders',{'name':'Покупатель','phone':'89001234567','category':'laptop','device':'ThinkPad','issue':'HDD'})
        o=o['order'];path='/api/orders/'+str(o['id'])
        eng_id=next(x['id'] for x in admin_ctx.request.get(origin+'/api/assignees').json() if x['name']=='engineer')
        o=call(path,{'version':o['version'],'assignee_id':eng_id},'PATCH')
        o=call(path+'/parts',{'version':o['version'],'title':'HDD 500 GB','estimated':100000,'status':'requested'})
        part=o['parts'][0];call('/api/parts/'+str(part['id']),{'version':part['version'],'status':'approved'},'PATCH')
        call('/api/showcase',{'title':'Ноутбук T480','condition':'used','price':2500000,'quantity':1})
        ectx=browser.new_context(viewport={'width':1440,'height':900});eng=ectx.new_page()
        bctx=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,device_scale_factor=1);buyer=bctx.new_page()
        errors=[]
        for page in (eng,buyer):page.on('pageerror',lambda err:errors.append(str(err)))
        try:
            login(eng,origin,'engineer','test-password-123')
            login(buyer,origin,'buyer','test-password-123')
            buyer.get_by_role('button',name='Открыть закупку',exact=True).click()
            buyer.get_by_role('button',name='Предложить аналог',exact=True).click()
            buyer.get_by_label('Название аналога').fill('SSD 500 GB')
            buyer.get_by_label('Цена закупки, ₽').fill('1500')
            buyer.get_by_label('Отличия, совместимость, срок').fill('SATA, в наличии')
            buyer.get_by_role('button',name='Отправить инженеру').click()
            expect(buyer.get_by_text('Ожидает решения по аналогу',exact=True).last).to_be_visible()
            capture(buyer,'alternative-buyer-mobile')
            eng.get_by_role('button',name=re.compile('^Уведомления')).click()
            eng.get_by_role('button',name=re.compile('Согласовать аналог: SSD')).click()
            drawer=eng.locator('.drawer-workspace')
            expect(drawer.get_by_text('Аналог: SSD 500 GB',exact=True)).to_be_visible()
            drawer.get_by_label('Комментарий к решению').fill('Согласовано с клиентом')
            drawer.get_by_role('button',name='Согласовать аналог',exact=True).click()
            expect(buyer.get_by_text('Согласован',exact=True).last).to_be_visible(timeout=10000)
            capture(eng,'alternative-engineer')
            # A modern internal discussion must coexist with procurement and the order.
            call('/api/prices',{'category':'laptop','title':'Чистка тестовая','price':123000,'line_kind':'labor'})
            drawer.get_by_role('tab',name='Обсуждение',exact=True).click()
            editor=drawer.get_by_role('textbox',name='Текст комментария')
            editor.fill('**Проверка** ~~старое~~')
            drawer.get_by_role('button',name='Упомянуть сотрудника',exact=True).click()
            admin_name=admin_ctx.request.get(origin+'/api/me').json()['user']['name']
            staff_choice=drawer.locator('.discussion-choice').filter(has_text='@'+admin_name).first
            expect(staff_choice).to_be_visible()
            staff_choice.click()
            drawer.get_by_role('button',name='Указать услугу',exact=True).click()
            editor.press_sequentially('Чистка тестовая')
            expect(drawer.locator('.discussion-choice').filter(has_text='#Чистка тестовая').first).to_be_visible()
            drawer.locator('.discussion-choice').filter(has_text='#Чистка тестовая').first.click()
            # A real small PNG selected from the file input.
            from io import BytesIO
            from PIL import Image
            image=BytesIO();Image.new('RGB',(16,16),'white').save(image,'PNG');pixel=image.getvalue()
            drawer.locator('.discussion-composer input[type=file]').first.set_input_files({'name':'test.png','mimeType':'image/png','buffer':pixel})
            expect(drawer.locator('.discussion-preview img')).to_be_visible()
            drawer.get_by_role('button',name='Отправить',exact=True).click()
            message=drawer.locator('.discussion-comment').first
            expect(message.locator('strong')).to_have_text('Проверка')
            expect(message.locator('del')).to_have_text('старое')
            expect(message.get_by_role('link',name=re.compile('Открыть фотографию'))).to_be_visible()
            message.get_by_role('button',name='Услуга: Чистка тестовая').click()
            expect(eng.get_by_text('Цена на момент добавления ссылки. Смета не изменена.',exact=True)).to_be_visible()
            message.get_by_role('button',name='Услуга: Чистка тестовая').click()
            message.get_by_role('button',name='Ответить',exact=True).click()
            editor.fill('Ответ на проверку')
            drawer.get_by_role('button',name='Отправить',exact=True).click()
            expect(drawer.locator('.discussion-comment').first.locator('.discussion-quote')).to_be_visible()
            admin.get_by_role('button',name=re.compile('^Уведомления')).click()
            admin.get_by_role('button',name=re.compile('Вас упомянули в обсуждении заявки')).first.click(timeout=35000)
            expect(admin.locator('.drawer-workspace').get_by_role('tab',name='Обсуждение',exact=True)).to_have_attribute('aria-selected','true')
            expect(admin.locator('.discussion-comment').filter(has_text='Проверка').first).to_be_visible()
            # Reactions, full-size photos and search are usable from the same thread.
            latest=drawer.locator('.discussion-comment').first
            latest.get_by_role('button',name='Принято',exact=True).click()
            expect(latest.get_by_role('button',name='Принято',exact=True)).to_have_attribute('aria-pressed','true')
            drawer.get_by_role('textbox',name='Поиск по обсуждению').fill('Ответ на проверку')
            expect(drawer.locator('.discussion-comment')).to_have_count(1)
            drawer.get_by_role('textbox',name='Поиск по обсуждению').fill('')
            expect(drawer.locator('.discussion-comment')).to_have_count(2)
            drawer.get_by_role('link',name=re.compile('Открыть фотографию')).first.click()
            expect(eng.get_by_role('dialog',name='Фото 1 из 1')).to_be_visible()
            eng.keyboard.press('Escape')
            expect(eng.get_by_role('dialog',name='Фото 1 из 1')).to_have_count(0)
            expect(drawer.get_by_role('tab',name='Обсуждение',exact=True)).to_have_attribute('aria-selected','true')
            expect(editor).to_be_enabled()
            # Stored draft survives a full browser navigation and is removed after sending.
            editor.fill('Незавершённая передача смены')
            try:
                expect(drawer.get_by_text('Черновик сохранён на этом устройстве',exact=True)).to_be_visible()
            except AssertionError:
                capture(eng,'discussion-draft-failure')
                print('Discussion state:',drawer.locator('.discussion-composer').all_text_contents(),flush=True)
                print('Browser errors:',errors,flush=True)
                raise
            eng.goto(origin+'/?order='+str(o['id']))
            drawer.get_by_role('tab',name='Обсуждение',exact=True).click()
            expect(editor).to_have_value('Незавершённая передача смены')
            drawer.get_by_role('button',name='Отправить',exact=True).click()
            expect(drawer.locator('.discussion-comment').first).to_contain_text('Незавершённая передача смены')
            # The buyer can talk in the scoped purchase thread, not the repair thread.
            buyer.get_by_role('button',name='Обсуждение закупки',exact=True).click()
            purchase=buyer.get_by_role('dialog',name='Обсуждение закупки')
            purchase.get_by_role('textbox',name='Текст комментария').fill('Проверить совместимость разъёма')
            purchase.get_by_role('button',name='Отправить',exact=True).click()
            expect(purchase.locator('.discussion-comment').first).to_contain_text('Проверить совместимость разъёма')
            drawer.get_by_role('tab',name=re.compile('^Запчасти')).click()
            drawer.get_by_role('button',name='Обсуждение закупки',exact=True).click()
            engineer_purchase=eng.get_by_role('dialog',name='Обсуждение закупки')
            expect(engineer_purchase.locator('.discussion-comment').first).to_contain_text('Проверить совместимость разъёма')
            engineer_purchase.get_by_role('textbox',name='Текст комментария').fill('Разъём подходит')
            engineer_purchase.get_by_role('button',name='Отправить',exact=True).click()
            expect(purchase.locator('.discussion-comment').first).to_contain_text('Разъём подходит',timeout=20000)
            eng.keyboard.press('Escape')
            expect(engineer_purchase).to_have_count(0)
            expect(drawer.get_by_role('tab',name=re.compile('^Запчасти'))).to_have_attribute('aria-selected','true')
            drawer.get_by_role('tab',name='Обсуждение',exact=True).click()
            capture(eng,'discussion-desktop')
            eng.set_viewport_size({'width':390,'height':844})
            fits(eng);capture(eng,'discussion-mobile')
            eng.set_viewport_size({'width':1440,'height':900})
            eng.locator('.drawer-tools').get_by_role('button',name='Закрыть').click()
            eng.locator('.sidebar').get_by_text('Витрина',exact=True).click()
            eng.get_by_role('button',name='Ноутбук T480').click()
            eng.get_by_role('button',name='Продать',exact=True).click()
            sale=eng.get_by_role('dialog',name='Продажа товара')
            sale.get_by_label('Телефон',exact=True).fill('89001234567')
            expect(sale.get_by_label('Клиент',exact=True)).to_have_value('Покупатель')
            sale.get_by_label('Серийный номер / IMEI').fill('SN-123')
            sale.get_by_label('Гарантия',exact=True).click()
            eng.get_by_role('option',name='6 мес.',exact=True).click()
            sale.get_by_label('Клиент оплатил товар').check()
            capture(eng,'sale-editor')
            sale.get_by_role('button',name='Оформить продажу').click()
            expect(eng.get_by_role('dialog',name='Продажа оформлена')).to_be_visible()
            href=eng.get_by_role('link',name='Печать документа').get_attribute('href')
            response=ectx.request.get(origin+href);assert response.ok and 'SN-123' in response.text()
            capture(eng,'sale-document')
            assert not errors,errors
        except Exception:
            capture(eng,'collaboration-failure-engineer');capture(buyer,'collaboration-failure-buyer');raise
        finally:browser.close()


def check_wages(origin):
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or ('/usr/bin/chromium' if Path('/usr/bin/chromium').exists() else None),args=['--no-sandbox'])
        ctx=browser.new_context(viewport={'width':1440,'height':900});admin=ctx.new_page()
        csrf=login(admin,origin,'admin','test-password-123')
        def call(path,data,method='POST'):
            r=ctx.request.fetch(origin+path,method=method,headers={'X-CSRF-Token':csrf},data=data)
            assert r.ok,r.text();return r.json()
        employee=call('/api/users',{'login':'engineer','name':'Инженер испытаний','password':'test-password-123','roles':['engineer']})
        uid=employee['id']
        open_section(admin,'Расчёты с сотрудниками')
        admin.get_by_role('button',name='Инженер испытаний',exact=True).click()
        panel=admin.get_by_role('dialog',name='Расчёты с сотрудником')
        panel.get_by_label('Процент от работы').fill('50')
        panel.get_by_role('button',name='Сохранить ставку').click()
        expect(panel.get_by_role('heading',name='50%')).to_be_visible()
        o=call('/api/orders',{'name':'Клиент','phone':'89001234567','category':'laptop','device':'Ноутбук','issue':'Матрица'})['order']
        path='/api/orders/'+str(o['id'])
        o=call(path,{'version':o['version'],'status':'diagnostics','assignee_id':uid},'PATCH')
        for kind,title,amount in [('labor','Работа',200000),('part','Матрица',400000)]:
            o=call(path+'/lines',{'version':o['version'],'title':title,'unit_price':amount,'line_kind':kind})
        for status in ('ready','issued'):
            o=call(path,{'version':o['version'],'status':status},'PATCH')
        call(path+'/payment',{'version':o['version'],'paid':True},'PATCH')
        mobile=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,device_scale_factor=1)
        eng=mobile.new_page();errors=[]
        admin.on('pageerror',lambda err:errors.append(str(err)))
        eng.on('pageerror',lambda err:errors.append(str(err)))
        try:
            login(eng,origin,'engineer','test-password-123')
            eng.get_by_role('button',name='Меню',exact=True).click()
            eng.locator('.sidebar').get_by_text('Мои начисления',exact=True).click()
            expect(eng.get_by_role('heading',name='Мои начисления',exact=True)).to_be_visible()
            expect(eng.get_by_text('1\xa0000,00\xa0₽',exact=True).first).to_be_visible()
            capture(eng,'my-wages-mobile')
            eng.get_by_role('button',name='Запросить выплату / аванс',exact=True).click()
            eng.get_by_role('dialog',name='Запросить выплату / аванс').get_by_label('Сумма, ₽',exact=True).fill('400')
            eng.get_by_role('button',name='Отправить запрос').click()
            expect(eng.get_by_role('dialog',name='Запросить выплату / аванс')).to_have_count(0)
            expect(panel.get_by_role('button',name='Согласовать',exact=True)).to_be_visible(timeout=20000)
            panel.get_by_role('button',name='Согласовать',exact=True).click()
            approval=admin.get_by_role('dialog',name='Согласовать выплату')
            approval.get_by_role('button',name='Согласовать',exact=True).click()
            expect(approval).to_have_count(0)
            panel.get_by_role('button',name='Выдать деньги',exact=True).click()
            pay=admin.get_by_role('dialog',name='Выдать деньги')
            pay.get_by_label('Деньги фактически выданы').check()
            pay.get_by_role('button',name='Зафиксировать выплату').click()
            expect(pay).to_have_count(0)
            expect(eng.get_by_text('600,00\xa0₽',exact=True).first).to_be_visible(timeout=20000)
            capture(admin,'staff-wages-desktop')
            capture(eng,'wages-after-payout')
            panel.get_by_role('button',name='Close').click() if panel.get_by_role('button',name='Close',exact=True).count() else panel.locator('.mantine-Drawer-close').click()
            open_section(admin,'Ежедневная отчётность')
            expect(admin.get_by_role('heading',name='Ежедневная отчётность')).to_be_visible()
            capture(admin,'daily-report')
            assert not errors,errors
        except Exception:
            capture(admin,'wages-failure-admin');capture(eng,'wages-failure-engineer');raise
        finally:browser.close()


def check_intake_settings(origin):
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or ('/usr/bin/chromium' if Path('/usr/bin/chromium').exists() else None),args=['--no-sandbox'])
        desktop=browser.new_context(viewport={'width':1440,'height':900})
        admin=desktop.new_page()
        csrf=login(admin,origin,'admin','test-password-123')
        errors=[]
        admin.on('pageerror',lambda err:errors.append(str(err)))
        def call(path,data):
            r=desktop.request.post(origin+path,headers={'X-CSRF-Token':csrf},data=data)
            assert r.ok,r.text();return r.json()
        call('/api/users',{'login':'engineer','name':'Инженер','password':'test-engineer-123','roles':['engineer']})
        call('/api/prices',{'category':'phone','title':'Диагностика телефона','price':20000,'line_kind':'labor','wage_mode':'percent','wage_value':40})
        mobile=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,device_scale_factor=1)
        eng=mobile.new_page()
        eng.on('pageerror',lambda err:errors.append(str(err)))
        try:
            open_section(admin,'Приёмка и хранение')
            expect(admin.get_by_role('heading',name='Приёмка и хранение',exact=True)).to_be_visible()
            admin.get_by_role('textbox',name='Категория',exact=True).click()
            admin.get_by_role('option',name='Телефон',exact=True).click()
            admin.get_by_role('textbox',name='Тариф диагностики',exact=True).click()
            admin.get_by_role('option',name=re.compile('Диагностика телефона')).click()
            admin.get_by_role('button',name='Добавить поле',exact=True).click()
            admin.get_by_label('Название поля').fill('Цвет корпуса')
            admin.get_by_label('Обязательно при приёме').check()
            admin.get_by_role('button',name='Добавить место',exact=True).click()
            admin.get_by_label('Место хранения',exact=True).fill('Стеллаж 2 / B3')
            admin.get_by_role('button',name='Сохранить настройки',exact=True).click()
            # Wait for saved configuration, not merely a button click.
            for _ in range(50):
                r=desktop.request.get(origin+'/api/intake-settings').json()
                if r['categories'].get('phone',{}).get('fields'):break
                admin.wait_for_timeout(100)
            else:raise AssertionError('Settings were not saved')
            capture(admin,'intake-policy-desktop')
            login(eng,origin,'engineer','test-engineer-123')
            eng.locator('.mobile-dock').get_by_role('button',name='Приём техники').click()
            drawer=eng.locator('.drawer-workspace')
            drawer.get_by_label('Телефон',exact=True).fill('89001234567')
            drawer.get_by_label('Клиент',exact=True).fill('Иван')
            drawer.get_by_role('button',name='Телефон',exact=True).click()
            drawer.get_by_role('textbox',name='Модель / описание',exact=True).fill('Смартфон')
            drawer.get_by_label('Неисправность со слов клиента',exact=True).fill('Нет питания')
            drawer.get_by_label('Цвет корпуса').fill('Чёрный')
            expect(drawer.get_by_label('Диагностика, ₽')).to_have_value('200')
            drawer.get_by_role('textbox',name='Место хранения',exact=True).click()
            eng.get_by_role('option',name='Стеллаж 2 / B3',exact=True).click()
            fits(eng);capture(eng,'configured-intake-mobile')
            drawer.get_by_role('button',name='Принять',exact=True).click()
            expect(drawer.get_by_role('button',name='Открыть заявку',exact=True)).to_be_visible()
            drawer.get_by_role('button',name='Открыть заявку',exact=True).click()
            expect(drawer.get_by_text('Цвет корпуса: Чёрный',exact=True)).to_be_visible()
            expect(drawer.get_by_role('textbox',name='Место хранения',exact=True)).to_have_value('Стеллаж 2 / B3')
            drawer.get_by_role('button',name=re.compile('^Добавить диагностику')).click()
            expect(drawer.get_by_role('tab',name='Смета (1)',exact=True)).to_be_visible()
            capture(eng,'configured-order-mobile')
            assert not errors,errors
        except Exception:
            capture(admin,'intake-policy-failure');capture(eng,'intake-mobile-failure');raise
        finally:browser.close()


def check_archive_dialog(origin):
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or ('/usr/bin/chromium' if Path('/usr/bin/chromium').exists() else None),args=['--no-sandbox'])
        ctx=browser.new_context(viewport={'width':1440,'height':900});page=ctx.new_page()
        csrf=login(page,origin,'admin','test-password-123')
        def call(path,data):
            r=ctx.request.post(origin+path,headers={'X-CSRF-Token':csrf},data=data);assert r.ok,r.text();return r.json()
        call('/api/users',{'login':'engineer','name':'Инженер','password':'test-engineer-123','roles':['engineer']})
        oid=call('/api/orders',{'name':'Клиент','phone':'89001234567','category':'pc','device':'Архивный ПК','issue':'Не работает'})['order']['id']
        page.locator('.sidebar').get_by_text('Заявки',exact=True).click()
        page.locator('.ag-root').get_by_text('Архивный ПК',exact=True).click()
        drawer=page.locator('.drawer-workspace')
        drawer.get_by_role('button',name='В архив',exact=True).click()
        modal=page.get_by_role('dialog',name='Перенести в архив')
        expect(modal.get_by_role('button',name='В архив',exact=True)).to_be_disabled()
        modal.get_by_label('Основание').fill('Тестовое основание')
        capture(page,'archive-confirm-desktop')
        modal.get_by_role('button',name='Отмена',exact=True).click()
        expect(modal).to_have_count(0)
        assert not ctx.request.get(origin+'/api/orders/'+str(oid)).json()['archived']
        drawer.get_by_role('button',name='В архив',exact=True).click()
        modal.get_by_label('Основание').fill('Дубликат заявки')
        modal.get_by_role('button',name='В архив',exact=True).click()
        expect(drawer.get_by_role('button',name='Вернуть из архива',exact=True)).to_be_visible()
        expect(drawer.get_by_text('Дубликат заявки',exact=True)).to_be_visible()
        drawer.get_by_role('tab',name='История',exact=True).click()
        expect(drawer.get_by_text('Основание: Дубликат заявки',exact=True)).to_be_visible()
        drawer.get_by_role('button',name='Вернуть из архива',exact=True).click()
        modal=page.get_by_role('dialog',name='Вернуть из архива')
        modal.get_by_label('Основание').fill('Техника находится в сервисе')
        modal.get_by_role('button',name='Вернуть заявку',exact=True).click()
        expect(drawer.get_by_role('button',name='В архив',exact=True)).to_be_visible()
        expect(drawer.get_by_text('Основание: Техника находится в сервисе',exact=True)).to_be_visible()
        mobile=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,device_scale_factor=1)
        eng=mobile.new_page()
        login(eng,origin,'engineer','test-engineer-123')
        eng.get_by_role('button',name='Меню',exact=True).click()
        eng.locator('.sidebar').get_by_text('Заявки',exact=True).click()
        eng.get_by_text('Архивный ПК',exact=True).filter(visible=True).first.click()
        expect(eng.locator('.drawer-workspace').get_by_role('button',name='В архив',exact=True)).to_have_count(0)
        fits(eng)
        browser.close()


def check_intake_suggestions(origin):
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or ('/usr/bin/chromium' if Path('/usr/bin/chromium').exists() else None),args=['--no-sandbox'])
        for mobile in (False,True):
            ctx=browser.new_context(viewport={'width':390,'height':844} if mobile else {'width':1440,'height':900},is_mobile=mobile,has_touch=mobile,device_scale_factor=1)
            page=ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            csrf=login(page,origin,'admin','test-password-123')
            if not mobile:
                for device,serial in [('Ноутбук Lenovo ThinkPad T480','SER-123'),('Ноутбук Lenovo ThinkPad T480','SER-123'),('Lenovo R61','SER-456')]:
                    r=ctx.request.post(origin+'/api/orders',headers={'X-CSRF-Token':csrf},data={'name':'Тестовый клиент','phone':'89001234567','category':'laptop','device':device,'issue':'Не включается','attributes':{'serial_number':serial}})
                    assert r.ok,r.text()
            try:
                if mobile:page.locator('.mobile-dock').get_by_role('button',name='Приём техники').click()
                else:page.locator('.sidebar').get_by_role('button',name='Приём техники',exact=True).click()
                drawer=page.locator('.drawer-workspace')
                drawer.get_by_role('button',name='Ноутбук',exact=True).click()
                model=drawer.locator('input[aria-label="Модель / описание"]')
                model.fill('lenovo t480')
                opt=page.get_by_role('option',name=re.compile('Ноутбук Lenovo ThinkPad T480'))
                expect(opt).to_be_visible()
                fits(page);capture(page,'intake-models-'+('mobile' if mobile else 'desktop'))
                model.press('ArrowDown');model.press('Enter')
                expect(model).to_have_value('Ноутбук Lenovo ThinkPad T480')
                expect(drawer.get_by_label('Серийный номер / IMEI')).to_have_value('')
                drawer.get_by_role('button',name='Не включается',exact=True).click()
                expect(drawer.get_by_label('Неисправность со слов клиента',exact=True)).to_have_value('Не включается')
                drawer.get_by_role('button',name='Добавить фразу',exact=True).click()
                page.locator('.quick-phrase-menu').get_by_role('button',name='Не заряжается',exact=True).click()
                expect(drawer.get_by_label('Неисправность со слов клиента',exact=True)).to_have_value('Не включается; Не заряжается')
                model.fill('Уникальная новая модель')
                drawer.get_by_label('Неисправность со слов клиента',exact=True).click()
                expect(model).to_have_value('Уникальная новая модель')
                model.fill('')
                drawer.get_by_label('Телефон',exact=True).fill('89001234567')
                expect(drawer.get_by_label('Клиент',exact=True)).to_have_value('Тестовый клиент')
                drawer.get_by_role('button',name=re.compile('Lenovo R61')).click()
                expect(model).to_have_value('Lenovo R61')
                expect(drawer.get_by_label('Серийный номер / IMEI')).to_have_value('SER-456')
                fits(page);capture(page,'intake-repeated-device-'+('mobile' if mobile else 'desktop'))
                assert not errors,errors
            except Exception:
                capture(page,'intake-suggestions-failure-'+('mobile' if mobile else 'desktop'));raise
            finally:ctx.close()
        browser.close()


def check_navigation(origin):
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or ('/usr/bin/chromium' if Path('/usr/bin/chromium').exists() else None),args=['--no-sandbox'])
        desktop=browser.new_context(viewport={'width':1440,'height':900});page=desktop.new_page();errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        csrf=login(page,origin,'admin','test-password-123')
        r=desktop.request.post(origin+'/api/users',headers={'X-CSRF-Token':csrf},data={'login':'director','name':'Руководитель','password':'test-password-123','roles':['director']})
        assert r.ok,r.text()
        # Dashboard drilldowns must ignore personal filters and leave the saved view intact.
        profile_url=origin+'/api/workspace/journal'
        response=desktop.request.put(profile_url+'/last',headers={'X-CSRF-Token':csrf},data={'category':'cartridge','status':'issued'})
        assert response.ok,response.text()
        saved=desktop.request.get(profile_url).json()
        for label,expected in [('Готовы к выдаче','ready'),('Активные заявки','open')]:
            open_section(page,'Обзор')
            with page.expect_response(lambda res: '/api/orders?' in res.url and (('status='+expected) in res.url if expected=='ready' else 'queue=open' in res.url)) as result:
                page.get_by_role('button',name=re.compile('^'+label)).click()
            assert result.value.ok and 'category=cartridge' not in result.value.url
            assert desktop.request.get(profile_url).json()==saved
        response=desktop.request.put(profile_url+'/last',headers={'X-CSRF-Token':csrf},data={})
        assert response.ok
        page.reload()
        for label in ('Организация','Импорт Excel','Сотрудники','Мои ремонты','Принятые мной','Прайс-лист'):
            expect(page.locator('.sidebar').get_by_text(label,exact=True)).to_have_count(0)
        expect(page.locator('.sidebar').get_by_text('Настройки',exact=True)).to_be_visible()
        page.locator('.sidebar').get_by_text('Настройки',exact=True).click()
        expect(page.get_by_role('heading',name='Настройки',exact=True)).to_be_visible()
        capture(page,'settings-center-desktop')
        page.get_by_label('Поиск раздела').fill('статус')
        expect(page.locator('.settings-entry').get_by_text('Статусы заявок',exact=True)).to_be_visible()
        page.locator('.settings-entry').get_by_text('Статусы заявок',exact=True).click()
        page.get_by_label('Название: Принято',exact=True).fill('Новый ремонт')
        page.get_by_role('button',name='Сохранить',exact=True).click()
        for _ in range(50):
            if desktop.request.get(origin+'/api/meta').json()['statuses']['received']=='Новый ремонт':break
            page.wait_for_timeout(100)
        else:raise AssertionError('Status label not saved')
        page.get_by_role('button',name='Настройки',exact=True).click()
        expect(page.get_by_role('heading',name='Настройки',exact=True)).to_be_visible()
        page.locator('.sidebar').get_by_text('Заявки',exact=True).click()
        expect(page.locator('.queue-sheet').get_by_role('button',name=re.compile(r'^Новый ремонт(?:\s|$)'))).to_be_visible()
        page.get_by_text('Мои ремонты',exact=True).click()
        expect(page.get_by_role('heading',name='Заявки',exact=True)).to_be_visible()
        capture(page,'journal-views-desktop')
        mobile=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,device_scale_factor=1);director=mobile.new_page()
        director.on('pageerror',lambda e:errors.append(str(e)))
        login(director,origin,'director','test-password-123')
        director.get_by_role('button',name='Меню',exact=True).click()
        expect(director.locator('.sidebar').get_by_text('Настройки',exact=True)).to_have_count(0)
        director.locator('.sidebar').get_by_text('Управление',exact=True).click()
        expect(director.locator('.settings-entry').get_by_text('Отчёты',exact=True)).to_be_visible()
        expect(director.locator('.settings-entry').get_by_text('Прайс-лист',exact=True)).to_be_visible()
        expect(director.locator('.settings-entry').get_by_text('Импорт Excel',exact=True)).to_have_count(0)
        fits(director);capture(director,'management-center-mobile')
        assert not errors,errors
        browser.close()


def check_personal_workspace(origin):
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or ('/usr/bin/chromium' if Path('/usr/bin/chromium').exists() else None),args=['--no-sandbox'])
        ctx=browser.new_context(viewport={'width':1440,'height':900})
        page=ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        csrf=login(page,origin,'admin','test-password-123')
        headers={'X-CSRF-Token':csrf}
        r=ctx.request.post(origin+'/api/users',headers=headers,data={'login':'engineer','name':'Инженер','password':'test-engineer-123','roles':['engineer']})
        assert r.ok,r.text()
        r=ctx.request.post(origin+'/api/orders',headers=headers,data={'name':'Тест','phone':'89001234567','category':'pc','device':'Персональный ПК','issue':'Диагностика'})
        assert r.ok,r.text()
        def settings():
            page.get_by_role('button',name='Профиль',exact=True).click()
            page.get_by_role('menuitem',name='Моё рабочее пространство',exact=True).click()
            return page.get_by_role('dialog',name='Моё рабочее пространство')
        modal=settings()
        modal.get_by_role('button',name='AI · Подобрать').click()
        expect(modal.get_by_text('Рекомендация по роли',exact=True)).to_be_visible()
        assert ctx.request.get(origin+'/api/workspace').json()['preferences']['pinned']==['overview','orders','clients','showcase','sales','parts','my-wages','messages']
        modal.get_by_role('button',name='Использовать как черновик').click()
        modal.get_by_role('button',name='Заявки: выше',exact=True).click()
        modal.get_by_role('button',name='В «Ещё»: Сообщения: выше',exact=True).click()
        modal.get_by_role('checkbox',name='Учитывать мои действия').check()
        modal.get_by_role('textbox',name='Стартовая страница',exact=True).click()
        page.get_by_role('option',name='Заявки',exact=True).click()
        modal.get_by_role('button',name='Смета: выше',exact=True).click()
        modal.get_by_role('button',name='Приём картриджей: выше',exact=True).click()
        modal.get_by_role('textbox',name='Порядок заполнения приёмки',exact=True).click()
        page.get_by_role('option',name='Сначала оборудование',exact=True).click()
        capture(page,'personal-workspace')
        modal.get_by_role('button',name='Сохранить',exact=True).click()
        expect(modal).to_have_count(0)
        prefs=ctx.request.get(origin+'/api/workspace').json()['preferences']
        assert prefs['pinned'][0]=='orders' and prefs['menu_order'].index('messages')<prefs['menu_order'].index('my-wages') and prefs['tabs'][0]=='lines' and prefs['quick_actions'][0]=='cartridges' and prefs['intake_first']=='device'
        page.reload()
        expect(page.get_by_role('heading',name='Заявки',exact=True)).to_be_visible()
        page.locator('.sidebar').get_by_text('Настройки',exact=True).click()
        page.locator('.settings-entry').get_by_text('Таблица заявок',exact=True).click()
        page.get_by_role('checkbox',name='Ответственный',exact=True).check()
        page.get_by_role('button',name='Сохранить общий вид',exact=True).click()
        expect(page.get_by_role('button',name='Сохранить общий вид',exact=True)).to_be_disabled()
        assert 'assignee_name' in ctx.request.get(origin+'/api/journal-layout').json()['columns']
        page.locator('.sidebar').get_by_text('Заявки',exact=True).click()
        page.locator('.ag-body-horizontal-scroll-viewport').evaluate('(el) => {el.scrollLeft=el.scrollWidth}')
        expect(page.locator('.ag-header-cell').get_by_text('Ответственный',exact=True)).to_be_visible()
        page.locator('.ag-body-horizontal-scroll-viewport').evaluate('(el) => {el.scrollLeft=0}')
        page.locator('.ag-root').get_by_text('Персональный ПК',exact=True).click()
        drawer=page.locator('.drawer-workspace')
        expect(drawer.get_by_role('tab',name=re.compile('^Смета'))).to_have_attribute('aria-selected','true')
        drawer.get_by_role('tab',name='История',exact=True).click()
        drawer.get_by_role('button',name='Добавить в закладки',exact=True).click()
        expect(drawer.get_by_role('button',name='Убрать из закладок',exact=True)).to_be_visible()
        page.locator('.drawer-tools').get_by_role('button',name='Личное рабочее пространство',exact=True).click()
        page.get_by_role('menuitem',name='Заметка к этой заявке',exact=True).click()
        desk=page.get_by_role('dialog',name='Моё рабочее пространство · личное')
        desk.get_by_role('textbox',name='Заголовок').fill('Проверка следующей смены')
        desk.get_by_role('textbox',name='Текст заметки').fill('Согласовать с коллегой')
        desk.get_by_role('button',name='Люди',exact=True).click()
        desk.get_by_role('textbox',name='Поиск связанных записей').fill('Инженер')
        desk.locator('.personal-results').get_by_role('button',name=re.compile('Инженер')).click()
        expect(desk.locator('.personal-reference')).to_have_count(2)
        desk.get_by_role('button',name='Сохранить',exact=True).click()
        expect(desk.get_by_text('Проверка следующей смены',exact=True)).to_be_visible()
        desk.get_by_role('button',name='Закрепить заметку',exact=True).hover()
        expect(page.get_by_role('tooltip').filter(has_text='Закрепить заметку')).to_be_visible()
        desk.get_by_role('button',name='Удалить заметку',exact=True).hover()
        expect(page.get_by_role('tooltip').filter(has_text='Удалить заметку')).to_be_visible()
        capture(page,'personal-notebook-desktop')
        desk.locator('.mantine-Modal-close').click()
        expect(drawer.get_by_role('tab',name='История',exact=True)).to_have_attribute('aria-selected','true')
        page.locator('.drawer-tools').get_by_role('button',name='Личное рабочее пространство',exact=True).click()
        page.get_by_role('menuitem',name='Закладки',exact=True).click()
        expect(desk.get_by_role('button',name=re.compile('Персональный ПК'))).to_be_visible()
        capture(page,'personal-bookmarks-desktop')
        desk.locator('.mantine-Modal-close').click()
        page.locator('.drawer-tools').get_by_role('button',name='Закрыть').click()
        sidebar=page.locator('.sidebar')
        sidebar.get_by_role('button',name='Приём техники',exact=True).click()
        expect(drawer.get_by_role('textbox',name='Модель / описание',exact=True)).to_be_focused()
        drawer.get_by_role('textbox',name='Модель / описание',exact=True).fill('Тестовая модель')
        expect(drawer.locator('.intake-section').first.get_by_role('heading',name='Оборудование',exact=True)).to_be_visible()
        fits(page);capture(page,'personal-intake')
        page.locator('.drawer-tools').get_by_role('button',name='Закрыть').click()
        page.get_by_role('button',name='Не сохранять',exact=True).click()
        sidebar.get_by_role('button',name='Ещё',exact=True).click()
        expect(page.get_by_role('menuitem',name='Витрина',exact=True)).to_be_visible()
        page.get_by_role('menuitem',name='Витрина',exact=True).click()
        expect(page.get_by_role('heading',name='Витрина',exact=True)).to_be_visible()
        sidebar.get_by_text('Заявки',exact=True).click()
        # Save a distinct refill workbench and verify both temporary and fixed filters.
        page.get_by_role('button',name='Заправки',exact=True).click()
        expect(page.get_by_role('textbox',name='Тип заявки')).to_have_value('Картриджи')
        page.get_by_role('button',name='Сохранить вид',exact=True).click()
        view_dialog=page.get_by_role('dialog',name='Сохранить текущее представление')
        view_dialog.get_by_role('textbox',name='Название представления').fill('Моя заправка')
        view_dialog.get_by_role('checkbox',name='Открывать этот вид при входе в журнал').check()
        view_dialog.get_by_role('button',name='Сохранить',exact=True).click()
        expect(view_dialog).to_have_count(0)
        expect(page.get_by_text('При открытии используется закреплённый стартовый вид.',exact=True)).to_be_visible()
        page.get_by_role('button',name='Гарантии на рассмотрении',exact=True).click()
        expect(page.get_by_role('textbox',name='Гарантия',exact=True)).to_have_value('Гарантия на рассмотрении')
        page.reload()
        expect(page.get_by_role('textbox',name='Тип заявки')).to_have_value('Картриджи')
        expect(page.get_by_role('textbox',name='Гарантия',exact=True)).to_have_value('Все обращения')
        capture(page,'personal-journal-profile')
        # Independent login/browser inherits only this user's server-side preferences.
        other=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,device_scale_factor=1)
        mobile=other.new_page();mobile.on('pageerror',lambda e:errors.append(str(e)))
        login(mobile,origin,'admin','test-password-123')
        expect(mobile.get_by_role('heading',name='Заявки',exact=True)).to_be_visible()
        expect(mobile.get_by_role('textbox',name='Тип заявки')).to_have_value('Картриджи')
        mobile.get_by_role('button',name='Профиль',exact=True).click()
        mobile.get_by_role('menuitem',name='Закладки',exact=True).click()
        mobile_desk=mobile.get_by_role('dialog',name='Моё рабочее пространство · личное')
        expect(mobile_desk.get_by_role('button',name=re.compile('Персональный ПК'))).to_be_visible()
        fits(mobile);capture(mobile,'personal-bookmarks-mobile')
        mobile_desk.locator('.mantine-Modal-close').click()
        dock=mobile.locator('.mobile-dock')
        assert dock.get_by_role('button').nth(1).get_attribute('aria-label')=='Приём картриджей'
        dock.get_by_role('button',name='Приём картриджей').click()
        expect(mobile.locator('.drawer-workspace').get_by_label('Модель картриджа')).to_be_focused()
        fits(mobile);capture(mobile,'personal-refill-mobile')
        engineer=browser.new_context(viewport={'width':1440,'height':900})
        ep=engineer.new_page();login(ep,origin,'engineer','test-engineer-123')
        assert engineer.request.get(origin+'/api/workspace').json()['preferences']['intake_first']=='client'
        assert engineer.request.get(origin+'/api/workspace/journal').json()['views']==[]
        expect(ep.get_by_role('textbox',name='Тип заявки')).to_have_value('Все работы')
        ep.get_by_role('button',name='Гарантии на рассмотрении',exact=True).click()
        expect(ep.get_by_role('textbox',name='Гарантия',exact=True)).to_have_value('Гарантия на рассмотрении')
        for _ in range(30):
            profile=engineer.request.get(origin+'/api/workspace/journal').json()
            if (profile.get('last') or {}).get('warranty')=='pending':break
            time.sleep(.1)
        else:raise AssertionError('Journal filters were not remembered')
        ep.reload()
        expect(ep.get_by_role('textbox',name='Гарантия',exact=True)).to_have_value('Гарантия на рассмотрении')
        assert not errors,errors
        browser.close()

def check_mobile_pocket(origin):
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or ('/usr/bin/chromium' if Path('/usr/bin/chromium').exists() else None),args=['--no-sandbox'])
        ctx=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,device_scale_factor=1)
        page=ctx.new_page();errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        csrf=login(page,origin,'admin','test-password-123')
        def call(path,data,method='POST'):
            response=ctx.request.fetch(origin+path,method=method,headers={'X-CSRF-Token':csrf},data=data)
            assert response.ok,response.text()
            return response.json()
        call('/api/users',{'login':'buyer','name':'Закупщик','password':'test-password-123','roles':['buyer']})
        order=call('/api/orders',{'name':'Тестовый клиент','phone':'89001234567','category':'laptop','device':'ThinkPad','issue':'HDD'})['order']
        updated=call('/api/orders/'+str(order['id'])+'/parts',{'version':order['version'],'title':'HDD 500 GB','estimated':100000,'status':'requested'})
        part=updated['parts'][0]
        call('/api/parts/'+str(part['id']),{'version':part['version'],'status':'approved'},'PATCH')
        page.goto(origin+'/mobile')
        expect(page.locator('.pocket-home')).to_be_visible()
        expect(page.locator('.sidebar')).to_have_count(0)
        expect(page.locator('.pocket-part')).to_contain_text('HDD 500 GB')
        fits(page);capture(page,'pocket-director')
        page.locator('.pocket-part').click()
        editor=page.get_by_role('dialog',name='HDD 500 GB')
        expect(editor).to_be_visible()
        # Mobile purchase and queue are addressable across reload and browser history.
        page.reload()
        expect(editor).to_be_visible()
        page.go_back()
        expect(editor).to_have_count(0)
        expect(page.get_by_role('button',name='Открыть закупку',exact=True)).to_be_visible()
        page.go_forward()
        expect(editor).to_be_visible()
        expect(editor.get_by_role('button',name='Обсуждение закупки',exact=True)).to_be_visible()
        editor.get_by_label('Статус',exact=True).click()
        page.get_by_role('option',name=re.compile('Куплен')).click()
        editor.get_by_label('Фактическая стоимость, ₽').fill('1200')
        editor.get_by_label('Поставщик').fill('Тестовый поставщик')
        editor.get_by_role('button',name='Сохранить',exact=True).click()
        expect(editor).to_have_count(0)
        rows=ctx.request.get(origin+'/api/parts').json()
        saved=next(row for row in rows if row['id']==part['id'])
        assert saved['status']=='purchased' and saved['actual']==120000,saved
        page.locator('.pocket-dock').get_by_role('button',name='Главная',exact=True).click()
        expect(page.locator('.pocket-home')).to_be_visible()
        page.get_by_role('button',name='Профиль',exact=True).click()
        page.get_by_role('menuitem',name='Полный SC',exact=True).click()
        expect(page.locator('.app-shell:not(.sc-pocket)')).to_be_visible()
        buyer_ctx=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,device_scale_factor=1)
        buyer=buyer_ctx.new_page();buyer.on('pageerror',lambda e:errors.append(str(e)))
        login(buyer,origin,'buyer','test-password-123')
        buyer.goto(origin+'/mobile')
        expect(buyer.locator('.pocket-home')).to_be_visible()
        expect(buyer.locator('.pocket-dock').get_by_role('button',name='Закладки',exact=True)).to_have_count(0)
        expect(buyer.get_by_role('button',name='Найти заявку',exact=True)).to_have_count(0)
        expect(buyer.locator('.pocket-dock').get_by_role('button',name='Блокнот',exact=True)).to_be_visible()
        assert buyer_ctx.request.get(origin+'/api/orders').status==403
        fits(buyer);capture(buyer,'pocket-buyer')
        assert not errors,errors
        browser.close()


def main():
    if not (ROOT/'app/ui/index.html').is_file(): raise SystemExit('React build absent')
    with tempfile.TemporaryDirectory(prefix='sc-frontdesk-') as tmp:
        env={**os.environ,'DATABASE_URL':'sqlite:///'+str(Path(tmp)/'db.sqlite'),'COOKIE_SECURE':'0'}
        for cmd in [['-m','alembic','upgrade','head'],['-m','scripts.seed_test_admin']]:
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
                if '--mobile-pocket' in sys.argv:
                    check_mobile_pocket(origin)
                    print('PASS: compact mobile director and buyer, purchase editing and full-site switch')
                elif '--personal-workspace' in sys.argv:
                    check_personal_workspace(origin)
                    print('PASS: account preferences, manual correction, recommended layout, desktop and mobile')
                elif '--navigation' in sys.argv:
                    check_navigation(origin)
                    print('PASS: compact navigation, searchable settings, status labels and role separation')
                elif '--intake-suggestions' in sys.argv:
                    check_intake_suggestions(origin)
                    print('PASS: historical models, editable quick phrases, repeated intake, mobile and desktop')
                elif '--archive-dialog' in sys.argv:
                    check_archive_dialog(origin)
                    print('PASS: archive reason, restore and in-app confirmation')
                elif '--intake-settings' in sys.argv:
                    check_intake_settings(origin)
                    print('PASS: intake policy, location and diagnosis on mobile')
                elif '--wages' in sys.argv:
                    check_wages(origin)
                    print('PASS: wage rate, live request and payout, mobile balance, daily report')
                elif '--collaboration-sales' in sys.argv:
                    check_collaboration_sales(origin)
                    print('PASS: two live sessions, alternative and retail sale')
                elif '--client-knowledge' in sys.argv:
                    check_client_knowledge(origin)
                    print('PASS: exact client autofill, diagnostic reference, in-app guide')
                elif '--import-analytics' in sys.argv:
                    check_import_analytics(origin)
                    print('PASS: Excel import and reports desktop/mobile')
                elif '--price-navigation' in sys.argv:
                    check_price_navigation(origin)
                    print('PASS: price revision, purchase navigation, role scope and mobile estimate')
                elif '--settings' in sys.argv:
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
