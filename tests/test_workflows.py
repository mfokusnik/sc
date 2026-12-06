from io import BytesIO
from PIL import Image
from fastapi.testclient import TestClient
from app.main import app
from app.domain import phone_key, applicable
from app.models import CommercialRule

def ok(r,code=200):
    assert r.status_code==code,r.text
    return r.json()
def intake(c,category='pc',device='Чёрный системный блок'):
    return ok(c.post('/api/orders',json={'name':'Александр','phone':'8 (900) 000-00-01','category':category,'device':device,'issue':'Гудит'}),201)
def price(c,**kwargs):
    return ok(c.post('/api/prices',json={'category':'cartridge','model':'HP 85A','aliases':['CE285A'],'title':'Заправка','price':65000,'cost':20000,**kwargs}),201)
def img():
    b=BytesIO();Image.new('RGB',(32,32),'white').save(b,'PNG');return b.getvalue()

def test_auth_csrf_and_roles(env):
    make,_=env; anonymous=TestClient(app)
    assert anonymous.get('/api/orders').status_code==401
    a=make(); assert a.post('/api/logout',headers={'X-CSRF-Token':'bad'}).status_code==403
    assert a.post('/api/logout',headers={'Origin':'https://evil.example'}).status_code==403
    buyer=make('buyer'); assert buyer.get('/api/orders').status_code==403
    assert buyer.get('/api/settings').status_code==403
    assert buyer.get('/api/parts').status_code==200
    eng=make('engineer'); assert eng.get('/api/rules').status_code==403
    assert eng.get('/api/users').json()[0].keys()=={'id','name'}
    ok(a.post('/api/logout')); assert a.get('/api/me').status_code==401

def test_intake_search_and_print(env):
    make,_=env;c=make(); x=intake(c); o=x['order']; did=x['document_id']
    assert o['diagnosis_fee']==50000 and o['version']==1
    assert ok(c.get('/api/clients?q=79000000001'))[0]['id']==o['client']['id']
    assert ok(c.get('/api/orders?q=%23'+str(o['id'])))[0]['id']==o['id']
    d=ok(c.get(f'/api/documents/{did}')); assert d['snapshot']['device']==o['device']; assert len(d['digest'])==64
    p=c.get(f'/print/{did}?auto=1'); assert p.status_code==200 and 'data:image/png;base64' in p.text and 'window.print' in p.text
    assert c.get('/print/999').status_code==404
    assert c.post('/api/orders',json={'category':'pc','device':'x','issue':'x'}).status_code==422

def test_price_alias_snapshot_discount_and_version(env):
    make,_=env;c=make(); e=make('engineer'); p=price(c); paper=price(c,title='Бумага',price=20000,cost=9000,model='A4',aliases=[])
    assert 'cost' not in ok(e.get('/api/prices?q=CE285A'))[0]
    o=intake(e,'cartridge','CE285A')['order']; oid=o['id']; base=f'/api/orders/{oid}'
    o=ok(e.post(base+'/lines',json={'version':o['version'],'price_item_id':p['id']}),201); assert o['total']==65000
    assert e.post(base+'/lines',json={'version':1,'price_item_id':p['id']}).status_code==409
    r=ok(c.post('/api/rules',json={'name':'Пакет','category':'cartridge','message':'Предложить бумагу','min_total':50000,'item_id':paper['id'],'discount':20000}),201)
    o=ok(e.get(base)); assert o['suggestions'][0]['id']==r['id']
    o=ok(e.post(base+'/rules/'+str(r['id']),json={'version':o['version']})); assert o['total']==65000 and o['lines'][1]['discount']==20000
    assert e.post(base+'/rules/'+str(r['id']),json={'version':o['version']}).status_code==422
    d=ok(e.post(base+'/documents',json={'version':o['version'],'kind':'estimate'}),201)
    values={k:v for k,v in p.items() if k!='id'}; values['price']=90000; ok(c.put('/api/prices/'+str(p['id']),json=values))
    assert ok(e.get(base))['total']==65000
    snap=ok(e.get('/api/documents/'+str(d['id'])))['snapshot']; assert snap['total']==65000 and 'unit_cost' not in snap['lines'][0]
    assert e.get(base).json()['lines'][0].get('unit_cost') is None

