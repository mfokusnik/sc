from fastapi.testclient import TestClient
from sqlalchemy import select,func
from app import main,public_site
from app.models import InternalTag,InternalTagAssignment,Order
from test_workflows import ok

API='/api/internal-tags'

def intake(staff,name='Тестовый клиент',phone='89001234567',**extra):
    return ok(staff.post('/api/orders',json={'name':name,'phone':phone,'category':'laptop',
        'device':'Тестовая техника','issue':'Не включается',**extra}),201)['order']

def test_advisory_tags_scope_reuse_visibility_and_permissions(env):
    make,factory=env
    admin=make('admin'); staff=make('reception'); engineer=make('engineer'); buyer=make('buyer')
    order=intake(staff); cid=order['client']['id']; oid=order['id']
    def create(scope,name,visible=False):
        return ok(admin.post(API+'/settings',json={'scope':scope,'name':name,'icon':'tag',
                                                   'show_in_summary':visible}),201)
    regular=create('client','Постоянный клиент',True)
    private=create('client','Ранее был спор')
    job=create('order','Сохранить данные',True)
    assert staff.post(API+'/settings',json={'scope':'client','name':'Новый'}).status_code==403
    assert staff.put(API+'/settings/'+str(regular['id']),json={'name':'Новое'}).status_code==403
    assert admin.post(API+'/settings',json={'scope':'client','name':'  ПОСТОЯННЫЙ   КЛИЕНТ  '}).status_code==409
    assert admin.post(API+'/settings',json={'scope':'client','name':'X','icon':'<svg>'}).status_code==422
    c=f'{API}/client/{cid}'; o=f'{API}/order/{oid}'
    assert staff.post(c,json={'tag_id':job['id']}).status_code==422
    assert staff.post(o,json={'tag_id':regular['id']}).status_code==422
    assert staff.post(c,json={'tag_id':regular['id']},headers={'X-CSRF-Token':''}).status_code==403
    a=ok(staff.post(c,json={'tag_id':regular['id'],'note':'Уточнить договорённость'}),201)
    private_a=ok(staff.post(c,json={'tag_id':private['id']}),201)
    ok(engineer.post(o,json={'tag_id':job['id']}),201)
    assert staff.post(c,json={'tag_id':regular['id']}).status_code==409
    assert buyer.get(c).status_code==403
    assert buyer.get(f'{API}/summary/client?ids={cid}').status_code==403
    assert TestClient(main.app).get(c).status_code==401
    assert len(ok(engineer.get(c)))==2
    assert ok(engineer.get(c))[0]['actor_name']=='reception'
    summary=ok(engineer.get(f'{API}/summary/client?ids={cid}'))
    assert summary=={str(cid):[{'id':regular['id'],'icon':'tag','name':regular['name']}]}
    assert 'note' not in summary[str(cid)][0]
    assert ok(engineer.get(f'{API}/summary/order?ids={oid}'))[str(oid)][0]['id']==job['id']
    assert staff.get(f'{API}/summary/client?ids=1,garbage').status_code==422
    # Annotation does not mutate the order, price or version.
    latest=ok(staff.get(f'/api/orders/{oid}'))
    for field in ('version','status','total','paid_at'):
        assert latest[field]==order[field]
    # A new order for the same contact retains client tags, but not prior order tags.
    second=intake(staff,client_id=cid)
    assert second['client']['id']==cid and ok(staff.get(f'{API}/order/{second["id"]}'))==[]
    assert len(ok(staff.get(c)))==2
    # Shared phone is not an identity.
    different=intake(staff,name='Другой человек')
    assert different['client']['id']!=cid
    assert ok(staff.get(f'{API}/client/{different["client"]["id"]}'))==[]
    # Do not include annotations in regular client/order payloads.
    assert private['name'] not in staff.get(f'/api/orders/{oid}').text
    assert private['name'] not in staff.get(f'/api/client-directory/{cid}').text
    assert TestClient(public_site.app).get(c).status_code==404
    # A nonmatching target cannot remove a tag, even if the association ID is known.
    assert staff.delete(f'{o}/{a["id"]}').status_code==404
    edit={'name':regular['name'],'icon':'star','show_in_summary':False,'active':True}
    ok(admin.put(f'{API}/settings/{regular["id"]}',json=edit))
    assert ok(staff.get(f'{API}/summary/client?ids={cid}'))=={str(cid):[]}
    assert len(ok(staff.get(c)))==2
    ok(admin.put(f'{API}/settings/{regular["id"]}',json={**edit,'active':False,'show_in_summary':True}))
    assert not any(t['id']==regular['id'] for t in ok(staff.get(API+'/catalog/client')))
    assert any(t['id']==regular['id'] and not t['active'] for t in ok(staff.get(c)))
    assert staff.post(f'{API}/client/{different["client"]["id"]}',json={'tag_id':regular['id']}).status_code==422
    ok(staff.delete(f'{c}/{private_a["id"]}'))
    assert len(ok(staff.get(c)))==1

