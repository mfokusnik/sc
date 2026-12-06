from uuid import uuid4
from test_workflows import ok

def test_wage_labor_only_both_payment_orders_and_immutable_rates(env):
    make,_=env;admin=make();eng=make('engineer');reception=make('reception');buyer=make('buyer')
    uid=ok(eng.get('/api/me'))['user']['id']
    account='/api/wages/staff/'+str(uid)
    assert eng.get('/api/wages').status_code==403
    assert buyer.get('/api/wages/mine').status_code==403
    assert reception.get('/api/daily-report').status_code==403
    assert eng.put(account+'/rate',json={'percent':50}).status_code==403
    ok(admin.put(account+'/rate',json={'percent':50}))
    def create():
        o=ok(eng.post('/api/orders',json={'name':'Клиент','phone':'89001234567','category':'laptop','device':'Ноутбук','issue':'Экран'}),201)['order']
        url='/api/orders/'+str(o['id'])
        o=ok(eng.patch(url,json={'version':o['version'],'assignee_id':uid,'status':'diagnostics'}))
        for kind,title,price in [('labor','Замена',200000),('part','Матрица',400000),('outsource','Сторонняя пайка',100000),('unclassified','Старая позиция',50000)]:
            o=ok(eng.post(url+'/lines',json={'version':o['version'],'title':title,'unit_price':price,'line_kind':kind}),201)
        return url,o
    def state(url,o,status):return ok(eng.patch(url,json={'version':o['version'],'status':status}))
    def pay(url,o,paid=True):return ok(eng.patch(url+'/payment',json={'version':o['version'],'paid':paid}))
    url,o=create();o=pay(url,o)
    assert ok(eng.get('/api/wages/mine'))['account']['balance']==0
    o=state(url,o,'ready');o=state(url,o,'issued')
    d=ok(eng.get('/api/wages/mine'));assert d['account']['balance']==100000
    assert d['entries'][0]['basis']==200000 and d['entries'][0]['percent']==50
    assert len(ok(eng.get('/api/orders?assignment=accepted')))==1
    assert not ok(reception.get('/api/orders?assignment=accepted'))
    ok(admin.put(account+'/rate',json={'percent':40}))
    assert ok(eng.get('/api/wages/mine'))['account']['balance']==100000
    request=ok(eng.post('/api/wages/requests',json={'amount':40000}),201)
    assert ok(eng.get('/api/wages/mine'))['account']['balance']==100000
    data={'amount':40000,'request_key':str(uuid4()),'request_id':request['id']}
    assert eng.post(account+'/payout',json=data).status_code==403
    assert admin.post(account+'/payout',json=data).status_code==409
    ok(admin.post(f"/api/wages/requests/{request['id']}/approve",json={'amount':40000}))
    p=ok(admin.post(account+'/payout',json=data),201)
    assert ok(admin.post(account+'/payout',json=data),201)['id']==p['id']
    assert ok(eng.get('/api/wages/mine'))['account']['balance']==60000
    o=pay(url,o,False)
    assert ok(eng.get('/api/wages/mine'))['account']['balance']==-40000
    o=pay(url,o)
    assert ok(eng.get('/api/wages/mine'))['account']['balance']==60000
    url2,o2=create();o2=state(url2,o2,'ready');o2=ok(eng.patch(url2+'/payment',json={'version':o2['version'],'paid':True,'issue':True}));assert o2['status']=='issued'
    assert ok(eng.get('/api/wages/mine'))['account']['balance']==140000
    assert len(ok(eng.get('/api/orders?assignment=mine')))==2
    assert eng.get(account).status_code==403
    assert not any(h['kind'].startswith('wage.') for h in ok(reception.get(url2))['history'])