def test_status_concurrency_and_closed(env):
    make,_=env;a=make();b=make('engineer');o=intake(a)['order']; path='/api/orders/'+str(o['id'])
    assert a.patch(path,json={'version':1,'status':'unknown'}).status_code==422
    o=ok(a.patch(path,json={'version':1,'status':'diagnostics','diagnosis':'Вентилятор'})); assert o['version']==2
    assert b.patch(path,json={'version':1,'diagnosis':'Перезапись'}).status_code==409
    for target in ('repair','ready','issued'):
        o=ok(a.patch(path,json={'version':o['version'],'status':target}))
    assert a.post(path+'/lines',json={'version':o['version'],'title':'Недопустимо','unit_price':100}).status_code==422
    o=ok(b.patch(path,json={'version':o['version'],'serial_number':'NEW-IMEI','device':'Исправленная модель','issue':'Исправленная жалоба','kit':'Кабель','condition':'Царапины'}))
    assert o['status']=='issued' and o['device']=='Исправленная модель' and o['attributes']['serial_number']=='NEW-IMEI'
    change=next(h['detail'] for h in o['history'] if h['kind']=='order.updated' and 'serial_number' in h['detail'])
    assert change['serial_number']==['','NEW-IMEI'] and change['device']==['Чёрный системный блок','Исправленная модель']
    o=ok(a.patch(path,json={'version':o['version'],'status':'received'}))
    assert o['status']=='received' and o['issued_on'] is None
    o=ok(a.patch(path,json={'version':o['version'],'status':'issued'}))
    assert o['status']=='issued' and o['issued_on']
    label=a.get(f"/print/label/{o['id']}")
    assert label.status_code==200 and 'data:image/png;base64' in label.text and 'Исправленная модель' in label.text
    assert make('buyer').get(f"/print/label/{o['id']}").status_code==403
    assert b.get('/api/system/backup-status').status_code==403
    assert b.get('/api/system/backup').status_code==403


def test_procurement(env):
    make,_=env;a=make();e=make('engineer');b=make('buyer');o=intake(e)['order']; path='/api/orders/'+str(o['id'])
    o=ok(e.post(path+'/parts',json={'version':o['version'],'title':'Вентилятор','qty':1,'estimated':10000}),201);p=o['parts'][0];pp='/api/parts/'+str(p['id'])
    assert b.patch(pp,json={'version':p['version'],'status':'approved'}).status_code==403
    p=ok(a.patch(pp,json={'version':p['version'],'status':'approved'}))
    assert b.patch(pp,json={'version':p['version'],'status':'purchased'}).status_code==422
    p=ok(b.patch(pp,json={'version':p['version'],'status':'purchased','actual':12000,'payment':'paid'})); assert p['payment']=='paid'
    assert b.patch(pp,json={'version':1,'status':'delivered'}).status_code==409
    p=ok(b.patch(pp,json={'version':p['version'],'status':'delivered'})); assert ok(e.get(path))['parts'][0]['status']=='delivered'
    assert 'client' not in ok(b.get('/api/parts'))[0]

def test_scan_and_document_version(env):
    make,_=env;c=make();a=intake(c);b=intake(c);o=a['order'];base=f'/api/orders/{o["id"]}'; did=a['document_id']
    assert c.post(base+'/attachments',data={'kind':'signed_scan','document_id':b['document_id']},files={'file':('x.png',img(),'image/png')}).status_code==422
    assert c.post(base+'/attachments',data={'kind':'signed_scan','document_id':did},files={'file':('x.png',b'<script>','image/png')}).status_code==422
    scan=ok(c.post(base+'/attachments',data={'kind':'signed_scan','document_id':did},files={'file':('x.png',img(),'image/png')}),201)
    assert c.get('/api/attachments/'+str(scan['id'])).content==img()
    d=ok(c.get('/api/documents/'+str(did))); digest=d['digest']
    org=ok(c.get('/api/settings'));org['name']='Новое имя';ok(c.put('/api/settings',json=org))
    d2=ok(c.post(base+'/documents',json={'kind':'intake','version':o['version']}),201);assert d2['revision']==2
    assert ok(c.get('/api/documents/'+str(did)))['digest']==digest
    assert ok(c.get('/api/documents/'+str(d2['id'])))['snapshot']['organization']['name']=='Новое имя'
    buyer=make('buyer');assert buyer.get('/api/attachments/'+str(scan['id'])).status_code==403

def test_websocket_auth(env):
    make,_=env;c=make()
    with c.websocket_connect('/ws',headers={'origin':'http://testserver'}) as ws:
        assert ws.receive_json()['type']=='connected'
        intake(c);ws.send_text('check');assert ws.receive_json()['type']=='changed'

