from test_workflows import ok

def test_optional_library_and_exact_model(env):
    make,_=env;a=make();e=make('engineer')
    url='/api/device-library'
    assert not ok(a.get(url+'/settings'))['enabled']
    assert ok(e.get(url+'/lookup',params={'category':'printer','q':'HP M1132'}))=={'enabled':False,'items':[]}
    assert e.put(url+'/settings',json={'enabled':True}).status_code==403
    result=ok(a.put(url+'/settings',json={'enabled':True}))
    assert result['enabled'] and result['count']>=12
    items=ok(e.get(url+'/lookup',params={'category':'printer','q':'HP M1132'}))['items']
    assert len(items)==1 and 'HP CE285A (85A)' in items[0]['consumables']
    assert ok(e.get(url+'/lookup',params={'category':'printer','q':'Принтер HP M1132'}))['items'][0]['id']==items[0]['id']
    assert any(x['value']=='HP LaserJet Pro M1132' for x in ok(e.get('/api/intake/models',params={'category':'printer','q':'M1132'})))
    assert not ok(e.get(url+'/lookup',params={'category':'printer','q':'HP M113'}))['items']
    assert ok(e.get(url+'/lookup',params={'category':'phone','q':'A2633'}))['items'][0]['name']=='Apple iPhone 13'
    count=result['count']
    assert ok(a.put(url+'/settings',json={'enabled':False}))['count']==count
    assert not ok(e.get(url+'/lookup',params={'category':'printer','q':'HP M1132'}))['items']
    assert ok(a.put(url+'/settings',json={'enabled':True}))['count']==count

def test_import_is_idempotent_and_admin_only(env):
    make,_=env;a=make();e=make('engineer');url='/api/device-library'
    body={'items':[{'category':'printer','name':'Test Model 123','aliases':['T123'],'source':'Local','specs':{'Paper':'A4'}}]}
    assert e.post(url+'/import',json=body).status_code==403
    assert ok(a.post(url+'/import',json=body))=={'inserted':1,'skipped':0}
    assert ok(a.post(url+'/import',json=body))=={'inserted':0,'skipped':1}
    ok(a.put(url+'/settings',json={'enabled':True}))
    assert ok(e.get(url+'/lookup',params={'category':'printer','q':'T-123'}))['items'][0]['specs']=={'Paper':'A4'}