def test_outsource_daily_and_old_unclassified(env):
    make,_=env;admin=make();eng=make('engineer')
    uid=ok(eng.get('/api/me'))['user']['id']
    ok(admin.put('/api/wages/staff/'+str(uid)+'/rate',json={'percent':50}))
    o=ok(eng.post('/api/orders',json={'name':'Клиент','phone':'89001234567','category':'pc','device':'ПК','issue':'Ремонт'}),201)['order']
    url='/api/orders/'+str(o['id'])
    o=ok(eng.patch(url,json={'version':o['version'],'status':'outsource','assignee_id':uid}))
    assert 'ready' in o['next_statuses']
    o=ok(eng.patch(url+'/outsource',json={'version':o['version'],'vendor':'Партнёр','cost':100000,'paid':True,'note':'Срок 2 дня'}))
    o=ok(eng.post(url+'/lines',json={'version':o['version'],'title':'Сторонняя работа','unit_price':150000,'line_kind':'outsource'}),201)
    o=ok(eng.post(url+'/lines',json={'version':o['version'],'title':'Старый тариф','unit_price':50000}),201)
    assert o['lines'][-1]['line_kind']=='unclassified'
    o=ok(eng.patch(url,json={'version':o['version'],'status':'ready'}))
    o=ok(eng.patch(url,json={'version':o['version'],'status':'issued'}))
    o=ok(eng.patch(url+'/payment',json={'version':o['version'],'paid':True}))
    assert ok(eng.get('/api/wages/mine'))['account']['balance']==0
    report=ok(admin.get('/api/daily-report'))
    assert sum(r['repair'] for r in report['rows'])==200000
    assert sum(r['outsource'] for r in report['rows'])==100000
    assert sum(r['difference'] for r in report['rows'])==100000
    detail=ok(admin.get('/api/daily-report/'+str(report['end'])))
    assert any(r.get('order_id')==o['id'] and r['kind']=='Оплата аутсорса' for r in detail['items'])


def test_advance_payout_negative_balance_and_cash_report(env):
    make,factory=env;admin=make();eng=make('engineer')
    uid=ok(eng.get('/api/me'))['user']['id'];path=f'/api/wages/staff/{uid}'
    req=ok(eng.post('/api/wages/requests',json={'amount':50000,'note':'Аванс'}),201)
    assert ok(eng.get('/api/wages/mine/balance'))['balance']==0
    body={'amount':50000,'request_key':str(uuid4()),'request_id':req['id']}
    assert eng.post(path+'/payout',json=body).status_code==403
    ok(admin.post(f"/api/wages/requests/{req['id']}/approve",json={'amount':50000}))
    entry=ok(admin.post(path+'/payout',json=body),201)
    assert entry['amount']==-50000
    assert ok(admin.post(path+'/payout',json=body),201)['id']==entry['id']
    assert ok(eng.get('/api/wages/mine/balance'))['balance']==-50000
    from app.domain import business_date
    with factory() as db:today=business_date(db)
    report=ok(admin.get('/api/daily-report',params={'start':today,'end':today}))
    assert report['rows'][0]['payouts']==50000
    ok(admin.put(path+'/rate',json={'percent':50}))
    o=ok(eng.post('/api/orders',json={'name':'Клиент','phone':'89001234567','category':'pc','device':'ПК','issue':'Ремонт'}),201)['order']
    url='/api/orders/'+str(o['id'])
    o=ok(eng.patch(url,json={'version':o['version'],'assignee_id':uid}))
    o=ok(eng.post(url+'/lines',json={'version':o['version'],'title':'Ремонт','line_kind':'labor','unit_price':160000}),201)
    o=ok(eng.patch(url,json={'version':o['version'],'status':'ready'}))
    o=ok(eng.patch(url+'/payment',json={'version':o['version'],'paid':True,'issue':True}))
    assert ok(eng.get('/api/wages/mine/balance'))['balance']==30000


