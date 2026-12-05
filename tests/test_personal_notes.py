from fastapi.testclient import TestClient
from app.main import app
from test_workflows import ok, intake

BASE='/api/personal'

def test_private_bookmarks_and_live_order_status(env):
    make,_=env
    a=make('engineer');b=make('reception');admin=make();buyer=make('buyer')
    order=intake(a)['order'];refill=intake(a,'cartridge','HP 85A')['order']
    assert TestClient(app).get(BASE+'/bookmarks').status_code==401
    for o in (order,refill):
        ok(a.put(BASE+'/bookmarks/'+str(o['id'])))
        ok(a.put(BASE+'/bookmarks/'+str(o['id'])))
    saved=ok(make('engineer').get(BASE+'/bookmarks'))
    assert {r['id'] for r in saved}=={order['id'],refill['id']}
    assert {r['category'] for r in saved}=={'pc','cartridge'}
    assert ok(b.get(BASE+'/bookmarks'))==[]
    assert ok(admin.get(BASE+'/bookmarks'))==[]
    assert buyer.put(BASE+'/bookmarks/'+str(order['id'])).status_code==403
    updated=ok(a.patch('/api/orders/'+str(order['id']),json={'version':order['version'],'status':'diagnostics'}))
    assert next(r for r in ok(a.get(BASE+'/bookmarks')) if r['id']==order['id'])['status']==updated['status']
    ok(b.delete(BASE+'/bookmarks/'+str(order['id'])))
    assert len(ok(a.get(BASE+'/bookmarks')))==2
    ok(a.delete(BASE+'/bookmarks/'+str(order['id'])))
    assert len(ok(a.get(BASE+'/bookmarks')))==1
    assert ok(a.get('/api/orders/'+str(order['id'])))['version']==updated['version']

def test_notebook_privacy_and_dynamic_links(env):
    make,_=env
    a=make('engineer');admin=make();buyer=make('buyer')
    order=intake(a)['order']
    staff=ok(a.get(BASE+'/references?kind=staff&q=engineer'))[0]
    client=ok(a.get(BASE+'/references?kind=client&q=Александр'))[0]
    ref=ok(a.get(BASE+'/references?kind=order&q='+str(order['id'])))[0]
    p=ok(admin.post('/api/prices',json={'category':'pc','title':'Чистка тестовая','price':100000,'line_kind':'labor'}),201)
    service=ok(a.get(BASE+'/references?kind=service&q=Чистка'))[0]
    assert service['id']==p['id'] and 'cost' not in service
    refs=[{'kind':x['kind'],'id':x['id']} for x in (staff,client,ref,service)]
    payload={'title':'Следующая смена','body':'Проверить вентилятор','refs':refs,'pinned':True,'done':False}
    n=ok(a.post(BASE+'/notes',json=payload),201);path=BASE+'/notes/'+str(n['id'])
    assert len(n['refs'])==4 and n['pinned']
    assert ok(make('engineer').get(BASE+'/notes'))[0]['id']==n['id']
    assert ok(admin.get(BASE+'/notes'))==[]
    assert admin.put(path,json={**payload,'version':n['version']}).status_code==404
    assert buyer.delete(path+'?version='+str(n['version'])).status_code==404
    assert ok(buyer.get(BASE+'/references?kind=order'))==[]
    assert buyer.post(BASE+'/notes',json=payload).status_code==422
    assert a.post(BASE+'/notes',json={'title':'','body':'','refs':[]}).status_code==422
    edited=ok(a.put(path,json={**payload,'version':n['version'],'done':True}))
    assert edited['done'] and edited['version']>n['version']
    assert a.put(path,json={**payload,'version':n['version']}).status_code==409
    assert not ok(a.get('/api/notifications'))['items']
    ok(a.patch('/api/orders/'+str(order['id']),json={'version':order['version'],'device':'Уточнённая модель'}))
    current=ok(a.get(BASE+'/notes'))[0]
    assert 'Уточнённая модель' in next(r['label'] for r in current['refs'] if r['kind']=='order')
    ok(a.delete(path+'?version='+str(current['version'])))
    assert ok(a.get(BASE+'/notes'))==[]
