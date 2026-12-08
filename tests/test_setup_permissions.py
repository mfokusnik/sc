from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from fastapi.testclient import TestClient
from sqlalchemy import select,delete,func
from app.main import app
from app.models import User,LoginSession,SetupState,now
from app.security import sha

def test_admin_only_configuration(env):
    make,factory=env
    admin=make()
    r=admin.post('/api/users',json={'login':'director','name':'Руководитель','password':'test-password-123','roles':['director']})
    assert r.status_code==201,r.text
    settings=admin.get('/api/settings').json()
    for role in ('director','engineer','reception','buyer'):
        staff=make(role)
        permissions=staff.get('/api/me').json()['permissions']
        assert 'settings' not in permissions and 'users' not in permissions
        assert staff.get('/api/settings').status_code==403
        assert staff.put('/api/settings',json=settings).status_code==403
        assert staff.delete('/api/settings/icon').status_code==403
        assert staff.put('/api/settings/icon',files={'file':('x.png',b'bad','image/png')}).status_code==403
        assert staff.post('/api/import/inspect',files={'file':('x.xlsx',b'bad')}).status_code==403
        assert staff.post('/api/import/run',files={'file':('x.xlsx',b'bad')},data={'config':'{}'}).status_code==403
        if role=='director':
            assert {'reports','pricing','buy','orders'}<=set(permissions)
            assert staff.get('/api/analytics').status_code==200
    assert admin.put('/api/settings',json=settings).status_code==200

def test_first_setup_single_use_and_existing_accounts(env,tmp_path,monkeypatch):
    from app import initial_seed
    monkeypatch.setattr(initial_seed,'ROOT',tmp_path)
    _,factory=env
    c=TestClient(app)
    assert c.get('/api/setup/status').json()=={'required':False}
    with factory.begin() as db:
        db.execute(delete(LoginSession));db.execute(delete(User))
        db.add(SetupState(id=1))
    assert c.get('/api/setup/status').json()=={'required':True}
    payload={'login':'first-admin','password':'test-password-123'}
    assert c.post('/api/setup',json={**payload,'password':'short'}).status_code==422
    assert c.post('/api/setup',json=payload,headers={'Origin':'https://evil.example'}).status_code==403
    def create(login):
        # This race test needs concurrent requests, not concurrent ASGI lifespan managers.
        # Each TestClient is intentionally used without entering its lifespan context.
        client=TestClient(app)
        return client.post('/api/setup',json={**payload,'login':login}).status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses=list(pool.map(create,['first-admin','second-admin']))
    assert sorted(statuses)==[201,409]
    assert c.get('/api/setup/status').json()=={'required':False}
    assert c.post('/api/setup',json=payload).status_code==409
    with factory() as db:
        assert db.scalar(select(func.count(User.id)))==1
        user=db.scalar(select(User))
        assert 'admin' in user.roles and user.password_hash!=payload['password']
        assert db.get(SetupState,1).token_hash is None
        login=user.login
    r=c.post('/api/login',json={'login':login,'password':payload['password']})
    assert r.status_code==200,r.text
    assert 'settings' in c.get('/api/me').json()['permissions']
    policy=c.get('/api/wage-policy').json()
    assert policy['trigger']=='paid' and policy['default_percent']==50


