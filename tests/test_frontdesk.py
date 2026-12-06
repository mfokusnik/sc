def test_batch_refill_and_price_snapshot(env):
    client,factory=env
    admin=client(); eng=client('engineer'); buyer=client('buyer')
    tariff=admin.post('/api/prices',json={'category':'cartridge','model':'HP 85A','aliases':['CE285A'],'title':'Заправка','price':65000,'cost':20000}).json()
    payload={'name':'Клиент','phone':'89001234567','rows':[{'model':'CE285A','quantity':2,'service_id':tariff['id'],'price':65000},{'model':'Canon 725','price':None}]}
    assert buyer.post('/api/cartridge-intake',json=payload).status_code==403
    bad={**payload,'rows':[payload['rows'][0]|{'price':1}]}
    assert eng.post('/api/cartridge-intake',json=bad).status_code==409
    assert eng.get('/api/orders').json()==[]
    response=eng.post('/api/cartridge-intake',json=payload)
    assert response.status_code==201,response.text
    batch=response.json(); assert len(batch['orders'])==3
    assert len(eng.get('/api/client-directory').json()['items'])==1
    assert eng.get('/api/orders?category=repair').json()==[]
    assert len(eng.get('/api/orders?category=cartridge').json())==3
    for i,row in enumerate(batch['orders']):
        order=eng.get('/api/orders/'+str(row['id'])).json()
        assert order['total']==(65000 if i<2 else 0)
        assert 'ready' in order['next_statuses']
        assert order['attributes']['cartridge_batch']==batch['batch_id']
        assert order['client']['id']==batch['client']['id']
        if i==0:
            assert eng.patch('/api/orders/'+str(row['id']),json={'version':order['version'],'status':'ready'}).status_code==200
    printed=eng.get('/print/cartridges/'+batch['batch_id'])
    assert printed.status_code==200 and printed.text.count('<main class="paper">')==3
    assert '650,00 ₽' in printed.text
    assert buyer.get('/print/cartridges/'+batch['batch_id']).status_code==403

def test_refill_price_override_and_extras(env):
    from test_workflows import ok
    make,_=env;a=make();e=make('engineer')
    tariff=ok(a.post('/api/prices',json={'category':'cartridge','model':'HP 85A','title':'Заправка','price':65000,'cost':20000,'line_kind':'labor'}),201)
    blade=ok(a.post('/api/prices',json={'category':'cartridge','title':'Ракель','price':10000,'cost':4000,'line_kind':'part'}),201)
    batch=ok(e.post('/api/cartridge-intake',json={'name':'Клиент','phone':'89001234567','rows':[{'model':'HP 85A','quantity':2,'service_id':tariff['id'],'price':70000,'price_override':True,'extras':[{'price_item_id':blade['id'],'title':'Ракель','price':12000},{'title':'Чистка','price':5000,'line_kind':'labor'}]}]}),201)
    assert len(batch['orders'])==2
    for item in batch['orders']:
        order=ok(e.get('/api/orders/'+str(item['id'])))
        assert order['total']==87000 and item['price']==87000
        assert {x['title']:x['unit_price'] for x in order['lines']}=={'Заправка':70000,'Ракель':12000,'Чистка':5000}
        assert next(x for x in order['lines'] if x['title']=='Ракель')['price_item_id']==blade['id']
    assert next(x for x in ok(a.get('/api/prices?category=cartridge')) if x['id']==tariff['id'])['price']==65000

def test_showcase_roles_search_and_conflict(env):
    client,factory=env
    admin=client();eng=client('engineer');buyer=client('buyer')
    p={'title':'Ноутбук Lenovo T480','condition':'used','sku':'T480-01','price':2500000,'quantity':1,'location':'Полка 2'}
    assert eng.post('/api/showcase',json=p).status_code==403
    assert buyer.get('/api/showcase').status_code==403
    r=admin.post('/api/showcase',json=p);assert r.status_code==201,r.text
    item=r.json(); path='/api/showcase/'+str(item['id'])
    assert eng.get('/api/showcase?q=НОУТБУК%20t480&condition=used').json()['items'][0]['price']==2500000
    assert admin.put(path,json=p|{'quantity':0,'version':item['version']}).status_code==200
    assert admin.put(path,json=p|{'version':item['version']}).status_code==409
    assert eng.get('/api/showcase').json()['total']==0
    assert eng.get('/api/showcase?availability=out').json()['total']==1
    assert eng.get('/api/showcase?availability=archived').status_code==403


def test_refill_model_cleanup_and_empty_model(env):
    make,_=env;client=make()
    payload={'name':'Клиент','phone':'89001112233','rows':[{'model':' ,.; '}]}
    assert client.post('/api/cartridge-intake',json=payload).status_code==422
    assert client.get('/api/orders').json()==[]
    payload['rows']=[{'model':'  HP  285A,  ','quantity':2,'price':None}]
    response=client.post('/api/cartridge-intake',json=payload)
    assert response.status_code==201,response.text
    assert [o['device'] for o in response.json()['orders']]==['HP 285A','HP 285A']
