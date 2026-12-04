from sqlalchemy import select
from app.models import User, PartRequest
from test_workflows import ok, intake


def test_handoff_and_recommendation(env):
    make, factory = env
    admin, reception, engineer, buyer = [make(r) for r in ('admin','reception','engineer','buyer')]
    director_id = ok(admin.post('/api/users',json={'login':'director','name':'Директор','password':'test-password-123','roles':['director']}),201)['id']
    director=make('director')
    with factory() as db:
        engineer_id=db.scalar(select(User.id).where(User.login=='engineer'))
        buyer_id=db.scalar(select(User.id).where(User.login=='buyer'))
    assert [x['id'] for x in ok(reception.get('/api/assignees'))]==[engineer_id]
    order=intake(reception,device='Lenovo ThinkPad T14')['order']; base=f'/api/orders/{order["id"]}'
    assert reception.patch(base,json={'version':order['version'],'assignee_id':buyer_id}).status_code==422
    order=ok(reception.patch(base,json={'version':order['version'],'assignee_id':engineer_id}))
    assert ok(engineer.get('/api/orders?assignment=mine'))[0]['id']==order['id']
    assert ok(engineer.get('/api/order-summary?assignment=mine'))['received']==1
    assert ok(reception.get('/api/orders?assignment=unassigned'))==[]
    order=ok(engineer.post(base+'/parts',json={'version':order['version'],'title':'Вентилятор','note':'FRU 5F10','status':'recommended','qty':2,'estimated':90000}),201)
    part=order['parts'][0]; pid=part['id']; path=f'/api/parts/{pid}'
    assert ok(buyer.get('/api/parts'))==[]
    assert ok(director.get('/api/parts'))[0]['status']=='recommended'
    assert director.patch(path,json={'version':part['version'],'status':'approved'}).status_code==403
    assert buyer.post(base+f'/parts/{pid}/submit',json={'version':part['version']}).status_code==403
    order=ok(engineer.post(base+f'/parts/{pid}/submit',json={'version':part['version']})); part=order['parts'][0]
    assert engineer.post(base+f'/parts/{pid}/submit',json={'version':1}).status_code==409
    row=ok(buyer.get('/api/parts'))[0]
    assert row['device']=='Lenovo ThinkPad T14' and row['requested_by']=='engineer' and 'client' not in row
    assert buyer.patch(path,json={'version':part['version'],'payment':'paid'}).status_code==422
    assert buyer.patch(path,json={'version':part['version'],'status':'approved'}).status_code==403
    part=ok(director.patch(path,json={'version':part['version'],'status':'approved'}))
    part=ok(buyer.patch(path,json={'version':part['version'],'status':'purchased','actual':89000,'payment':'paid','supplier':'Магазин'}))
    part=ok(buyer.patch(path,json={'version':part['version'],'status':'delivered'}))
    assert ok(engineer.get(base))['parts'][0]['status']=='delivered'
    assert director.get('/api/users').json()[0].keys()=={'id','name'}


def test_old_pending_part_remains_visible(env):
    make,factory=env; e=make('engineer'); b=make('buyer'); o=intake(e)['order']
    with factory.begin() as db:
        uid=db.scalar(select(User.id).where(User.login=='engineer'))
        db.add(PartRequest(order_id=o['id'],created_by=uid,title='Старый запрос',status='approved'))
        db.flush()
        db.add_all(PartRequest(order_id=o['id'],created_by=uid,title=f'Архив {i}',status='delivered') for i in range(310))
    rows=ok(b.get('/api/parts')); assert len(rows)==311 and rows[-1]['title']=='Старый запрос'


def test_staff_roles_and_session_revocation(env):
    make,factory=env; a=make(); e=make('engineer'); o=intake(e)['order']; base=f'/api/orders/{o["id"]}'
    uid=ok(e.get('/api/me'))['user']['id']; aid=ok(a.get('/api/me'))['user']['id']
    o=ok(a.patch(base,json={'version':o['version'],'assignee_id':uid}))
    change={'name':'Инженер','roles':['reception'],'active':True}
    assert a.patch(f'/api/users/{uid}',json=change).status_code==422
    assert e.patch(f'/api/users/{uid}',json=change).status_code==403
    assert a.patch(f'/api/users/{aid}',json=change).status_code==422
    ok(a.patch(base,json={'version':o['version'],'assignee_id':None}))
    ok(a.patch(f'/api/users/{uid}',json=change)); assert e.get('/api/me').status_code==401
    assert ok(make('engineer').get('/api/me'))['user']['roles']==['reception']


def test_ordered_and_paid_are_independent(env):
    make,_=env; admin,eng,buyer=[make(r) for r in ('admin','engineer','buyer')]
    o=intake(eng)['order']; base=f'/api/orders/{o["id"]}'
    o=ok(eng.post(base+'/parts',json={'version':o['version'],'title':'Кабель','qty':2,'estimated':20000}),201)
    p=o['parts'][0]; path=f'/api/parts/{p["id"]}'
    assert buyer.patch(path,json={'version':p['version'],'status':'ordered'}).status_code==422
    p=ok(admin.patch(path,json={'version':p['version'],'status':'approved'}))
    p=ok(buyer.patch(path,json={'version':p['version'],'status':'ordered','payment':'paid','supplier':'Поставщик'}))
    assert p['actual'] is None and p['payment']=='paid' and p['status']=='ordered'
    assert buyer.patch(path,json={'version':p['version'],'status':'cancelled'}).status_code==422
    assert buyer.patch(path,json={'version':p['version'],'status':'purchased'}).status_code==422
    p=ok(buyer.patch(path,json={'version':p['version'],'status':'purchased','actual':19000}))
    assert p['payment']=='paid'
    p=ok(buyer.patch(path,json={'version':p['version'],'status':'delivered'}))
    assert ok(eng.get(base))['parts'][0]['status']=='delivered'
