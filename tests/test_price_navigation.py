def test_edit_price_and_preserve_document(env):
    client,factory=env
    admin=client(); engineer=client('engineer'); buyer=client('buyer')
    r=admin.post('/api/orders',json={'name':'Клиент','phone':'89001234567','category':'laptop','device':'Ноутбук','issue':'Экран'})
    assert r.status_code==201,r.text
    o=r.json()['order']; path='/api/orders/'+str(o['id'])
    r=engineer.post(path+'/lines',json={'version':o['version'],'title':'Замена матрицы','unit_price':100000,'warranty_months':6})
    assert r.status_code==201,r.text
    o=r.json(); lid=o['lines'][0]['id']; lp=path+'/lines/'+str(lid)
    doc=engineer.post(path+'/documents',json={'version':o['version'],'kind':'estimate'})
    assert doc.status_code==201,doc.text
    old_doc=doc.json()['id']; o=engineer.get(path).json()
    data={'version':o['version'],'title':'Замена матрицы','qty':1,'unit_price':200000,'discount':0}
    assert buyer.patch(lp,json=data).status_code==403
    r=engineer.patch(lp,json=data);assert r.status_code==200,r.text
    o=r.json(); assert o['total']==200000 and o['lines'][0]['id']==lid and o['lines'][0]['warranty_months']==6
    assert engineer.patch(lp,json=data).status_code==409
    assert engineer.get('/api/documents/'+str(old_doc)).json()['snapshot']['total']==100000
    assert any(h['kind']=='line.updated' and h['detail']['previous_total']==100000 and h['detail']['new_total']==200000 for h in o['history'])
    assert engineer.patch(lp,json=data|{'version':o['version'],'discount':200001}).status_code==422
    r=engineer.patch(path+'/payment',json={'version':o['version'],'paid':True});assert r.status_code==200
    assert r.json()['paid_total']==200000
    assert engineer.patch(lp,json=data|{'version':r.json()['version']}).status_code==422

def test_procurement_context_and_updated_quote(env):
    client,factory=env
    admin=client(); engineer=client('engineer'); buyer=client('buyer')
    o=admin.post('/api/orders',json={'name':'Секретное имя','phone':'89001234567','category':'laptop','device':'Ноутбук','issue':'Экран'}).json()['order']
    path='/api/orders/'+str(o['id'])
    assert buyer.get('/api/parts/order-context/'+str(o['id'])).status_code==404
    r=engineer.post(path+'/parts',json={'version':o['version'],'title':'Матрица','estimated':100000,'status':'requested'})
    assert r.status_code==201,r.text
    p=r.json()['parts'][0]; pp='/api/parts/'+str(p['id'])
    assert buyer.get(path).status_code==403
    ctx=buyer.get('/api/parts/order-context/'+str(o['id']))
    assert ctx.status_code==200 and ctx.json()['device']=='Ноутбук'
    assert 'Секретное имя' not in ctx.text and '89001234567' not in ctx.text
    assert set(ctx.json())=={'id','device','status','category','parts'}
    assert engineer.get('/api/parts/order-context/'+str(o['id'])).status_code==403
    r=admin.patch(pp,json={'version':p['version'],'status':'approved','estimated':200000})
    assert r.status_code==200,r.text
    p=r.json();assert p['estimated']==200000
    r=buyer.patch(pp,json={'version':p['version'],'estimated':220000})
    assert r.status_code==200,r.text
    p=r.json();assert p['estimated']==220000
    r=buyer.patch(pp,json={'version':p['version'],'status':'purchased','actual':210000})
    assert r.status_code==200,r.text
    assert buyer.patch(pp,json={'version':r.json()['version'],'estimated':1}).status_code==422