def test_seed_setup_restores_once_and_keeps_historical_payment(env,tmp_path,monkeypatch):
    from openpyxl import Workbook
    from app import initial_seed
    from app.models import Client,Order,OrderLine,LegacyImport,WageEntry
    _,factory=env
    folder=tmp_path/'seed';folder.mkdir()
    path=folder/'sc_seed.xlsx'
    monkeypatch.setattr(initial_seed,'ROOT',tmp_path)
    book=Workbook();book.remove(book.active)
    for title,header in initial_seed.HEADERS.items():
        book.create_sheet(title).append(header)
    book['Клиенты'].append(['C1','Тестовый клиент','','89000000001'])
    book['Клиенты_заправок'].append(['R1','Другой клиент','','89000000002',1])
    book['Сотрудники'].append(['S1','1','Тестовый мастер','old','Мастер'])
    r=['']*30
    for i,v in {0:'1',1:'2020-01-01',2:'Ноутбук',8:'Выполнен',14:'500',15:'C1',18:'Точный контакт',20:'S1',21:'S1',22:'Ноутбук'}.items():r[i]=v
    book['SC_перенос'].append(r)
    book['Заправки'].append(['refill:1','1','R1','Другой клиент','89000000002','HP 85A',2,'Выдано & Оплачено','issued','paid','2020-01-02','1300','new_exact_group'])
    book.save(path);book.close()
    with factory.begin() as db:
        db.execute(delete(LoginSession));db.execute(delete(User));db.add(SetupState(id=1))
    c=TestClient(app)
    seed=c.get('/api/setup/status').json()['seed']
    assert seed['available'] and seed['repairs']==1 and seed['refills']==1
    payload={'login':'restore-admin','password':'test-password-123','restore':True,'seed_token':seed['token'],'completed_status':'ready'}
    assert c.post('/api/setup',json={**payload,'seed_token':'wrong'}).status_code==409
    with factory() as db:assert db.scalar(select(func.count(User.id)))==0
    result=c.post('/api/setup',json=payload)
    assert result.status_code==201,result.text
    assert result.json()['restored']['refills']==1
    c.headers['X-CSRF-Token']=result.json()['csrf']
    assert c.post('/api/setup',json=payload).status_code==409
    with factory() as db:
        assert db.scalar(select(func.count(Order.id)))==2
        assert db.scalar(select(func.count(Client.id)))==2
        assert db.scalar(select(func.count(WageEntry.id)))==0
        o=db.scalar(select(Order).where(Order.category=='cartridge'))
        assert o.attributes['legacy_refill_quantity']==2
        assert o.attributes['legacy_payment_state']=='paid' and o.paid_at is None and o.paid_total==130000
        assert o.issued_on is None and o.status=='issued'
        assert db.scalar(select(OrderLine).where(OrderLine.order_id==o.id)).unit_price==130000
        oid,version=o.id,o.version
        employee=db.scalar(select(User).where(User.name=='Тестовый мастер'))
        assert not employee.active and employee.password_hash=='!'
        assert db.scalar(select(func.count(LegacyImport.id)))==5
    assert c.patch('/api/orders/'+str(oid)+'/payment',json={'version':version,'paid':True}).status_code==422
    assert c.get('/api/setup/status').json()=={'required':False}
    assert c.get('/api/orders/'+str(oid)).json()['attributes']['legacy_refill_quantity']==2

def test_invalid_seed_can_be_skipped(env,tmp_path,monkeypatch):
    from app import initial_seed
    _,factory=env
    monkeypatch.setattr(initial_seed,'ROOT',tmp_path)
    (tmp_path/'sc_seed.xlsx').write_bytes(b'broken')
    with factory.begin() as db:
        db.execute(delete(LoginSession));db.execute(delete(User));db.add(SetupState(id=1))
    c=TestClient(app)
    assert c.get('/api/setup/status').json()['seed']['available'] is False
    payload={'login':'owner','password':'test-password-123'}
    assert c.post('/api/setup',json={**payload,'restore':True,'seed_token':'bad'}).status_code==422
    with factory() as db:assert db.scalar(select(func.count(User.id)))==0
    assert c.post('/api/setup',json=payload).status_code==201


def test_uploaded_seed_restoration(env,tmp_path,monkeypatch):
    from scripts.seed_fixture import make_seed
    from app import initial_seed
    from app.models import Order,Client,WageEntry
    _,factory=env
    monkeypatch.setattr(initial_seed,'ROOT',tmp_path)
    monkeypatch.setenv('CODESPACE_NAME','sc-demo')
    monkeypatch.setenv('APP_PORT','9232')
    path=tmp_path/'upload.xlsx';make_seed(path)
    raw=path.read_bytes()
    with factory.begin() as db:
        db.execute(delete(LoginSession));db.execute(delete(User));db.add(SetupState(id=1))
    c=TestClient(app,base_url='http://localhost:9232',headers={'Origin':'https://localhost:9232','Sec-Fetch-Site':'same-origin'})
    assert c.get('/api/setup/status').json()=={'required':True}
    assert c.post('/api/setup/seed/inspect',files={'file':('bad.xlsx',b'broken')}).status_code==422
    upload={'file':('upload.xlsx',raw)}
    preview=c.post('/api/setup/seed/inspect',files=upload)
    assert preview.status_code==200,preview.text
    assert preview.json()['repairs']==1 and preview.json()['refills']==1
    import json
    body={'login':'owner','password':'test-password-123','restore':True,'completed_status':'ready','seed_token':preview.json()['token']}
    assert c.post('/api/setup/seed/restore',files=upload,data={'config':json.dumps({**body,'seed_token':'wrong'})}).status_code==409
    with factory() as db:assert db.scalar(select(func.count(User.id)))==0
    result=c.post('/api/setup/seed/restore',files=upload,data={'config':json.dumps(body)})
    assert result.status_code==201,result.text
    assert result.json()['restored']['repairs']==1
    assert c.post('/api/setup/seed/inspect',files=upload).status_code==409
    assert c.post('/api/setup/seed/restore',files=upload,data={'config':json.dumps(body)}).status_code==409
    with factory() as db:
        assert db.scalar(select(func.count(Order.id)))==2
        assert db.scalar(select(func.count(Client.id)))==2
        assert db.scalar(select(func.count(WageEntry.id)))==0


