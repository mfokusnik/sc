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