def test_rule_period():
    r=CommercialRule(active=True,category='printer',starts='2026-12-01',ends='2026-12-31',min_total=10000)
    assert applicable(r,'printer',10000,'2026-12-31')
    assert not applicable(r,'pc',10000,'2026-12-31')
    assert not applicable(r,'printer',10000,'2027-01-01')
    assert not applicable(r,'printer',9999,'2026-12-31')
    assert phone_key('8 (900) 000-00-00')=='79000000000'

def test_order_summary_uses_same_search_and_permissions(env):
    make,_=env; c=make(); b=make('buyer')
    first=intake(c,device='Lenovo T14')['order']; second=intake(c,device='HP LaserJet')['order']
    ok(c.patch(f'/api/orders/{second["id"]}',json={'version':second['version'],'status':'diagnostics'}))
    summary=ok(c.get('/api/order-summary')); assert summary['received']==1 and summary['diagnostics']==1 and sum(summary.values())==2
    for term in ('Lenovo','HP','79000000001',f'#{first["id"]}','не найдено'):
        counts=ok(c.get('/api/order-summary',params={'q':term})); rows=ok(c.get('/api/orders',params={'q':term}))
        assert sum(counts.values())==len(rows)
        assert all(counts[k]==sum(o['status']==k for o in rows) for k in counts)
    assert b.get('/api/order-summary').status_code==403

def test_client_directory_and_history(env):
    make,_=env; a=make(); e=make('engineer'); b=make('buyer')
    first=intake(a)['order']; cid=first['client']['id']
    second=ok(a.post('/api/orders',json={'client_id':cid,'category':'laptop','device':'Ноутбук','issue':'Шум'}),201)['order']
    # Same name and normalized phone now intentionally reuse the original client.
    repeated=intake(a,device='Повторный приём')['order']
    assert repeated['client']['id']==cid
    # A different person with the same phone must remain a separate contact.
    other=ok(a.post('/api/orders',json={'name':'Другой клиент','phone':'8 (900) 000-00-01','category':'printer','device':'Принтер','issue':'Гудит'}),201)['order']
    assert other['client']['id']!=cid
    directory=ok(e.get('/api/client-directory',params={'q':'79000000001','limit':1})); assert directory['total']==2 and len(directory['items'])==1
    history=ok(e.get(f'/api/client-directory/{cid}')); assert history['total']==3 and {r['id'] for r in history['orders']}=={first['id'],second['id'],repeated['id']}
    assert other['id'] not in {r['id'] for r in history['orders']}
    assert ok(e.get(f'/api/client-directory/{cid}',params={'offset':2,'limit':1}))['orders'][0]['id']==first['id']
    assert b.get('/api/client-directory').status_code==403 and b.get(f'/api/client-directory/{cid}').status_code==403
    assert e.get('/api/client-directory/999999').status_code==404

def test_review_fixture_is_real_api_data(env):
    from scripts.review_data import seed_review_data
    make,_=env; a=make()
    ids=seed_review_data(lambda method,path,data: ok(a.request(method,path,json=data),201 if method=='POST' else 200))
    assert len(ids)==12 and len(set(ids))==12
    assert sum(ok(a.get('/api/order-summary')).values())==12
    assert len(ok(a.get('/api/rules')))==2
    assert len(ok(a.get('/api/parts')))==2


def test_intake_facts_correction_preserves_document_and_status(env):
    make,_=env;a=make();e=make('engineer')
    x=intake(a);o=x['order'];path='/api/orders/'+str(o['id']);doc='/api/documents/'+str(x['document_id'])
    before=ok(a.get(doc))
    changed=ok(e.patch(path,json={'version':o['version'],'kit':'Ноутбук, зарядное устройство','condition':'Царапина на крышке'}))
    assert changed['kit']=='Ноутбук, зарядное устройство' and changed['condition']=='Царапина на крышке'
    assert changed['status']==o['status'] and changed['total']==o['total']
    assert ok(a.get(doc))==before
    history=next(h['detail'] for h in changed['history'] if h['kind']=='order.updated' and 'kit' in h['detail'])
    assert history['kit']==[o['kit'],changed['kit']] and history['condition']==[o['condition'],changed['condition']]
    assert a.patch(path,json={'version':o['version'],'kit':'Устаревшая версия'}).status_code==409
