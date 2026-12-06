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
    assert any(x['label']=='buyer' for x in ok(reception.get(path+'/references?kind=staff')))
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
    assert add(eng,p1,'@buyer',[{'kind':'staff','id':uid}]).status_code==201
    assert not ok(buyer.get('/api/notifications'))['items']
    assert len(ok(eng.get(p1))['items'])==2
    assert ok(eng.get(p2))['items']==[]
    assert ok(add(eng,p2,photos=[img()]),201)['photo_ids']

def test_teamwork_scoped_purchase_and_subscription(env):
    make,_=env
    admin,eng,reception,buyer,director=[make(x) for x in ('admin','engineer','reception','buyer','forms-director')]
    uid=ok(eng.get('/api/me'))['user']['id']
    o=intake(reception)['order'];base=f"/api/orders/{o['id']}";path=base+'/discussion'
    o=ok(reception.patch(base,json={'version':o['version'],'assignee_id':uid}))
    assert ok(eng.get(path))['subscribed']
    assert ok(reception.get(path))['subscribed']
    assert not ok(director.get(path))['subscribed']
    ok(director.put(path+'/subscription',json={'enabled':True}))
    first=ok(add(eng,path,'Проверка охлаждения',photos=[img()]),201)
    assert ok(director.get(path))['unread']==1
    assert ok(reception.get('/api/orders'))[0]['discussion_unread']==1
    assert ok(reception.get(path+'?q=охлаждения'))['items'][0]['id']==first['id']
    assert ok(reception.get(path+'?q=несуществующее'))['items']==[]
    ok(reception.post(path+'/read',json={'through':first['id']}))
    assert ok(reception.get(path))['unread']==0
    assert ok(reception.get('/api/orders'))[0]['discussion_unread']==0
    reaction=ok(reception.put(path+'/'+str(first['id'])+'/reaction',json={'kind':'done','enabled':True}))
    assert reaction['reactions']==[{'kind':'done','count':1,'mine':True,'staff':['reception']}]
    second=ok(director.put(path+'/'+str(first['id'])+'/reaction',json={'kind':'done','enabled':True}))
    assert second['reactions'][0]['count']==2
    assert second['version']==first['version']
    assert ok(eng.get(base))['version']==o['version']
    ok(director.put(path+'/subscription',json={'enabled':False}))
    second=ok(add(eng,path,'Новая запись'),201)
    assert ok(director.get(path))['unread']==1 # old unread is retained; no extra notification
    # Purchase conversation is isolated, including file and reply access.
    o=ok(eng.post(base+'/parts',json={'version':o['version'],'title':'Вентилятор','estimated':120000,'status':'requested'}),201)
    pid=o['parts'][0]['id'];suffix='?part_id='+str(pid)
    assert ok(buyer.get(path+suffix))['items']==[]
    part=ok(add(buyer,path+suffix,'Фото разъёма',photos=[img()]),201)
    assert part['photo_ids']
    assert ok(eng.get(path+suffix))['items'][0]['id']==part['id']
    assert len(ok(eng.get(path))['items'])==2
    assert add(buyer,path+suffix,'Ответ на закрытый контекст',reply=first['id']).status_code==404
    aid=part['photo_ids'][0]
    assert buyer.get(path+'/'+str(part['id'])+'/photo/'+str(aid)+suffix).content==img()
    assert buyer.get(path+'/'+str(first['id'])+'/photo/'+str(first['photo_ids'][0])+suffix).status_code==404
    assert buyer.get(path).status_code==403
    assert ok(buyer.get(path+'/references?kind=service&part_id='+str(pid)))==[]
    reply=ok(add(eng,path+suffix,'Подходит',reply=part['id']),201)
    notification=ok(buyer.get('/api/notifications'))['items'][0]
    assert notification['comment_id']==reply['id'] and notification['part_id']==pid
    assert ok(buyer.get(path+suffix))['subscribed']
    assert ok(eng.get(base))['version']==o['version']