def test_wage_request_inbox_manager_self_and_resolution(env):
    make,_=env
    admin=make(); director=make('forms-director'); eng=make('engineer'); buyer=make('buyer')
    uid=ok(director.get('/api/me'))['user']['id']
    req=ok(director.post('/api/wages/requests',json={'amount':50000,'note':'Аванс'}),201)
    rid=req['id']
    def notices(client):
        return [n for n in ok(client.get('/api/notifications'))['items'] if n.get('wage_request_id')==rid]
    for manager in (admin,director):
        assert any(n['kind']=='wage_requested' and n['order_id'] is None for n in notices(manager))
        assert any(t['wage_request_id']==rid for t in ok(manager.get('/api/attention'))['wage_requests'])
    assert not notices(eng) and not notices(buyer)
    assert not ok(eng.get('/api/attention'))['wage_requests']
    ok(director.post('/api/notifications/read'))
    assert any(t['wage_request_id']==rid for t in ok(director.get('/api/attention'))['wage_requests'])
    assert ok(director.get('/api/wages/mine/balance'))['balance']==0
    body={'amount':50000,'request_key':str(uuid4()),'request_id':rid}
    ok(admin.post(f'/api/wages/requests/{rid}/approve',json={'amount':50000}))
    entry=ok(admin.post(f'/api/wages/staff/{uid}/payout',json=body),201)
    assert ok(admin.post(f'/api/wages/staff/{uid}/payout',json=body),201)['id']==entry['id']
    assert sum(n['kind']=='wage_paid' for n in notices(director))==1
    assert not ok(admin.get('/api/attention'))['wage_requests']
    assert ok(director.get('/api/wages/mine/balance'))['balance']==-50000
    req2=ok(eng.post('/api/wages/requests',json={'amount':10000}),201)
    ok(admin.post(f"/api/wages/requests/{req2['id']}/dismiss",json={'note':'Нет необходимости'}))
    assert any(n['kind']=='wage_dismissed' and n.get('wage_request_id')==req2['id'] for n in ok(eng.get('/api/notifications'))['items'])


def test_wage_approval_partial_and_finance_role(env):
    make,_=env
    admin=make(); eng=make('engineer')
    ok(admin.post('/api/users',json={'login':'finance','name':'Финансы','password':'test-password-123','roles':['finance']}),201)
    finance=make('finance')
    uid=ok(finance.get('/api/me'))['user']['id']
    assert finance.get('/api/staff-access').status_code==403
    assert finance.get('/api/users').status_code==403
    req=ok(finance.post('/api/wages/requests',json={'amount':100000}),201)
    rid=req['id']; path=f'/api/wages/requests/{rid}'
    assert eng.post(path+'/approve',json={'amount':80000}).status_code==403
    assert finance.post(path+'/approve',json={'amount':80000}).status_code==422
    approved=ok(finance.post(path+'/approve',json={'amount':80000,'note':'Согласовано 800 ₽'}))
    assert approved['approved_by']==uid and approved['remaining']==80000
    assert ok(finance.get('/api/wages/mine/balance'))['balance']==0
    pay=f'/api/wages/staff/{uid}/payout'
    body={'amount':30000,'request_key':str(uuid4()),'request_id':rid}
    first=ok(finance.post(pay,json=body),201)
    assert ok(finance.post(pay,json=body),201)['id']==first['id']
    row=ok(finance.get('/api/wages/mine'))['requests'][0]
    assert row['state']=='approved' and row['paid_amount']==30000 and row['remaining']==50000
    assert any(r['id']==rid for r in ok(finance.get('/api/wages'))['requests'])
    assert finance.post(pay,json={'amount':60000,'request_key':str(uuid4()),'request_id':rid}).status_code==422
    ok(finance.post(pay,json={'amount':50000,'request_key':str(uuid4()),'request_id':rid}),201)
    row=ok(finance.get('/api/wages/mine'))['requests'][0]
    assert row['state']=='paid' and row['paid_amount']==80000 and row['remaining']==0
    assert ok(finance.get('/api/wages/mine/balance'))['balance']==-80000
    assert not ok(finance.get('/api/wages'))['requests']
