from fastapi.testclient import TestClient
from app.main import app
from test_workflows import ok

def test_models_ranked_scoped_archive_and_literal_search(env):
    make,_=env;admin=make();eng=make('engineer');buyer=make('buyer')
    def order(device,category='laptop',issue='Не включается',**kw):
        return ok(admin.post('/api/orders',json={'name':'Клиент','phone':'89001234567','category':category,'device':device,'issue':issue,**kw}),201)['order']
    first=order('Ноутбук Lenovo ThinkPad T480')
    order('ноутбук LENOVO ThinkPad T480')
    order('Lenovo R61')
    order('Lenovo R61','phone')
    order('Lenovo X 89001234567')
    order('Lenovo 100%')
    order('Lenovo_A')
    ok(admin.patch('/api/orders/'+str(first['id'])+'/archive',json={'version':first['version'],'archived':True,'reason':'История'}))
    url='/api/intake/models'
    assert TestClient(app).get(url,params={'category':'laptop'}).status_code==401
    assert buyer.get(url,params={'category':'laptop'}).status_code==403
    assert eng.get(url,params={'category':'bad'}).status_code==422
    rows=ok(eng.get(url,params={'category':'laptop','q':'lenovo'}))
    assert len(rows)==4 and sum(r['uses'] for r in rows)==5
    assert next(r for r in rows if 't480' in r['value'].lower())['uses']==2
    assert all(set(r)=={'value','uses'} for r in rows)
    assert not any('89001234567' in r['value'] for r in rows)
    assert ok(eng.get(url,params={'category':'laptop','q':'lenovo t480'}))[0]['uses']==2
    assert ok(eng.get(url,params={'category':'laptop','q':'lenovo r'}))==[{'value':'Lenovo R61','uses':1}]
    assert ok(eng.get(url,params={'category':'laptop','q':'100%'}))==[{'value':'Lenovo 100%','uses':1}]
    assert ok(eng.get(url,params={'category':'laptop','q':'_a'}))==[{'value':'Lenovo_A','uses':1}]
    assert not ok(eng.get(url,params={'category':'laptop','q':'z'}))

def test_client_devices_and_safe_quick_phrases(env):
    make,_=env;admin=make();eng=make('engineer')
    def order(phone,device,issue,serial):
        return ok(admin.post('/api/orders',json={'name':'Клиент','phone':phone,'category':'phone','device':device,'issue':issue,'attributes':{'serial_number':serial}}),201)['order']
    a=order('89001112233','Телефон A','Не заряжается','SER-A')
    order('89001112233','Телефон A','Не заряжается','SER-A')
    order('89001112233','Телефон A','Пароль клиента 1234','SER-B')
    order('89009998877','Телефон A','Не заряжается','OTHER-CLIENT')
    rows=ok(eng.get('/api/intake/client-devices/'+str(a['client']['id'])))
    assert {r['serial_number'] for r in rows}=={'SER-A','SER-B'}
    assert all(set(r)=={'category','device','serial_number'} for r in rows)
    url='/api/intake/phrases'
    phrases=ok(eng.get(url,params={'category':'phone','device':'Телефон A'}))
    assert phrases['issue'][0]=='Не заряжается'
    assert all('Пароль' not in v for v in phrases['issue'])
    cfg={'categories':{'phone':{'quick_phrases':{'issue':['Проверить камеру','Не заряжается'],'kit':[]}}},'locations':[]}
    assert eng.put('/api/intake-settings',json=cfg).status_code==403
    ok(admin.put('/api/intake-settings',json=cfg))
    phrases=ok(eng.get(url,params={'category':'phone','device':'Телефон A'}))
    assert phrases['issue']==['Не заряжается','Проверить камеру'] and phrases['kit']==[]
    assert ok(eng.get('/api/meta'))['intake_policy']['phone']['quick_phrases']['issue']==['Проверить камеру','Не заряжается']
    cfg['categories']['phone']['quick_phrases']['issue']=['X','x']
    assert admin.put('/api/intake-settings',json=cfg).status_code==422


def test_cartridge_model_suggestions_normalize_history_without_rewriting(env):
    from app.models import Order
    from sqlalchemy import select
    make,factory=env;admin=make();eng=make('engineer')
    for raw in ('HP 285а,','HP 285A.','НР 285а','HP 285a, Samsung 101,','HP 285a 2 шт.','HP 285a, 500 руб.'):
        ok(admin.post('/api/orders',json={'name':'Тест','phone':'89001234567','category':'cartridge','device':raw,'issue':'Заправка'}),201)
    ok(admin.post('/api/prices',json={'category':'cartridge','model':'HP CE285A','title':'Заправка HP 85A','price':65000}),201)
    url='/api/intake/models'
    results=ok(eng.get(url,params={'category':'cartridge','q':'НР 285а,'}))
    assert results==[{'value':'HP 285A','uses':3},{'value':'HP CE285A','uses':0}]
    assert {'value':'HP CE285A','uses':0} in ok(eng.get(url,params={'category':'cartridge'}))
    assert len(ok(eng.get(url,params={'category':'cartridge'})))==2
    assert len(ok(eng.get('/api/prices',params={'category':'cartridge','q':'НР 285а,'})))==1
    with factory() as db:
        assert 'HP 285а,' in list(db.scalars(select(Order.device)))
        assert 'HP 285a, Samsung 101,' in list(db.scalars(select(Order.device)))
