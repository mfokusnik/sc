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

def test_reply_search_and_acknowledge_are_participant_scoped(env):
    make,_=env;admin=make();eng=make('engineer');buyer=make('buyer')
    aid=ok(admin.get('/api/me'))['user']['id'];uid=ok(eng.get('/api/me'))['user']['id'];bid=ok(buyer.get('/api/me'))['user']['id']
    def send(client,peer,text,reply=None):
        return client.post('/api/messages/'+str(peer),json={'body':text,'request_key':str(uuid4()),'reply_to_id':reply})
    first=ok(send(admin,uid,'Проверить КАРТРИДЖ'),201)
    assert send(buyer,uid,'Недоступная цитата',first['id']).status_code==422
    answer=ok(send(eng,aid,'Проверю',first['id']),201)
    assert answer['reply']['id']==first['id']
    assert ok(admin.get('/api/messages/search',params={'q':'картридж'}))['items'][0]['id']==first['id']
    assert not ok(buyer.get('/api/messages/search',params={'q':'картридж'}))['items']
    assert buyer.get('/api/messages/'+str(aid),params={'focus':first['id']}).status_code==404
    assert ok(eng.get('/api/messages/'+str(aid),params={'focus':first['id']}))['items'][0]['id']==first['id']
    assert admin.put('/api/messages/'+str(uid)+'/'+str(first['id'])+'/accept',json={'accepted':True}).status_code==404
    ack=ok(eng.put('/api/messages/'+str(aid)+'/'+str(first['id'])+'/accept',json={'accepted':True}))
    assert ack['accepted_at'] and ack['read_at']
    assert ok(admin.get('/api/messages/'+str(uid)))['items'][0]['accepted_at']
    assert ok(admin.get('/api/messages/people'))[0]['id']==uid


def test_disabled_staff_are_discoverable_only_to_staff_admin_or_previous_peer(env):
    from app.models import User
    make,factory=env;admin=make();eng=make('engineer');buyer=make('buyer')
    uid=ok(eng.get('/api/me'))['user']['id'];bid=ok(buyer.get('/api/me'))['user']['id'];aid=ok(admin.get('/api/me'))['user']['id']
    ok(eng.post('/api/messages/'+str(bid),json={'body':'История','request_key':str(uuid4())}),201)
    with factory.begin() as db:
        db.get(User,bid).active=False
        db.get(User,bid).name='Алексей Тестовый'
    directory=ok(admin.get('/api/messages/people'))
    assert aid not in {r['id'] for r in directory}
    disabled=next(r for r in directory if r['id']==bid)
    assert disabled['name']=='Алексей Тестовый' and not disabled['active']
    assert bid not in {r['id'] for r in ok(make('reception').get('/api/messages/people'))}
    assert any(r['id']==bid and not r['active'] for r in ok(eng.get('/api/messages/people')))
    assert admin.post('/api/messages/'+str(bid),json={'body':'Тест','request_key':str(uuid4())}).status_code==422
    with factory.begin() as db:db.get(User,bid).active=True
    assert next(r for r in ok(admin.get('/api/messages/people')) if r['id']==bid)['active']
    ok(admin.post('/api/messages/'+str(bid),json={'body':'Тест','request_key':str(uuid4())}),201)
