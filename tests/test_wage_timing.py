from uuid import uuid4
from test_workflows import ok

def test_timing_defaults_pending_and_immutable_ledger(env):
    make,_=env;admin=make();eng=make('engineer')
    uid=ok(eng.get('/api/me'))['user']['id'];account='/api/wages/staff/'+str(uid)
    def policy(trigger,percent):
        body={'trigger':trigger,'default_percent':percent,'rules':{}}
        assert eng.put('/api/wage-policy',json=body).status_code==403
        assert ok(admin.put('/api/wage-policy',json=body))['trigger']==trigger
    def create():
        o=ok(eng.post('/api/orders',json={'name':'Клиент','phone':'89001234567','category':'laptop','device':'Ноутбук','issue':'Экран'}),201)['order']
        url='/api/orders/'+str(o['id'])
        o=ok(eng.patch(url,json={'version':o['version'],'assignee_id':uid,'status':'diagnostics'}))
        for kind,title,price in [('labor','Установка',100000),('part','Матрица',400000)]:
            o=ok(eng.post(url+'/lines',json={'version':o['version'],'title':title,'unit_price':price,'line_kind':kind}),201)
        return url,o
    def state(url,o,status):return ok(eng.patch(url,json={'version':o['version'],'status':status}))
    def pay(url,o,paid=True):return ok(eng.patch(url+'/payment',json={'version':o['version'],'paid':paid}))
    def ledger():return ok(eng.get('/api/wages/mine'))
    assert ok(admin.get('/api/wage-policy'))['trigger']=='paid_issued'
    policy('completed',50)
    url,o=create();o=state(url,o,'ready')
    d=ledger();assert d['account']['balance']==50000
    first=d['entries'][0];assert first['trigger']=='completed' and first['basis']==100000
    o=pay(url,o);o=pay(url,o,False)
    assert ledger()['entries']==[first]
    o=state(url,o,'repair');o=state(url,o,'ready')
    assert ledger()['entries']==[first]
    ok(admin.post(account+'/payout',json={'amount':50000,'request_key':str(uuid4())}),201)
    policy('paid',40)
    assert ledger()['account']['balance']==0
    assert ledger()['entries'][-1]==first
    url2,o2=create();o2=state(url2,o2,'ready')
    assert ledger()['account']['balance']==0
    policy('completed',60)
    # Previously completed order retains payment-based trigger; new rate only applies at first accrual.
    o2=pay(url2,o2)
    e=ledger()['entries'][0];assert e['amount']==60000 and e['trigger']=='paid'
    policy('completed',25)
    o2=pay(url2,o2,False);assert ledger()['account']['balance']==0
    o2=pay(url2,o2);assert ledger()['account']['balance']==60000
    assert ledger()['entries'][0]['amount']==e['amount']
    assert ledger()['entries'][0]['breakdown']==e['breakdown']
    o2=state(url2,o2,'issued');assert ledger()['account']['balance']==60000
    url3,o3=create();o3=state(url3,o3,'ready')
    assert ledger()['account']['balance']==85000
    assert ledger()['entries'][0]['trigger']=='completed'
    policy('paid',50)
    url4,o4=create();o4=pay(url4,o4)
    assert ledger()['account']['balance']==85000
    o4=state(url4,o4,'ready')
    assert ledger()['account']['balance']==135000
    assert ledger()['entries'][0]['trigger']=='paid'
    assert ledger()['entries'][-1]==first

def test_personal_and_category_rules_override_general(env):
    make,_=env;admin=make();eng=make('engineer')
    uid=ok(eng.get('/api/me'))['user']['id']
    ok(admin.put('/api/wage-policy',json={'trigger':'completed','default_percent':50,'rules':{'phone':{'mode':'fixed','value':15000}}}))
    ok(admin.put('/api/wages/staff/'+str(uid)+'/rate',json={'percent':30}))
    def work(category):
        o=ok(eng.post('/api/orders',json={'name':'Клиент','phone':'89001234567','category':category,'device':'Техника','issue':'Ремонт'}),201)['order'];url='/api/orders/'+str(o['id'])
        o=ok(eng.patch(url,json={'version':o['version'],'assignee_id':uid,'status':'diagnostics'}))
        o=ok(eng.post(url+'/lines',json={'version':o['version'],'title':'Работа','qty':2,'unit_price':100000,'line_kind':'labor'}),201)
        return ok(eng.patch(url,json={'version':o['version'],'status':'ready'}))
    work('pc');work('phone')
    assert ok(eng.get('/api/wages/mine'))['account']['balance']==90000
