from datetime import datetime,timedelta,timezone
from sqlalchemy import select
from test_workflows import intake,ok
from app.models import Order,OrderPayment,User
from app.domain import business_date

def test_advance_before_estimate_and_remaining_payment(env):
    make,factory=env;a=make();e=make('engineer')
    x=intake(a);o=x['order'];path='/api/orders/'+str(o['id'])
    def payment(o,amount,kind='receipt',note='',client=e):
        return client.post(path+'/payments',json={'version':o['version'],'amount':amount,'kind':kind,'method':'cash','note':note})
    o=ok(payment(o,200000))
    assert o['payment']['received']==200000 and o['payment']['remaining'] is None and o['paid_at'] is None
    o=ok(e.post(path+'/lines',json={'version':o['version'],'title':'Ремонт','unit_price':610000}),201)
    assert o['payment']['remaining']==410000
    assert payment(o,410001).status_code==422
    assert e.patch(path,json={'version':o['version'],'status':'cancelled'}).status_code==422
    assert payment(o,100,client=make('buyer')).status_code==403
    stale=o['version']
    o=ok(e.patch(path+'/payment',json={'version':stale,'paid':True}))
    assert o['paid_at'] and o['paid_total']==610000 and o['payment']['remaining']==0
    assert sorted(p['amount'] for p in o['payments'])==[200000,410000]
    assert e.patch(path+'/payment',json={'version':stale,'paid':True}).status_code==409
    again=ok(e.patch(path+'/payment',json={'version':o['version'],'paid':True}))
    assert again['payments']==o['payments']
    doc=ok(e.post(path+'/documents',json={'version':o['version'],'kind':'estimate'}),201)
    snap=ok(e.get('/api/documents/'+str(doc['id'])))['snapshot']
    assert snap['payment']['received']==610000
    o=ok(e.get(path))
    assert payment(o,100,'refund').status_code==422
    o=ok(payment(o,100000,'refund','Фактически возвращено'))
    assert o['paid_at'] is None and o['payment']['remaining']==100000
    assert ok(e.get('/api/documents/'+str(doc['id'])))['snapshot']==snap
    with factory() as db:today=business_date(db)
    report=ok(a.get('/api/daily-report',params={'start':today,'end':today}))
    assert report['rows'][0]['repair']==510000
    assert ok(a.get('/api/analytics',params={'start':today,'end':today}))['current']['paid_total']==510000

def test_old_dated_payment_is_not_duplicated(env):
    make,factory=env;a=make()
    o=intake(a)['order'];path='/api/orders/'+str(o['id'])
    o=ok(a.post(path+'/lines',json={'version':o['version'],'title':'Ремонт','unit_price':100000}),201)
    with factory.begin() as db:
        row=db.get(Order,o['id']);row.paid_at=datetime.now(timezone.utc).replace(tzinfo=None)-timedelta(days=1);row.paid_total=100000
        row.paid_by=db.scalar(select(User.id).where(User.login=='admin'))
    o=ok(a.get(path))
    assert o['payment']['received']==100000 and len(o['payments'])==1
    o=ok(a.post(path+'/payments',json={'version':o['version'],'amount':20000,'kind':'correction','note':'Ошибка суммы'}))
    assert o['payment']['received']==80000 and o['payment']['remaining']==20000
    assert sorted(p['amount'] for p in o['payments'])==[-20000,100000]
    with factory() as db:assert len(list(db.scalars(select(OrderPayment).where(OrderPayment.order_id==o['id']))))==2

def test_advance_covers_new_estimate_without_duplicate(env):
    make,_=env;a=make()
    o=intake(a)['order'];path='/api/orders/'+str(o['id'])
    o=ok(a.post(path+'/payments',json={'version':o['version'],'amount':100000}))
    o=ok(a.post(path+'/lines',json={'version':o['version'],'title':'Ремонт','unit_price':100000}),201)
    assert o['payment']['remaining']==0 and not o['paid_at']
    o=ok(a.patch(path+'/payment',json={'version':o['version'],'paid':True}))
    assert o['paid_total']==100000 and len(o['payments'])==1
