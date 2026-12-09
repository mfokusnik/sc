from test_workflows import ok

def test_optional_intake_assignment_and_claim(env):
    make,_=env
    a=make();e=make('engineer');r=make('reception')
    uid=ok(e.get('/api/me'))['user']['id']
    receptionist=ok(r.get('/api/me'))['user']['id']
    payload={'name':'Клиент','phone':'89001234567','category':'pc','device':'ПК','issue':'Не включается'}
    assert r.post('/api/orders',json={**payload,'assignee_id':receptionist}).status_code==422
    assigned=ok(r.post('/api/orders',json={**payload,'assignee_id':uid}),201)['order']
    assert assigned['assignee_id']==uid and assigned['status']=='received'
    free=ok(r.post('/api/orders',json=payload),201)['order']
    path='/api/orders/'+str(free['id'])
    assert free['assignee_id'] is None
    assert free['id'] in [o['id'] for o in ok(e.get('/api/orders?assignment=unassigned'))]
    assert r.post(path+'/claim',json={'version':free['version']}).status_code==403
    claimed=ok(e.post(path+'/claim',json={'version':free['version']}))
    assert claimed['assignee_id']==uid and claimed['status']==free['status']
    assert e.post(path+'/claim',json={'version':free['version']}).status_code==409
    assert e.post(path+'/claim',json={'version':claimed['version']}).status_code==409
    assert free['id'] in [o['id'] for o in ok(e.get('/api/orders?assignment=mine'))]
    assert free['id'] not in [o['id'] for o in ok(e.get('/api/orders?assignment=unassigned'))]

def test_batch_assignment_and_closed_claim(env):
    make,_=env
    a=make();e=make('engineer')
    uid=ok(e.get('/api/me'))['user']['id']
    payload={'name':'Клиент','phone':'89001234567','rows':[{'model':'HP 85A','quantity':2,'price':65000}]}
    batch=ok(a.post('/api/cartridge-intake',json={**payload,'assignee_id':uid}),201)
    assert len(batch['orders'])==2
    for item in batch['orders']:
        assert item['assignee_id']==uid
        assert ok(e.get('/api/orders/'+str(item['id'])))['assignee_id']==uid
    free=ok(a.post('/api/cartridge-intake',json=payload),201)['orders'][0]
    path='/api/orders/'+str(free['id'])
    row=ok(a.get(path))
    row=ok(a.patch(path,json={'version':row['version'],'status':'cancelled'}))
    assert e.post(path+'/claim',json={'version':row['version']}).status_code==422


def test_shared_repair_individual_wages_and_payment_correction(env):
    make,_=env;admin=make();first=make('engineer')
    ok(admin.post('/api/users',json={'login':'second-engineer','name':'Второй инженер','password':'test-password-123','roles':['engineer']}),201)
    second=make('second-engineer')
    uid=ok(first.get('/api/me'))['user']['id'];other=ok(second.get('/api/me'))['user']['id']
    ok(admin.put('/api/wage-policy',json={'trigger':'paid_issued','default_percent':50,'rules':{}}))
    ok(admin.put('/api/wages/staff/'+str(other)+'/rate',json={'percent':30}))
    o=ok(first.post('/api/orders',json={'name':'Клиент','phone':'89001234567','category':'laptop','device':'Ноутбук','issue':'USB и Windows','assignee_id':uid}),201)['order']
    url='/api/orders/'+str(o['id'])
    for title,price,kind in [('USB',200000,'labor'),('Windows',100000,'labor'),('Разъём',50000,'part')]:
        o=ok(first.post(url+'/lines',json={'version':o['version'],'title':title,'unit_price':price,'line_kind':kind}),201)
    usb,windows,part=o['lines']
    assert usb['performer_id']==uid and windows['performed_by_id'] is None
    endpoint=url+'/lines/'+str(windows['id'])+'/performer'
    assert first.patch(url+'/lines/'+str(part['id'])+'/performer',json={'version':o['version'],'performed_by_id':other}).status_code==422
    o=ok(first.patch(endpoint,json={'version':o['version'],'performed_by_id':other}))
    assert o['assignee_id']==uid and o['lines'][1]['performer_id']==other
    assert any(n['order_id']==o['id'] and 'Windows' in n['message'] for n in ok(second.get('/api/notifications'))['items'])
    o=ok(first.patch(endpoint,json={'version':o['version'],'performed_by_id':None}))
    assert o['lines'][1]['performer_id']==uid
    o=ok(first.patch(endpoint,json={'version':o['version'],'performed_by_id':other}))
    o=ok(first.patch(url,json={'version':o['version'],'status':'ready'}))
    o=ok(first.patch(url+'/payment',json={'version':o['version'],'paid':True,'issue':True}))
    def ledger(c):return ok(c.get('/api/wages/mine'))
    assert ledger(first)['account']['balance']==100000
    assert ledger(second)['account']['balance']==30000
    assert ledger(first)['entries'][0]['breakdown'][0]['title']=='USB'
    assert ledger(second)['entries'][0]['breakdown'][0]['title']=='Windows'
    assert o['line_performers_locked']
    # The monthly bonus must count only the employee's own services, even
    # when the responsible engineer is not among the selected employees.
    from app.wage_bonuses import BonusRule,calculate
    from app.domain import business_date
    _,factory=env
    with factory() as db:
        month=business_date(db)[:7]
        rule=BonusRule(key='windows-revenue',name='Работы',enabled=True,employees=[other],metric='service_revenue',value=1000,effective_month=month)
        rows=calculate(db,month,[rule])['rows']
        assert len(rows)==1 and rows[0]['user_id']==other and rows[0]['actual']==100000
    o=ok(first.patch(url+'/payment',json={'version':o['version'],'paid':False}))
    assert ledger(first)['account']['balance']==ledger(second)['account']['balance']==0
    ok(admin.put('/api/wage-policy',json={'trigger':'paid_issued','default_percent':20,'rules':{}}))
    o=ok(first.patch(url+'/payment',json={'version':o['version'],'paid':True}))
    assert ledger(first)['account']['balance']==100000
    assert ledger(second)['account']['balance']==30000
