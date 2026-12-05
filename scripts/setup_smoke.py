"""First installation acceptance against a NEW isolated Docker Compose stack."""
import subprocess
import os
from pathlib import Path
from playwright.sync_api import sync_playwright,expect

ROOT=Path(__file__).resolve().parents[1]
def main():
    origin=os.getenv('SETUP_TEST_ORIGIN','http://127.0.0.1:9232')
    code=subprocess.check_output(['docker','compose','exec','-T','web','python','-m','app.bootstrap','--setup-code'],cwd=ROOT,text=True).strip()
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
            page.get_by_label('Код установки',exact=True).fill(code)
            page.get_by_role('button',name='Создать администратора').click()
            expect(page.get_by_role('heading',name='Обзор работы')).to_be_visible()
            me=ctx.request.get(origin+'/api/me').json()
            assert me['user']['login']=='owner' and 'settings' in me['permissions']
            assert ctx.request.get(origin+'/api/setup/status').json()=={'required':False}
            r=ctx.request.post(origin+'/api/setup',data={'login':'intruder','password':'test-password-123','code':code})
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
            for label in ('Организация','Импорт Excel','Сотрудники'):
                expect(director.locator('.sidebar').get_by_text(label,exact=True)).to_have_count(0)
            expect(director.locator('.sidebar').get_by_text('Отчёты',exact=True)).to_be_visible()
            assert other.request.get(origin+'/api/settings').status==403
            assert not errors,errors
        finally:browser.close()
    print('PASS: real Docker first-run browser setup, one-time code and role access')
if __name__=='__main__':main()
