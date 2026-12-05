from sqlalchemy import select
from app.models import Client,Order,PriceItem
from test_workflows import ok,intake

def test_intake_rules_storage_and_diagnosis(env):
    make,factory=env;admin=make();eng=make('engineer');buyer=make('buyer')
    uid=ok(eng.get('/api/me'))['user']['id']
    p=ok(admin.post('/api/prices',json={'category':'phone','title':'Диагностика телефона','price':20000,'line_kind':'labor','wage_mode':'percent','wage_value':40}),201)
    settings={'categories':{'phone':{'diagnosis_price_id':p['id'],'diagnosis_conditional':True,'fields':[{'key':'color','label':'Цвет корпуса','required':True,'options':['Чёрный','Белый']}]}},'locations':[{'key':'b3','label':'Стеллаж 2 / B3','active':True}]}
    assert eng.put('/api/intake-settings',json=settings).status_code==403
    assert buyer.get('/api/storage').status_code==403
    ok(admin.put('/api/intake-settings',json=settings))
    meta=ok(eng.get('/api/meta'));assert meta['intake_policy']['phone']['diagnosis_fee']==20000
    payload={'name':'Иван','phone':'89001234567','category':'phone','device':'Телефон','issue':'Не включается','storage_key':'b3'}
    assert eng.post('/api/orders',json=payload).status_code==422
    assert eng.post('/api/orders',json={**payload,'extra_fields':{'color':'Синий'}}).status_code==422
    r=ok(eng.post('/api/orders',json={**payload,'extra_fields':{'color':'Чёрный'}}),201)
    o=r['order'];oid=o['id'];url='/api/orders/'+str(oid)
    assert o['diagnosis_fee']==20000 and o['total']==0 and o['storage_label']=='Стеллаж 2 / B3'
    assert o['intake_details'][0]['value']=='Чёрный'
    assert ok(eng.get('/api/storage'))[0]['count']==1
    ok(admin.post('/api/operations/rollover',json={'series':'2027','keep_open':False,'confirm':True}))
    assert not ok(eng.get('/api/orders'))
    assert ok(eng.get('/api/orders?queue=storage-b3'))[0]['id']==oid
    o=ok(eng.get(url))
    # Catalogue changes do not alter the price accepted at intake.
    ok(admin.put('/api/prices/'+str(p['id']),json={'category':'phone','title':'Новая диагностика','price':40000,'line_kind':'labor','wage_mode':'percent','wage_value':40}))
    o=ok(eng.patch(url,json={'version':o['version'],'status':'diagnostics','assignee_id':uid}))
    o=ok(eng.post(url+'/diagnosis-line',json={'version':o['version']}),201)
    assert o['total']==20000 and o['lines'][0]['is_diagnosis']
    assert eng.post(url+'/diagnosis-line',json={'version':o['version']}).status_code==409
    assert eng.post(url+'/lines',json={'version':o['version'],'price_item_id':p['id']}).status_code==422
    settings['categories']['phone']['fields']=[]
    settings['locations'][0]['active']=False
    ok(admin.put('/api/intake-settings',json=settings))
    assert ok(eng.get(url))['intake_details'][0]['label']=='Цвет корпуса'
    assert ok(eng.get('/api/storage'))[0]['count']==1
    o=ok(eng.patch(url,json={'version':o['version'],'status':'ready'}))
    o=ok(eng.patch(url+'/payment',json={'version':o['version'],'paid':True,'issue':True}))
    assert o['storage_key']=='' and ok(eng.get('/api/storage'))[0]['count']==0
    assert ok(eng.get('/api/wages/mine'))['account']['balance']==8000
    assert any(e['kind']=='storage.released' for e in o['history'])

def test_legacy_phone_does_not_match_unrelated_client(env):
    make,factory=env;c=make()
    old=intake(c)['order']
    with factory.begin() as db:
        o=db.get(Order,old['id']);o.attributes={**o.attributes,'legacy_phones':'79001112233'}
        db.add(Client(name='Другой клиент',phone='89009999999',phone_key='79009999999'))
    found=ok(c.get('/api/clients?q=89001112233'))
    assert [x['id'] for x in found]==[old['client']['id']]
