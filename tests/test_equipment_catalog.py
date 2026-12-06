from test_workflows import ok

def test_custom_category_and_archive(env):
    make,_=env
    admin=make();eng=make('engineer')
    path='/api/equipment-catalog'
    cfg=ok(admin.get(path))
    assert eng.get(path).status_code==403
    custom={'key':'custom-camera','label':'Камера','icon':'camera','active':True}
    rows=cfg['categories']+[custom]
    assert eng.put(path,json={'categories':rows}).status_code==403
    ok(admin.put(path,json={'categories':rows}))
    assert ok(eng.get('/api/meta'))['categories'][custom['key']]=='Камера'
    settings=ok(admin.get('/api/intake-settings'))
    body={k:settings[k] for k in ('categories','locations','printing')}
    body['categories'][custom['key']]={'equipment_types':[{'key':'digital','label':'Цифровая','icon':'camera'}]}
    ok(admin.put('/api/intake-settings',json=body))
    assert ok(admin.get(path))['categories']==rows
    request={'name':'Клиент','phone':'89001234567','category':custom['key'],'device':'Камера','equipment_type':'digital','issue':'Не включается'}
    row=ok(eng.post('/api/orders',json=request),201)['order']
    ok(admin.post('/api/prices',json={'category':custom['key'],'title':'Диагностика','price':50000,'line_kind':'labor'}),201)
    ok(admin.put(path,json={'categories':cfg['categories']}))
    meta=ok(eng.get('/api/meta'))
    assert not next(r for r in meta['equipment_catalog'] if r['key']==custom['key'])['active']
    assert eng.post('/api/orders',json=request).status_code==422
    assert ok(eng.get('/api/orders/'+str(row['id'])))['category']==custom['key']
    assert eng.post('/api/orders',json={**request,'category':'unknown'}).status_code==422
