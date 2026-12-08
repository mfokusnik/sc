from test_workflows import intake,ok

def test_document_creation_through_configured_proxy(env,monkeypatch):
    monkeypatch.setenv('CODESPACE_NAME','sc-demo')
    monkeypatch.setenv('APP_PORT','9232')
    make,_=env
    a=make()
    o=intake(a)['order']
    path='/api/orders/'+str(o['id'])+'/documents'
    body={'version':o['version'],'kind':'intake'}
    origin='https://sc-demo-9232.app.github.dev'
    assert a.post(path,json=body,headers={'Origin':'https://other.app.github.dev','Sec-Fetch-Site':'same-origin'}).status_code==403
    assert a.post(path,json=body,headers={'Origin':origin,'X-CSRF-Token':'bad'}).status_code==403
    assert a.post(path,json=body,headers={'Origin':origin,'Sec-Fetch-Site':'cross-site'}).status_code==403
    doc=ok(a.post(path,json=body,headers={'Origin':origin,'Sec-Fetch-Site':'same-origin'}),201)
    assert a.get('/print/'+str(doc['id']),params={'template':'intake-a5'}).status_code==200
