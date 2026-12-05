from datetime import timedelta,date
from sqlalchemy import select,func
from app.models import Order,PriceItem,now
from app.legacy_import import MAX_ROWS
from app.starter_prices import seed_prices
from test_workflows import ok,intake

def test_series_archive_restore_and_document(env):
    make,_=env;admin=make();eng=make('engineer')
    old=intake(admin);o=old['order'];oid=o['id']
    assert eng.post('/api/operations/rollover',json={'series':'2027','keep_open':False,'confirm':True}).status_code==403
    r=ok(admin.post('/api/operations/rollover',json={'series':'2027','keep_open':False,'confirm':True}))
    assert r['archived']==1
    assert not ok(admin.get('/api/orders'))
    assert ok(admin.get('/api/orders?scope=archived'))[0]['id']==oid
    new=intake(admin);n=new['order']
    assert n['id']!=oid and n['number']=='2027-000001'
    assert ok(admin.get('/api/orders?q=2027-000001'))[0]['id']==n['id']
    assert '2027-000001' in admin.get('/print/'+str(new['document_id'])).text
    assert ok(admin.get('/api/documents/'+str(old['document_id'])))['snapshot']['order_number']==o['number']
    old=ok(eng.get('/api/orders/'+str(oid)))
    assert old['archive_event']['detail']['reason']=='Начата новая серия 2027'
    path='/api/orders/'+str(oid)+'/archive'
    assert eng.patch(path,json={'archived':False,'version':old['version'],'reason':'Техника в сервисе'}).status_code==403
    assert admin.patch(path,json={'archived':False,'version':old['version'],'reason':'   '}).status_code==422
    ok(admin.patch(path,json={'archived':False,'version':old['version'],'reason':'Техника в сервисе'}))
    restored=ok(admin.get('/api/orders/'+str(oid)))
    assert restored['archive_event']['detail']['reason']=='Техника в сервисе'
    assert restored['archive_event']['kind']=='order.restored'
    assert eng.patch(path,json={'archived':True,'version':restored['version'],'reason':'Тест'}).status_code==403
    assert len(ok(admin.get('/api/orders')))==2
    assert admin.patch(path,json={'archived':True,'version':restored['version']}).status_code==422
    ok(admin.patch(path,json={'archived':True,'version':restored['version'],'reason':'Ошибка оформления'}))
    archived=ok(eng.get('/api/orders/'+str(oid)))
    assert archived['archived'] and archived['archive_event']['detail']['reason']=='Ошибка оформления'
    assert archived['archive_event']['detail']['actor_name']=='admin'
    assert admin.patch(path,json={'archived':False,'version':restored['version'],'reason':'Старая версия'}).status_code==409
    assert admin.post('/api/operations/rollover',json={'series':'2027','confirm':True}).status_code==409

def test_callbacks_and_custom_rule(env):
    make,factory=env;admin=make();eng=make('engineer')
    o=intake(eng)['order'];path='/api/orders/'+str(o['id'])
    settings={'callback_days':2,'unclaimed_days':180,'review_rules':[{'key':'review-old','title':'Проверить старые ремонты','status':'received','basis':'intake','days':30,'note':'Уточнить у клиента'}]}
    assert eng.put('/api/operations/settings',json=settings).status_code==403
    ok(admin.put('/api/operations/settings',json=settings))
    ok(eng.post(path+'/contact',json={'version':o['version'],'result':'no_answer','note':'Нет ответа'}))
    assert len(ok(eng.get('/api/orders?queue=callbacks')))==1
    assert ok(eng.get('/api/operations/queues'))['callbacks']==1
    with factory.begin() as db:db.get(Order,o['id']).created_at=now()-timedelta(days=40)
    assert ok(eng.get('/api/orders?queue=rule-review-old'))[0]['id']==o['id']
    o=ok(eng.get(path));ok(eng.post(path+'/contact',json={'version':o['version'],'result':'contacted'}))
    assert not ok(eng.get('/api/orders?queue=callbacks'))
    assert any(e['kind']=='contact.no_answer' for e in ok(eng.get(path))['history'])

def test_service_wage_override_and_seed(env):
    make,factory=env;admin=make();eng=make('engineer')
    uid=ok(eng.get('/api/me'))['user']['id']
    ok(admin.put('/api/wages/staff/'+str(uid)+'/rate',json={'percent':50}))
    assert eng.put('/api/wage-policy',json={'rules':{}}).status_code==403
    ok(admin.put('/api/wage-policy',json={'rules':{'cartridge':{'mode':'fixed','value':15000}}}))
    p=ok(admin.post('/api/prices',json={'category':'cartridge','title':'Заправка','price':72000,'line_kind':'labor'}),201)
    p2=ok(admin.post('/api/prices',json={'category':'phone','title':'Замена стекла','price':250000,'line_kind':'labor','wage_mode':'percent','wage_value':40}),201)
    def work(category,price,qty):
        o=intake(eng,category,'Оборудование')['order'];url='/api/orders/'+str(o['id'])
        o=ok(eng.patch(url,json={'version':o['version'],'status':'diagnostics','assignee_id':uid}))
        o=ok(eng.post(url+'/lines',json={'version':o['version'],'price_item_id':price['id'],'qty':qty}),201)
        o=ok(eng.patch(url,json={'version':o['version'],'status':'ready'}))
        return ok(eng.patch(url+'/payment',json={'version':o['version'],'paid':True,'issue':True}))
    work('cartridge',p,2);work('phone',p2,1)
    account=ok(eng.get('/api/wages/mine'))
    assert account['account']['balance']==130000
    assert account['entries'][0]['breakdown'][0]['value']==40
    assert 'wage_mode' not in ok(eng.get('/api/prices?category=phone'))[0]
    with factory.begin() as db:assert seed_prices(db)==0
    assert MAX_ROWS==20000
