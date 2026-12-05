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
    # Configuration reindexes existing orders and therefore advances their revision.
    o=ok(eng.get(url))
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

def test_typed_fields_refills_history_search_and_documents(env):
    make,_=env;director=make('forms-director');eng=make('engineer');buyer=make('buyer')
    fields=[
        {'key':'drum','label':'Фотобарабан','kind':'select','options':['Новый','Изношен'],'default_value':'Изношен','print_on_documents':True,'show_in_journal':True},
        {'key':'count','label':'Счётчик','kind':'number','required':True},
        {'key':'test','label':'Тест печати','kind':'boolean','stage':'work'},
        {'key':'tags','label':'Метки','kind':'multi','options':['Срочно','Повторно']},
        {'key':'date','label':'Дата проверки','kind':'date','stage':'work'},
    ]
    cfg={'categories':{'cartridge':{'fields':fields},'pc':{'fields':fields}},'locations':[]}
    assert buyer.put('/api/intake-settings',json=cfg).status_code==403
    ok(director.put('/api/intake-settings',json=cfg))
    payload={'name':'Клиент','phone':'89001234567','rows':[{'model':'HP 85A','quantity':2,'extra_fields':{'count':'78423','tags':'["Срочно","Повторно"]'}}]}
    batch=ok(eng.post('/api/cartridge-intake',json=payload),201)
    assert len(batch['orders'])==2
    row=batch['orders'][0];url='/api/orders/'+str(row['id'])
    o=ok(eng.get(url));values={x['key']:x['value'] for x in o['intake_details']}
    assert values['drum']=='Изношен' and values['count']=='78423' and 'test' not in values
    first=ok(eng.get('/api/documents/'+str(row['document_id'])))['snapshot']
    assert first['extra_fields']==[{'label':'Фотобарабан','value':'Изношен'}]
    assert eng.post('/api/cartridge-intake',json={'name':'Клиент','phone':'89001234567','rows':[{'model':'HP 85A','extra_fields':{'count':'abc'}}]}).status_code==422
    assert eng.patch(url,json={'version':o['version'],'extra_fields':{'date':'2026-02-30'}}).status_code==422
    o=ok(eng.patch(url,json={'version':o['version'],'status':'issued','extra_fields':{'test':'Да','date':'2026-12-05','drum':'Новый'}}))
    assert o['status']=='issued'
    assert {x['key']:x['value'] for x in o['intake_details']}['test']=='Да'
    assert any('extra_fields' in h['detail'] for h in o['history'])
    assert ok(eng.get('/api/documents/'+str(row['document_id'])))['snapshot']==first
    assert row['id'] in [x['id'] for x in ok(eng.get('/api/orders?q=78423'))]
    repair=ok(eng.post('/api/orders',json={'name':'Клиент','phone':'89001234567','category':'pc','device':'ПК','issue':'Шум','extra_fields':{'count':'2'}}),201)['order']
    assert repair['intake_details']
    cfg['categories']['cartridge']['fields']=[{**x,'active':False} if x['key']=='count' else x for x in fields]
    ok(director.put('/api/intake-settings',json=cfg))
    assert row['id'] not in [x['id'] for x in ok(eng.get('/api/orders?q=78423'))]
    assert any(x['key']=='count' and x['value']=='78423' for x in ok(eng.get(url))['intake_details'])

def test_equipment_profiles_templates_and_print_settings(env):
    make,_=env;director=make('forms-director');eng=make('engineer')
    price=ok(director.post('/api/prices',json={'category':'other','title':'Диагностика ТВ','price':50000,'line_kind':'labor'}),201)
    cfg={'categories':{'other':{'equipment_types':[{'key':'tv','label':'Телевизор','diagnosis_price_id':price['id']}],'fields':[{'key':'diagonal','label':'Диагональ','kind':'number','equipment_types':['tv'],'required':True,'print_on_documents':True}],'templates':[{'key':'noimage','label':'Нет изображения','issue':'Нет изображения, звук есть'}]}},'locations':[],'printing':{'titles':{'intake':'Приёмный акт'},'label_width_mm':65,'label_height_mm':35,'show_kit':False}}
    ok(director.put('/api/intake-settings',json=cfg))
    policy=ok(eng.get('/api/meta'))['intake_policy']['other']
    assert policy['equipment_types'][0]['diagnosis_fee']==50000 and policy['templates'][0]['issue']=='Нет изображения, звук есть'
    base={'name':'Клиент','phone':'89001234567','category':'other','device':'Samsung','issue':'Нет изображения'}
    assert eng.post('/api/orders',json={**base,'equipment_type':'tv'}).status_code==422
    simple=ok(eng.post('/api/orders',json=base),201)['order']
    assert not simple['intake_details'] and simple['equipment_type'] is None
    r=ok(eng.post('/api/orders',json={**base,'equipment_type':'tv','extra_fields':{'diagonal':'55'},'kit':'Пульт'}),201)
    o=r['order'];url='/api/orders/'+str(o['id'])
    assert o['category']=='other' and o['equipment_type']['label']=='Телевизор' and o['diagnosis_fee']==50000
    snap=ok(eng.get('/api/documents/'+str(r['document_id'])))['snapshot']
    assert snap['category']=='Телевизор' and snap['print_options']['titles']['intake']=='Приёмный акт' and snap['extra_fields'][0]['value']=='55'
    assert o['id'] in [x['id'] for x in ok(eng.get('/api/orders?extra_field=other:diagonal&extra_value=55'))]
    o=ok(eng.patch(url,json={'version':o['version'],'equipment_type':''}))
    assert o['equipment_type'] is None and o['intake_details'][0]['value']=='55'
    assert ok(eng.get('/api/documents/'+str(r['document_id'])))['snapshot']==snap
