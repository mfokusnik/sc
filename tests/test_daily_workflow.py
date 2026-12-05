from sqlalchemy import select
from app.models import Order, User

def intake(c,**kwargs):
    r=c.post('/api/orders',json={'name':'Тест','phone':'89001234567','category':'pc','device':'ПК','issue':'Не работает',**kwargs})
    assert r.status_code==201,r.text
    return r.json()['order']

def test_unchanged_inactive_assignee_and_unknown_estimate(env):
    make,factory=env
    admin=make();o=intake(admin)
    assert o['has_estimate'] is False and o['total']==0
    with factory.begin() as db:
        u=db.scalar(select(User).where(User.login=='engineer'))
        u.active=False
        db.get(Order,o['id']).assignee_id=u.id
        uid=u.id
    path='/api/orders/'+str(o['id'])
    o=admin.get(path).json()
    assert o['assignee_name']=='engineer' and not o['assignee_active']
    r=admin.patch(path,json={'version':o['version'],'internal_note':'Проверено','assignee_id':uid})
    assert r.status_code==200,r.text
    assert r.json()['assignee_id']==uid
    other=intake(admin)
    assert admin.patch('/api/orders/'+str(other['id']),json={'version':other['version'],'assignee_id':uid}).status_code==422
    o=r.json()
    r=admin.post(path+'/lines',json={'version':o['version'],'title':'Гарантийная работа','unit_price':0,'qty':1})
    assert r.status_code==201,r.text
    assert r.json()['has_estimate'] is True and r.json()['total']==0

def test_archive_scope_is_respected_with_control_queue_and_old_number(env):
    make,factory=env;admin=make()
    a=intake(admin);b=intake(admin)
    with factory.begin() as db:
        x=db.get(Order,a['id']);x.archived=True;x.attributes={'legacy_number':'refill:1456'}
        y=db.get(Order,b['id']);y.attributes={'legacy_number':'refill:789'}
    for scope,expected in [('active',[b['id']]),('archived',[a['id']])]:
        r=admin.get('/api/orders',params={'scope':scope,'queue':'storage-missing'})
        assert r.status_code==200,r.text
        assert [x['id'] for x in r.json()]==expected
        s=admin.get('/api/order-summary',params={'scope':scope,'queue':'storage-missing'})
        assert sum(s.json().values())==1
    r=admin.get('/api/orders',params={'q':'#refill:1456'})
    assert [x['id'] for x in r.json()]==[a['id']] and r.json()[0]['archived']
