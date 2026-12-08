"""First installation acceptance against a NEW isolated Docker Compose stack."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright,expect

ROOT=Path(__file__).resolve().parents[1]
def main():
    origin=os.getenv('SETUP_TEST_ORIGIN','http://127.0.0.1:9232')
    with sync_playwright() as p:
        browser=p.chromium.launch(args=['--no-sandbox'])
        ctx=browser.new_context(viewport={'width':1440,'height':900})
        page=ctx.new_page();errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        try:
            page.goto(origin)
            expect(page.get_by_role('heading',name='Первичная настройка')).to_be_visible()
            page.get_by_label('Логин',exact=True).fill('owner')
            page.get_by_label('Пароль',exact=True).fill('test-password-123')
            page.get_by_label('Повторите пароль',exact=True).fill('test-password-123')
            if os.getenv('SC_TEST_RESTORE')=='1':
                status=ctx.request.get(origin+'/api/setup/status').json()
                assert status['seed']['repairs']==5487 and status['seed']['refills']==1374,status
                expect(page.get_by_text('5487 ремонтов',exact=False)).to_be_visible()
                page.get_by_role('checkbox',name='Восстановить старую базу').check()
                page.get_by_role('textbox',name='Статус «Выполнен» (1475)',exact=True).click()
                page.get_by_role('option',name='Выдано',exact=True).click()
                page.get_by_role('button',name='Создать администратора и восстановить').click()
            else:
                # A rejected optional workbook must not prevent clean setup.
                page.locator('input[type=file]').set_input_files({'name':'broken.xlsx','mimeType':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet','buffer':b'not a workbook'})
                expect(page.get_by_text('Не удалось проверить книгу',exact=True)).to_be_visible()
                expect(page.get_by_text('Код ошибки:',exact=False).first).to_be_visible()
                expect(page.get_by_role('button',name='Создать администратора',exact=True)).to_be_enabled()
                page.get_by_role('button',name='Создать администратора',exact=True).click()
            expect(page.get_by_role('heading',name='Обзор работы')).to_be_visible(timeout=120000)
            me=ctx.request.get(origin+'/api/me').json()
            assert me['user']['login']=='owner' and 'settings' in me['permissions']
            assert ctx.request.get(origin+'/api/setup/status').json()=={'required':False}
            r=ctx.request.post(origin+'/api/setup',data={'login':'intruder','password':'test-password-123'})
            assert r.status==409
            r=ctx.request.post(origin+'/api/users',headers={'X-CSRF-Token':me['csrf']},data={'login':'director','name':'Руководитель','password':'test-password-123','roles':['director']})
            assert r.ok,r.text()
            other=browser.new_context(viewport={'width':390,'height':844})
            director=other.new_page();director.goto(origin)
            expect(director.get_by_role('heading',name='Первичная настройка')).to_have_count(0)
            director.get_by_label('Логин',exact=True).fill('director')
            director.get_by_label('Пароль',exact=True).fill('test-password-123')
            director.get_by_role('button',name='Войти').click()
            expect(director.get_by_role('heading',name='Обзор работы')).to_be_visible()
            director.get_by_role('button',name='Меню',exact=True).click()
            for label in ('Настройки','Организация','Импорт Excel','Сотрудники'):
                expect(director.locator('.sidebar').get_by_text(label,exact=True)).to_have_count(0)
            director.locator('.sidebar').get_by_text('Управление',exact=True).click()
            expect(director.locator('.settings-entry').get_by_text('Отчёты',exact=True)).to_be_visible()
            assert other.request.get(origin+'/api/settings').status==403
            assert not errors,errors
        finally:browser.close()
    print('PASS: real Docker first-run browser setup, first visitor and role access')
if __name__=='__main__':main()
