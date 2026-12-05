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


def test_paginated_order_sort_exact_search_and_bounded_queries(env):
    from app.models import Client,OrderLine
    from sqlalchemy import event
    from datetime import datetime,timedelta
    make,factory=env;admin=make()
    with factory.begin() as db:
        uid=db.scalar(select(User.id).where(User.login=='admin'))
        c=Client(name='Один клиент',phone='89001234567',phone_key='79001234567');db.add(c);db.flush()
        orders=[]
        for n in range(110):
            o=Order(client_id=c.id,created_by=uid,assignee_id=uid,category='pc',device=f'ПК {n:03d}',issue='Тест',created_at=datetime(2025,1,1)+timedelta(days=n))
            db.add(o);orders.append(o)
        db.flush()
        first=orders[0].id;last=orders[-1].id
        orders[0].attributes={'legacy_number':'789123'}
        orders[-1].device='Совпадение 789123'
        db.add(OrderLine(order_id=first,title='Дорогой ремонт',qty=1,unit_price=200000))
        db.add(OrderLine(order_id=last,title='Бесплатная работа',qty=1,unit_price=0))
    assert admin.get('/api/orders',params={'sort':'oldest','limit':10}).json()[0]['id']==first
    assert admin.get('/api/orders',params={'sort':'recent','limit':10}).json()[0]['id']==last
    assert admin.get('/api/orders',params={'sort':'total_high','limit':10}).json()[0]['id']==first
    assert admin.get('/api/orders',params={'sort':'total_low','limit':10}).json()[0]['id']==last
    assert admin.get('/api/orders',params={'sort':'oldest','offset':100,'limit':100}).json()[-1]['id']==last
    assert admin.get('/api/orders',params={'q':'789123','limit':1}).json()[0]['id']==first
    statements=[]
    engine=factory.kw['bind']
    def count(*args):statements.append(args[2])
    event.listen(engine,'before_cursor_execute',count)
    try:
        r=admin.get('/api/orders',params={'limit':100})
        assert r.status_code==200 and len(r.json())==100
        assert len(statements)<=10, len(statements)
    finally:event.remove(engine,'before_cursor_execute',count)


def test_client_directory_sort_covers_all_pages(env):
    make,factory=env;admin=make()
    from app.models import Client
    with factory.begin() as db:
        db.add_all([Client(name=f'Клиент {n:03d}',phone='',phone_key='') for n in range(60)])
    r=admin.get('/api/client-directory',params={'sort':'name','offset':50,'limit':50})
    assert r.status_code==200,r.text
    assert r.json()['total']==60 and r.json()['items'][0]['name']=='Клиент 050'


def test_attention_queues_scope_and_stale_activity(env):
    from datetime import timedelta
    from app.models import now
    make,factory=env;admin=make()
    old=intake(admin,device='Давно без изменений')
    archived=intake(admin,device='Архивная заявка')
    recent=intake(admin,device='Свежая заявка')
    ready=intake(admin,device='Готовая заявка')
    issued=intake(admin,device='Выданная заявка')
    with factory.begin() as db:
        for entry,status,age in [(old,'repair',4),(archived,'diagnostics',4),(recent,'received',1),(ready,'ready',4),(issued,'issued',4)]:
            o=db.get(Order,entry['id'])
            o.status=status;o.updated_at=now()-timedelta(days=age)
            o.archived=entry['id']==archived['id']
    for scope,expected in [('active',[old['id']]),('archived',[archived['id']]),('all',[old['id'],archived['id']])]:
        r=admin.get('/api/operations/queues',params={'scope':scope})
        assert r.status_code==200,r.text
        assert r.json()['stale']==len(expected)
        params={'scope':scope,'queue':'stale'}
        rows=admin.get('/api/orders',params=params)
        assert rows.status_code==200,rows.text
        assert sorted(x['id'] for x in rows.json())==sorted(expected)
        assert sum(admin.get('/api/order-summary',params=params).json().values())==len(expected)
    assert make('buyer').get('/api/operations/queues',params={'scope':'active'}).status_code==403


def test_backup_publishes_only_after_success(tmp_path,monkeypatch):
    from scripts import backup
    import subprocess
    import pytest
    directory=tmp_path/'backups'
    calls=[]
    def fake(*args,**kwargs):
        calls.append(args[0])
        if args[0]=='pg_dump':kwargs['stdout'].write(b'PGDMP-test')
        else:assert kwargs['stdin'].read()==b'PGDMP-test'
    monkeypatch.setattr(backup,'compose',fake)
    path=backup.create_backup(directory)
    assert calls==['pg_dump','pg_restore']
    assert path.read_bytes()==b'PGDMP-test'
    assert list(directory.iterdir())==[path]
    def fail(*args,**kwargs):
        if args[0]=='pg_dump':kwargs['stdout'].write(b'partial')
        raise subprocess.CalledProcessError(1,args)
    monkeypatch.setattr(backup,'compose',fail)
    with pytest.raises(subprocess.CalledProcessError):backup.create_backup(directory)
    assert list(directory.iterdir())==[path]
    def fail_check(*args,**kwargs):
        if args[0]=='pg_dump':kwargs['stdout'].write(b'invalid')
        else:raise subprocess.CalledProcessError(1,args)
    monkeypatch.setattr(backup,'compose',fail_check)
    with pytest.raises(subprocess.CalledProcessError):backup.create_backup(directory)
    assert list(directory.iterdir())==[path]