def test_quick_create_is_reusable_and_hidden_until_admin_enables(env):
    make,factory=env
    staff=make('engineer');admin=make('admin')
    order=intake(staff)
    oid=order['id'];cid=order['client']['id']
    c=f'{API}/client/{cid}';o=f'{API}/order/{oid}'
    assert staff.post(c,json={'new_tag':{'name':'Особая метка','show_in_summary':True}}).status_code==422
    ok(staff.post(c,json={'new_tag':{'name':'Особая метка','icon':'info','description':'Проверить договорённость'},'note':'Подробность'}),201)
    template=ok(staff.get(API+'/catalog/client'))[0]
    assert template['name']=='Особая метка' and not template['show_in_summary']
    ok(staff.post(o,json={'new_tag':{'name':'Особая метка','icon':'info'}}),201)
    second=intake(staff,name='Другой клиент',phone='89002222222')
    ok(staff.post(f'{API}/client/{second["client"]["id"]}',json={'new_tag':{'name':'ОСОБАЯ МЕТКА'}}),201)
    with factory() as db:
        assert db.scalar(select(func.count(InternalTag.id)))==2
        assert db.scalar(select(func.count(InternalTagAssignment.id)))==3
    assert ok(staff.get(f'{API}/summary/client?ids={cid}'))=={str(cid):[]}
    ok(admin.put(f'{API}/settings/{template["id"]}',json={'name':template['name'],'icon':'info','show_in_summary':True}))
    assert ok(staff.get(f'{API}/summary/client?ids={cid}'))[str(cid)][0]['name']==template['name']

def test_tags_do_not_enter_print_or_public_tracking(env,monkeypatch):
    from app import db
    make,factory=env
    staff=make('admin')
    data=ok(staff.get('/api/website-settings'))['settings']
    data['tracking']=True
    ok(staff.put('/api/website-settings',json=data))
    created=ok(staff.post('/api/orders',json={'name':'Проверка','phone':'89001234567',
                      'category':'laptop','device':'Техника','issue':'Диагностика'}),201)
    order=created['order'];oid=order['id'];cid=order['client']['id']
    secret='PRIVATE-TAG-ANNOTATION'
    ok(staff.post(f'{API}/client/{cid}',json={'new_tag':{'name':secret},'note':'PRIVATE-TAG-NOTE'}),201)
    ok(staff.post(f'{API}/order/{oid}',json={'new_tag':{'name':secret}}),201)
    token=ok(staff.post(f'/api/orders/{oid}/customer-link'))['url'].rsplit('/',1)[1]
    receipt=staff.get('/print/'+str(created['document_id']))
    assert receipt.status_code==200 and secret not in receipt.text and 'PRIVATE-TAG-NOTE' not in receipt.text
    def dep():
        with factory() as session: yield session
    monkeypatch.setitem(public_site.app.dependency_overrides,db.db_session,dep)
    public=TestClient(public_site.app)
    tracking=public.post('/t/'+token,data={'phone':'89001234567'})
    assert tracking.status_code==200 and secret not in tracking.text and 'PRIVATE-TAG-NOTE' not in tracking.text