def test_parallel_staff_comments_do_not_overwrite_order_or_each_other(env):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    make,_=env
    reception=make('reception');eng=make('engineer');director=make('forms-director')
    o=intake(reception)['order'];base=f"/api/orders/{o['id']}";path=base+'/discussion'
    barrier=Barrier(2)
    def send(client,body):
        barrier.wait(timeout=5)
        return ok(add(client,path,body),201)
    with ThreadPoolExecutor(max_workers=2) as pool:
        a=pool.submit(send,eng,'Измерения инженера')
        b=pool.submit(send,director,'Решение руководителя')
        assert a.result(timeout=15)['id']!=b.result(timeout=15)['id']
    assert {r['body'] for r in ok(reception.get(path))['items']}=={'Измерения инженера','Решение руководителя'}
    assert ok(reception.get(base))['version']==o['version']
    assert ok(reception.get(path))['unread']==2


def test_inactive_employee_can_be_mentioned(env):
    from app.models import User
    from sqlalchemy import select
    make,factory=env
    admin=make();order=intake(admin)['order'];path=f"/api/orders/{order['id']}/discussion"
    with factory.begin() as db:
        staff=db.scalar(select(User).where(User.login=='engineer'));staff.active=False;uid=staff.id
    result=ok(admin.get(path+'/references?kind=staff&q=engineer'))
    assert result[0]['id']==uid and not result[0]['active']
    row=ok(add(admin,path,'@engineer',[{'kind':'staff','id':uid}],photos=[img()]),201)
    assert row['refs'][0]['id']==uid and row['photo_ids']


def test_unicode_comment_json_and_multipart_with_staff_avatar(env):
    from app.models import StaffProfile
    make,factory=env
    a=make();eng=make('engineer');uid=ok(eng.get('/api/me'))['user']['id']
    with factory.begin() as db:
        db.add(StaffProfile(user_id=uid,position='Инженер',avatar_version='a'*64))
    o=intake(a)['order'];path=f"/api/orders/{o['id']}/discussion"
    text='Ёжик 😃 🛠️ **проверка** ~ зачёркивание ~~текст~~ # @ % _ \\ < > & " \'\n- пункт\n> цитата'
    key=uuid4().hex
    body={'body':text,'refs':[],'request_key':key}
    row=ok(eng.post(path+'/text',json=body),201)
    assert row['body']==text and row['person']['avatar_version']=='a'*64 and row['person']['position']=='Инженер'
    assert ok(a.get(path))['items'][0]['person']['id']==uid
    assert ok(a.get(path+'/references?kind=staff&q=Инженер'))[0]['avatar_version']=='a'*64
    assert ok(eng.post(path+'/text',json=body),201)['id']==row['id']
    photo=ok(add(eng,path,text,photos=[img()]),201)
    assert photo['body']==text and photo['photo_ids']
    edit=ok(eng.patch(path+'/'+str(row['id']),json={'version':row['version'],'body':text+' ✅','refs':[]}))
    assert edit['body']==text+' ✅'
    assert eng.post(path+'/text',json={**body,'request_key':uuid4().hex,'body':'bad\x00text'}).status_code==422
    assert len(ok(a.get(path))['items'])==2


def test_discussion_unexpected_error_has_safe_diagnostic_code(env,monkeypatch,caplog):
    import app.discussion as discussion_module
    make,_=env;a=make()
    o=intake(a)['order'];path=f"/api/orders/{o['id']}/discussion"
    def fail(*args,**kwargs):
        raise RuntimeError('private message must not be logged')
    monkeypatch.setattr(discussion_module,'create_comment',fail)
    response=a.post(path+'/text',json={'body':'private message must not be logged','request_key':uuid4().hex})
    assert response.status_code==500
    code=response.json()['detail'].split('Код: ')[1]
    assert len(code)==10 and code in caplog.text
    assert 'RuntimeError' in caplog.text and 'private message must not be logged' not in caplog.text
