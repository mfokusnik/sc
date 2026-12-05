import json
from uuid import uuid4
from test_workflows import ok, intake, img

def add(client,path,body='',refs=None,reply=None,key=None,photos=()):
    payload={'body':body,'refs':refs or [],'reply_to_id':reply,'request_key':key or uuid4().hex}
    return client.post(path,data={'payload':json.dumps(payload,ensure_ascii=False)},files=[('photos',('image.png',data,'image/png')) for data in photos])

def test_discussion_replies_mentions_and_photos(env):
    make,_=env
    admin,eng,reception,buyer=[make(x) for x in ('admin','engineer','reception','buyer')]
    order=intake(reception)['order'];oid=order['id'];base=f'/api/orders/{oid}';path=base+'/discussion'
    engineer=ok(eng.get('/api/me'))['user']
    service=ok(admin.post('/api/prices',json={'category':'pc','title':'Чистка от пыли','price':100000,'line_kind':'labor'}),201)
    staff=ok(reception.get(path+'/references?kind=staff&q=engineer'))
    assert staff[0]['id']==engineer['id']
    assert not any(x['label']=='buyer' for x in ok(reception.get(path+'/references?kind=staff')))
    assert ok(reception.get(path+'/references?kind=service&q=чистка'))[0]['id']==service['id']
    refs=[{'kind':'staff','id':engineer['id']},{'kind':'service','id':service['id']}]
    key=uuid4().hex
    row=ok(add(reception,path,'@engineer #Чистка от пыли **Проверить**',refs,key=key,photos=[img(),img()]),201)
    assert len(row['photo_ids'])==2 and row['refs'][1]['price']==100000
    assert row['author']=='reception' and row['reply'] is None
    assert ok(add(reception,path,'Повтор отправки',key=key,photos=[img()]),201)['id']==row['id']
    assert len(ok(reception.get(path))['items'])==1
    assert ok(reception.get(base))['version']==order['version']
    assert not ok(reception.get(base))['lines'] and not ok(reception.get(base))['attachments']
    assert reception.get('/api/attachments/'+str(row['photo_ids'][0])).content==img()
    assert buyer.get(path).status_code==403
    assert buyer.get(path+'/references?kind=staff').status_code==403
    assert buyer.get('/api/attachments/'+str(row['photo_ids'][0])).status_code==403
    assert add(buyer,path,'secret').status_code==403
    notification=ok(eng.get('/api/notifications'))['items'][0]
    assert notification['kind']=='comment_mention' and notification['comment_id']==row['id']
    reply=ok(add(eng,path,'Проверил, **готово**',reply=row['id']),201)
    assert reply['reply']['id']==row['id'] and reply['reply']['author']=='reception'
    notification=ok(reception.get('/api/notifications'))['items'][0]
    assert notification['kind']=='comment_reply' and notification['comment_id']==reply['id']
    # Independent comment revisions, role checks and audit history.
    assert eng.patch(path+'/'+str(row['id']),json={'version':row['version'],'body':'чужое','refs':[]}).status_code==403
    edited=ok(reception.patch(path+'/'+str(row['id']),json={'version':row['version'],'body':'Уточнение #Чистка от пыли','refs':[refs[1]]}))
    assert edited['edited_at'] and edited['photo_ids']==row['photo_ids']
    assert reception.patch(path+'/'+str(row['id']),json={'version':row['version'],'body':'устарело','refs':[]}).status_code==409
    pinned=ok(eng.patch(path+'/'+str(edited['id'])+'/pin',json={'version':edited['version'],'pinned':True}))
    assert pinned['pinned'] and ok(eng.get(path))['pinned'][0]['id']==row['id']
    first=ok(eng.get(path+'?limit=1'))
    assert first['items'][0]['id']==reply['id'] and first['next_before']==reply['id']
    assert ok(eng.get(path+'?before='+str(first['next_before'])))['items'][0]['id']==row['id']
    assert row['id'] in [x['id'] for x in ok(eng.get(path+'?limit=1&focus='+str(row['id'])))['items']]
    deleted=ok(reception.delete(path+'/'+str(row['id'])+'?version='+str(pinned['version'])))
    assert deleted['deleted_at'] and not deleted['body'] and not deleted['photo_ids'] and not deleted['pinned']
    data=ok(eng.get(path))
    assert data['items'][0]['reply']['excerpt']=='Комментарий удалён'
    assert not data['pinned']
    assert any(x['kind']=='comment.deleted' for x in ok(eng.get(base))['history'])
    assert ok(eng.get(base))['version']==order['version']

def test_discussion_rejects_cross_order_replies_and_invalid_uploads(env):
    make,_=env
    eng=make('engineer');buyer=make('buyer')
    o1=intake(eng)['order'];o2=intake(eng,device='Другой компьютер')['order']
    p1=f"/api/orders/{o1['id']}/discussion";p2=f"/api/orders/{o2['id']}/discussion"
    row=ok(add(eng,p1,'Первый'),201)
    assert add(eng,p2,'Чужая ссылка',reply=row['id']).status_code==404
    assert add(eng,p1,'',photos=[b'not an image']).status_code==422
    assert add(eng,p1,'',photos=[img()]*6).status_code==422
    assert add(eng,p1,'').status_code==422
    uid=ok(buyer.get('/api/me'))['user']['id']
    assert add(eng,p1,'@buyer',[{'kind':'staff','id':uid}]).status_code==422
    assert len(ok(eng.get(p1))['items'])==1
    assert ok(eng.get(p2))['items']==[]
    assert ok(add(eng,p2,photos=[img()]),201)['photo_ids']
