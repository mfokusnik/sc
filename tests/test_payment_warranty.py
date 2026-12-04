from datetime import date
from app.domain import warranty_until
from test_workflows import intake, ok


def test_manual_payment_and_individual_warranty(env):
    make,_=env; admin=make(); engineer=make('engineer'); receptionist=make('reception'); buyer=make('buyer')
    o=intake(admin,category='laptop',device='Ноутбук')['order']; path=f'/api/orders/{o["id"]}'
    assert o['paid_at'] is None and o['issued_on'] is None
    for title,months in [('Матрица',3),('Работа',6),('Новая деталь',24)]:
        o=ok(engineer.post(path+'/lines',json={'version':o['version'],'title':title,'unit_price':10000,'warranty_months':months}),201)
    lid=o['lines'][0]['id']; wp=f'{path}/lines/{lid}/warranty'
    assert buyer.patch(wp,json={'version':o['version'],'months':12}).status_code==403
    assert buyer.patch(path+'/payment',json={'version':o['version'],'paid':True}).status_code==403
    assert engineer.patch(wp,json={'version':o['version'],'months':0}).status_code==422
    old=o['version']; o=ok(receptionist.patch(wp,json={'version':old,'months':12}))
    assert engineer.patch(path+'/payment',json={'version':old,'paid':True}).status_code==409
    o=ok(engineer.patch(path+'/payment',json={'version':o['version'],'paid':True})); assert o['paid_by_name']=='engineer' and o['paid_total']==30000
    assert o['paid_at'] and o['version']>old
    repeat=ok(engineer.patch(path+'/payment',json={'version':o['version'],'paid':True})); assert repeat['version']==o['version']
    assert admin.post(path+'/lines',json={'version':o['version'],'title':'Доплата','unit_price':5000}).status_code==422
    assert admin.delete(path+f'/lines/{lid}',params={'version':o['version']}).status_code==422
    assert admin.patch(path,json={'version':o['version'],'status':'cancelled'}).status_code==422
    for target in ('diagnostics','repair','ready','issued'):
        o=ok(receptionist.patch(path,json={'version':o['version'],'status':target}))
    assert o['issued_on'] and all(x['warranty_until'] for x in o['lines'])
    d=ok(admin.post(path+'/documents',json={'version':o['version'],'kind':'completion'}),201)
    snapshot=ok(admin.get('/api/documents/'+str(d['id'])))['snapshot']; assert snapshot['paid_total']==30000
    assert [x['warranty_months'] for x in snapshot['lines']]==[12,6,24]
    assert 'Гарантия' in admin.get('/print/'+str(d['id'])).text
    o=ok(admin.get(path)); o=ok(receptionist.patch(wp,json={'version':o['version'],'months':3}))
    o=ok(receptionist.patch(path+'/payment',json={'version':o['version'],'paid':False})); assert o['paid_at'] is None and o['paid_total'] is None
    assert {x['kind'] for x in o['history']} >= {'payment.confirmed','payment.corrected','warranty.updated'}
    assert ok(admin.get('/api/documents/'+str(d['id'])))['snapshot']==snapshot
    assert ok(admin.get(f'/api/client-directory/{o["client"]["id"]}'))['orders'][0]['paid_at'] is None


def test_warranty_calendar():
    assert warranty_until(date(2024,1,31),1)=='2024-02-29'
    assert warranty_until(date(2024,2,29),12)=='2025-02-28'
    assert warranty_until(None,12) is None
    assert warranty_until(date(2024,1,31),None) is None
