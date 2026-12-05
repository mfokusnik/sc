from uuid import uuid4
from datetime import date
from test_workflows import ok

def test_alternative_inbox_and_unblocked_purchase(env):
    make,_=env
    admin=make(); engineer=make('engineer'); buyer=make('buyer'); reception=make('reception')
    o=ok(engineer.post('/api/orders',json={'name':'Клиент','phone':'89001112233','category':'laptop','device':'Ноутбук','issue':'HDD'}),201)['order']
    path='/api/orders/'+str(o['id'])
    o=ok(engineer.post(path+'/parts',json={'version':o['version'],'title':'HDD 500 GB','estimated':100000,'status':'requested'}),201)
    part=o['parts'][0];pp='/api/parts/'+str(part['id'])
    part=ok(admin.patch(pp,json={'version':part['version'],'status':'approved'}))
    proposal={'version':part['version'],'title':'SSD 500 GB','estimated':150000,'supplier':'Магазин','note':'Подходит SATA'}
    a=ok(buyer.post(pp+'/alternatives',json=proposal),201)
    assert a['state']=='pending'
    assert ok(engineer.get('/api/notifications'))['items'][0]['kind']=='alternative_requested'
    n=ok(engineer.get('/api/notifications'))['items'][0]
    assert reception.post('/api/notifications/'+str(n['id'])+'/read').status_code==404
    assert buyer.get(path).status_code==403
    assert ok(buyer.get(pp+'/alternatives'))[0]['title']=='SSD 500 GB'
    assert 'Клиент' not in buyer.get(pp+'/alternatives').text
    p=ok(admin.get('/api/parts'))[0]
    decision=pp+'/alternatives/'+str(a['id'])+'/decision'
    assert buyer.post(decision,json={'version':p['version'],'decision':'accepted'}).status_code==403
    assert reception.post(decision,json={'version':p['version'],'decision':'accepted'}).status_code==403
    accepted=ok(engineer.post(decision,json={'version':p['version'],'decision':'accepted','note':'Клиент согласен'}))
    assert accepted['state']=='accepted' and accepted['original']['title']=='HDD 500 GB'
    assert ok(buyer.get('/api/notifications'))['items'][0]['kind']=='alternative_accepted'
    ok(engineer.post('/api/notifications/'+str(n['id'])+'/read'))
    assert ok(engineer.get('/api/notifications'))['unread']==0
    p=ok(admin.get('/api/parts'))[0];assert p['title']=='SSD 500 GB' and p['estimated']==150000
    a2=ok(buyer.post(pp+'/alternatives',json={**proposal,'version':p['version'],'title':'SSD 1 TB'}),201)
    p=ok(admin.get('/api/parts'))[0]
    # Management can purchase a different part without waiting for a decision.
    p=ok(admin.patch(pp,json={'version':p['version'],'status':'purchased','actual':160000,'purchased_title':'SSD другой модели'}))
    assert p['status']=='purchased' and p['title']=='SSD другой модели'
    history=ok(buyer.get(pp+'/alternatives'))
    assert history[0]['id']==a2['id'] and history[0]['state']=='superseded'
    assert engineer.post(pp+'/alternatives/'+str(a2['id'])+'/decision',json={'version':p['version'],'decision':'accepted'}).status_code==409
    ok(buyer.patch(pp,json={'version':p['version'],'status':'delivered'}))
    assert ok(engineer.get('/api/notifications'))['items'][0]['kind']=='part_delivered'

def test_sale_warranty_document_stock_idempotency(env):
    make,_=env;admin=make();engineer=make('engineer');buyer=make('buyer')
    p=ok(admin.post('/api/showcase',json={'title':'Ноутбук T480','condition':'used','price':2500000,'quantity':1,'sku':'T480'}),201)
    url='/api/showcase/'+str(p['id'])+'/sales'
    data={'version':p['version'],'request_key':str(uuid4()),'name':'Иванов','phone':'89001234567','quantity':1,'unit_price':2400000,'serial':'SN-123','warranty_months':6}
    assert buyer.post(url,json=data).status_code==403
    sale=ok(engineer.post(url,json=data),201)
    assert sale['number']=='П-000001' and sale['total']==2400000 and sale['warranty_months']==6
    assert ok(engineer.post(url,json=data),201)['id']==sale['id']
    assert engineer.post(url,json={**data,'request_key':str(uuid4())}).status_code==409
    assert ok(engineer.get('/api/showcase'))['total']==0
    for q in (sale['number'],'SN-123','89001234567','T480'):
        assert ok(engineer.get('/api/sales',params={'q':q}))['items'][0]['id']==sale['id']
    assert ok(engineer.get('/api/sales',params={'client_id':sale['client_id']}))['total']==1
    assert buyer.get('/api/sales').status_code==403
    assert buyer.get('/print/sale/'+str(sale['id'])).status_code==403
    response=engineer.get('/print/sale/'+str(sale['id']))
    assert response.status_code==200 and 'SN-123' in response.text and '6 мес.' in response.text
    item=ok(admin.get('/api/showcase?availability=out'))['items'][0]
    body={k:v for k,v in item.items() if k!='id'}
    ok(admin.put('/api/showcase/'+str(p['id']),json={**body,'title':'Новое название','price':100000}))
    old=ok(engineer.get('/api/sales/'+str(sale['id'])))
    assert old['snapshot']['product']['title']=='Ноутбук T480' and old['total']==2400000