def test_historical_starter_prices_and_exact_refill_aliases(env):
    from app.starter_prices import seed_prices, ROWS
    from app.models import PriceItem, Organization
    make,factory=env
    admin=make()
    with factory.begin() as db:
        assert seed_prices(db)==len(ROWS)
        assert seed_prices(db)==0
        assert db.scalar(select(func.count(PriceItem.id)))==len(ROWS)
        policy=db.get(Organization,1).intake_policy
        assert all(policy[k]['diagnosis_conditional'] for k in ('pc','phone','laptop','tablet','printer','other'))
        assert db.get(PriceItem,policy['phone']['diagnosis_price_id']).price==50000
    for q,model,price in [('НР 285а,','HP CE285A',65000),('12A','HP Q2612A',65000),
                          ('TK 1170','Kyocera TK-1170',95000),('PC-212EV','Pantum PC-212EV',90000),
                          ('PC-211','Pantum PC-211',90000),('PC-211P','Pantum PC-211P',95000)]:
        r=admin.get('/api/prices',params={'category':'cartridge','q':q})
        assert r.status_code==200,r.text
        matched=[p for p in r.json() if p['model_match']]
        assert [(p['model'],p['price']) for p in matched]==[(model,price)]
        assert matched[0]['price_evidence']
    assert not any(p['model_match'] for p in admin.get('/api/prices',params={'category':'cartridge','q':'PC-21'}).json())
    with factory.begin() as db:
        row=db.scalar(select(PriceItem).where(PriceItem.model=='HP CE285A'))
        row.price=68000
        assert seed_prices(db)==0
    assert next(p for p in admin.get('/api/prices',params={'category':'cartridge','q':'CE285A'}).json() if p['model_match'])['price']==68000


def test_first_setup_through_rewritten_codespaces_proxy_and_diagnostics(env,tmp_path,monkeypatch,caplog):
    from app import initial_seed
    monkeypatch.setattr(initial_seed,'ROOT',tmp_path)
    monkeypatch.setenv('CODESPACE_NAME','sc-demo')
    monkeypatch.setenv('APP_PORT','9232')
    _,factory=env
    with factory.begin() as db:
        db.execute(delete(LoginSession));db.execute(delete(User));db.add(SetupState(id=1))
    c=TestClient(app,base_url='http://localhost:9232')
    headers={'Origin':'https://localhost:9232','Sec-Fetch-Site':'same-origin'}
    payload={'login':'owner','password':'test-secret-not-for-logs'}
    with caplog.at_level('INFO',logger='uvicorn.error'):
        denied=c.post('/api/setup',json=payload,headers={**headers,'Sec-Fetch-Site':'cross-site'})
        assert denied.status_code==403
        invalid=c.post('/api/setup/seed/inspect',files={'file':('private-name.xlsx',b'not-a-workbook')},headers=headers)
        assert invalid.status_code==422,invalid.text
        assert invalid.headers['X-Request-ID'] in caplog.text
        valid=c.post('/api/setup',json=payload,headers=headers)
        assert valid.status_code==201,valid.text
        assert valid.headers['X-Request-ID'] in caplog.text
    assert 'seed_rejected' in caplog.text and 'stage=completed' in caplog.text
    assert 'test-secret-not-for-logs' not in caplog.text
    assert 'private-name.xlsx' not in caplog.text
    assert c.get('/api/setup/status').json()=={'required':False}
