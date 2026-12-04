from test_workflows import intake, ok


def test_warranty_return_preserves_source_and_decision_is_manual(env):
    make,_=env; reception=make('reception'); engineer=make('engineer'); buyer=make('buyer')
    source=intake(reception,category='laptop',device='ThinkPad')['order']; path=f'/api/orders/{source["id"]}'
    source=ok(engineer.post(path+'/lines',json={'version':source['version'],'title':'Матрица','unit_price':500000,'warranty_months':6}),201)
    lid=source['lines'][0]['id']
    body={'client_id':source['client']['id'],'return_order_id':source['id'],'return_line_id':lid,'category':source['category'],'device':source['device'],'issue':'Полосы на экране','diagnosis_fee':0}
    assert reception.post('/api/orders',json=body).status_code==422
    for status in ('diagnostics','repair','ready','issued'):
        source=ok(engineer.patch(path,json={'version':source['version'],'status':status}))
    assert buyer.post('/api/orders',json=body).status_code==403
    assert reception.post('/api/orders',json={**body,'client_id':999}).status_code==422
    assert reception.post('/api/orders',json={**body,'return_line_id':999}).status_code==422
    assert reception.post('/api/orders',json={**body,'device':'Other'}).status_code==422
    r=ok(reception.post('/api/orders',json=body),201); claim=r['order']; cp=f'/api/orders/{claim["id"]}'
    assert claim['return_order_id']==source['id'] and claim['warranty_decision']=='pending' and claim['total']==0 and not claim['paid_at']
    assert claim['return_evidence']['lines'][0]['months']==6
    assert ok(engineer.get(path))['warranty_returns'][0]['id']==claim['id']
    assert ok(engineer.get(path))['version']==source['version']
    assert ok(engineer.get('/api/documents/'+str(r['document_id'])))['snapshot']['return_order_id']==source['id']
    # Original evidence remains unchanged even if staff correct the original warranty later.
    ok(engineer.patch(path+f'/lines/{lid}/warranty',json={'version':source['version'],'months':12}))
    assert ok(engineer.get(cp))['return_evidence']['lines'][0]['months']==6
    assert buyer.patch(cp+'/warranty-decision',json={'version':claim['version'],'decision':'covered'}).status_code==403
    for status in ('diagnostics','repair','ready'):
        claim=ok(engineer.patch(cp,json={'version':claim['version'],'status':status}))
    assert engineer.patch(cp,json={'version':claim['version'],'status':'issued'}).status_code==422
    v=claim['version']; claim=ok(engineer.patch(cp+'/warranty-decision',json={'version':v,'decision':'covered'}))
    assert reception.patch(cp+'/warranty-decision',json={'version':v,'decision':'not_covered'}).status_code==409
    claim=ok(reception.patch(cp,json={'version':claim['version'],'status':'issued'}))
    assert claim['warranty_decision']=='covered' and claim['paid_at'] is None
    assert engineer.patch(cp+'/warranty-decision',json={'version':claim['version'],'decision':'not_covered'}).status_code==422
    assert any(x['kind']=='warranty.decision' for x in claim['history'])
