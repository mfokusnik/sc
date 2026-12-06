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


def test_disabled_staff_can_receive_messages_and_refs_without_login_access(env):
    from app.models import User
    make,factory=env;admin=make();eng=make('engineer');buyer=make('buyer');reception=make('reception')
    uid=ok(eng.get('/api/me'))['user']['id'];bid=ok(buyer.get('/api/me'))['user']['id'];aid=ok(admin.get('/api/me'))['user']['id']
    o=ok(admin.post('/api/orders',json={'name':'Тест','phone':'89001234567','category':'pc','device':'ПК','issue':'Тест'}),201)['order']
    with factory.begin() as db:
        db.get(User,uid).active=False
        db.get(User,uid).name='Алексей Тестовый'
        db.get(User,bid).active=False
    for client in (admin,reception):
        directory=ok(client.get('/api/messages/people'))
        disabled=next(r for r in directory if r['id']==uid)
        assert disabled['name']=='Алексей Тестовый' and not disabled['active']
    assert aid not in {r['id'] for r in ok(admin.get('/api/messages/people'))}
    body={'body':'Проверь','refs':[{'kind':'order','id':o['id']}],'request_key':str(uuid4())}
    # Role-based object permissions still apply even when the recipient is disabled.
    assert admin.post('/api/messages/'+str(bid),json=body).status_code==422
    m=ok(admin.post('/api/messages/'+str(uid),json=body),201)
    assert ok(admin.post('/api/messages/'+str(uid),json=body),201)['id']==m['id']
    assert not m['read_at']
    ok(reception.post('/api/messages/'+str(uid),json={'body':'Привет','request_key':str(uuid4())}),201)
    assert admin.post('/api/messages/'+str(aid),json={'body':'Себе','request_key':str(uuid4())}).status_code==422
    assert eng.get('/api/messages/'+str(aid)).status_code==401
    with factory.begin() as db:db.get(User,uid).active=True
    eng=make('engineer')
    assert next(r for r in ok(eng.get('/api/messages/people')) if r['id']==aid)['unread']==1
    received=ok(eng.get('/api/messages/'+str(aid)))['items'][0]
    assert received['id']==m['id'] and received['refs'][0]['id']==o['id']


def test_attachment_picker_search_and_recipient_permissions(env):
    from app.models import User
    make,factory=env;admin=make();eng=make('engineer');buyer=make('buyer')
    uid=ok(eng.get('/api/me'))['user']['id'];bid=ok(buyer.get('/api/me'))['user']['id']
    o=ok(admin.post('/api/orders',json={'name':'Проверочный Клиент','phone':'89001234567','category':'pc','device':'Особый ПК','issue':'Тест'}),201)['order']
    with factory.begin() as db:db.get(User,uid).active=False
    url='/api/messages/'+str(uid)+'/references'
    groups=ok(admin.get(url,params={'q':'Особый ПК','kind':'all'}))
    assert {g['kind'] for g in groups}=={'order','client','part'}
    assert any(r['id']==o['id'] and r['available'] for g in groups if g['kind']=='order' for r in g['items'])
    assert any(r['id']==o['id'] for g in ok(admin.get(url)) if g['kind']=='order' for r in g['items'])
    denied=ok(admin.get('/api/messages/'+str(bid)+'/references',params={'q':'Особый ПК','kind':'order'}))
    assert any(r['id']==o['id'] and not r['available'] for r in denied[0]['items'])
    assert not ok(buyer.get(url,params={'q':'Особый ПК','kind':'order'}))[0]['items']


def test_private_photos_and_exact_text_matches(env):
    import json
    from test_workflows import img
    from app.models import Order
    make,factory=env;admin=make();eng=make('engineer');buyer=make('buyer')
    uid=ok(eng.get('/api/me'))['user']['id'];aid=ok(admin.get('/api/me'))['user']['id'];bid=ok(buyer.get('/api/me'))['user']['id']
    o=ok(admin.post('/api/orders',json={'name':'Тест','phone':'89001234567','category':'pc','device':'ПК','issue':'Тест'}),201)['order']
    with factory.begin() as db:
        row=db.get(Order,o['id']);row.attributes={**row.attributes,'legacy_number':'5401','serial_number':'AB5401'}
    url='/api/messages/'+str(uid)
    matches=ok(admin.post(url+'/detect',json={'body':'Привет глянь 5401 плиз'}))
    assert matches[0]['matches'][0]['id']==o['id']
    assert ok(admin.post('/api/messages/'+str(bid)+'/detect',json={'body':'5401'}))==[]
    assert ok(admin.post(url+'/detect',json={'body':'540199'}))==[]
    body={'body':'Глянь AB5401','request_key':str(uuid4())}
    files=[('photos',('screen.png',img(),'image/png'))]
    m=ok(admin.post(url+'/with-photos',data={'payload':json.dumps(body)},files=files),201)
    assert len(m['photo_ids'])==1 and m['detected'][0]['matches'][0]['id']==o['id']
    assert ok(admin.post(url+'/with-photos',data={'payload':json.dumps(body)},files=files),201)['id']==m['id']
    photo='/api/messages/photo/'+str(m['photo_ids'][0])
    assert eng.get(photo).content==files[0][1][1]
    assert buyer.get(photo).status_code==404
    assert ok(eng.get('/api/messages/'+str(aid),params={'shared':True}))['items'][0]['id']==m['id']
    bad={'body':'','request_key':str(uuid4())}
    assert admin.post(url+'/with-photos',data={'payload':json.dumps(bad)},files=[('photos',('fake.png',b'not an image','image/png'))]).status_code==422


def test_identity_token_boundaries():
    from app.chat_detection import candidates
    assert list(candidates('Привет, глянь 5401.'))==['5401']
    assert list(candidates('Заявка #0005401, S/N AB5401!'))==['0005401','AB5401']
    assert list(candidates('https://sc.test/?order=5401 06.12.2026 +7 900 123-45-67 10:30'))==[]
    assert list(candidates('5401 5401 AB5401 ab5401'))==['5401','AB5401']
    assert list(candidates('5401 5402 5403'))==['5401','5402','5403']
    assert list(candidates('SN 123456789012'))==['123456789012']
    assert list(candidates('8 900 123-45-67'))==[]
