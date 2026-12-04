from test_workflows import ok


def test_literal_search_cyrillic_phone_serial_and_access(env):
    make,_=env; reception=make('reception'); engineer=make('engineer'); buyer=make('buyer')
    payload={'name':'Иван Петров','phone':'8 (900) 123-45-67','category':'laptop','device':'Ноутбук','issue':'Шум','attributes':{'serial_number':'AB_123%XYZ'}}
    first=ok(reception.post('/api/orders',json=payload),201); o=first['order']; cid=o['client']['id']
    other=ok(reception.post('/api/orders',json={**payload,'name':'Мария Сидорова','attributes':{'serial_number':'ABZ123QXYZ'}}),201)['order']
    for query in ('пЕТРОВ','AB_123%xyz','+7 (900) 123-45-67','9001234567'):
        clients=ok(reception.get('/api/clients',params={'q':query})); assert cid in {c['id'] for c in clients}
        ids={r['id'] for r in ok(engineer.get('/api/orders',params={'q':query}))}; assert o['id'] in ids
        assert sum(ok(engineer.get('/api/order-summary',params={'q':query})).values())==len(ids)
    for query in ('петров','ab_123%xyz'):
        assert [r['id'] for r in ok(engineer.get('/api/orders',params={'q':query}))]==[o['id']]
        assert ok(engineer.get('/api/client-directory',params={'q':query}))['total']==1
    assert ok(engineer.get('/api/orders',params={'q':'%'}))[0]['id']==o['id']
    assert ok(engineer.get('/api/orders',params={'q':'AB9001234567'}))==[]
    assert len(ok(reception.get('/api/clients',params={'q':'89001234567'})))==2
    for path in ('/api/clients','/api/client-directory','/api/orders','/api/order-summary'):
        assert buyer.get(path,params={'q':'AB_123%XYZ'}).status_code==403
    print_path=f'/print/{first["document_id"]}'
    assert 'AB_123%XYZ' in reception.get(print_path).text
    updated=ok(engineer.patch(f'/api/orders/{o["id"]}',json={'version':o['version'],'serial_number':'NEW-567'}))
    assert updated['attributes']['serial_number']=='NEW-567'
    assert ok(engineer.get('/api/orders',params={'q':'NEW-567'}))[0]['id']==o['id']
    assert ok(engineer.get('/api/orders',params={'q':'AB_123%XYZ'}))==[]
    assert 'AB_123%XYZ' in reception.get(print_path).text and 'NEW-567' not in reception.get(print_path).text
    assert engineer.patch(f'/api/orders/{o["id"]}',json={'version':o['version'],'serial_number':'stale'}).status_code==409
