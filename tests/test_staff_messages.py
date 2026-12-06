from uuid import uuid4
from test_workflows import ok

def test_private_message_and_shared_filters(env):
    make,_=env;admin=make();eng=make('engineer');buyer=make('buyer');reception=make('reception')
    uid=ok(eng.get('/api/me'))['user']['id'];bid=ok(buyer.get('/api/me'))['user']['id'];aid=ok(admin.get('/api/me'))['user']['id']
    o=ok(admin.post('/api/orders',json={'name':'Тест','phone':'89001234567','category':'pc','device':'ПК','issue':'Тест'}),201)['order']
    body={'body':'Проверь','refs':[{'kind':'order','id':o['id']}],'request_key':str(uuid4())}
    assert admin.post('/api/messages/'+str(bid),json=body).status_code==422
    m=ok(admin.post('/api/messages/'+str(uid),json=body),201)
    assert ok(admin.post('/api/messages/'+str(uid),json=body),201)['id']==m['id']
    assert ok(eng.get('/api/messages/'+str(aid)))['items'][0]['refs'][0]['id']==o['id']
    assert not ok(reception.get('/api/messages/'+str(aid)))['items']
    ok(eng.post('/api/messages/'+str(aid)+'/read',json={'through':m['id']}))
    assert ok(admin.get('/api/messages/'+str(uid)))['items'][0]['read_at']
    token=ok(admin.post('/api/shared-journals',json={'status':'ready','scope':'all','q':'ПК'}),201)['token']
    assert ok(eng.get('/api/shared-journals/'+token))['q']=='ПК'
    assert buyer.get('/api/shared-journals/'+token).status_code==403
    assert eng.delete('/api/shared-journals/'+token).status_code==404
    ok(admin.delete('/api/shared-journals/'+token))
    assert eng.get('/api/shared-journals/'+token).status_code==404
