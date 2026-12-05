from test_workflows import ok, intake
from app.models import Order

BASE='/api/workspace/journal'

def test_staff_saved_views_and_fixed_startup_are_private(env):
    make,_=env
    engineer=make('engineer');reception=make('reception');director=make('forms-director');buyer=make('buyer')
    assert ok(engineer.get(BASE))=={'remember':True,'last':None,'views':[],'default_id':None}
    assert buyer.get(BASE).status_code==403
    refill={'category':'cartridge','assignment':'','scope':'active','sort':'oldest'}
    warranty={'warranty':'pending','scope':'all','sort':'recent'}
    repair={'category':'repair','assignment':'mine','status':'repair'}
    e=ok(engineer.put(BASE+'/last',json=refill))
    r=ok(reception.put(BASE+'/last',json=warranty))
    d=ok(director.put(BASE+'/last',json=repair))
    assert e['last']['category']=='cartridge' and r['last']['warranty']=='pending' and d['last']['assignment']=='mine'
    assert ok(make('engineer').get(BASE))==e
    saved=ok(reception.post(BASE+'/views',json={'name':'Гарантии','filters':{**warranty,'extra_value':'важное'}}),201)
    vid=saved['views'][0]['id']
    assert saved['views'][0]['filters']['extra_value']=='важное'
    assert ok(engineer.get(BASE))['views']==[]
    assert engineer.put(BASE+'/default',json={'view_id':vid}).status_code==404
    assert engineer.put(BASE+'/views/'+vid,json={'name':'Чужая','filters':repair}).status_code==404
    assert reception.post(BASE+'/views',json={'name':' гарантии ','filters':warranty}).status_code==409
    fixed=ok(reception.put(BASE+'/default',json={'view_id':vid}))
    assert fixed['default_id']==vid and not fixed['remember'] and fixed['last'] is None
    assert ok(reception.put(BASE+'/last',json=repair))==fixed
    assert ok(make('reception').get(BASE))==fixed
    enabled=ok(reception.put(BASE+'/remember',json={'remember':True}))
    assert enabled['remember']
    last=ok(reception.put(BASE+'/last',json={**warranty,'extra_value':'private transient'}))
    assert 'extra_value' not in last['last']
    assert reception.put(BASE+'/last',json={'status':'made-up'}).status_code==422
    p=ok(reception.get('/api/workspace'))['preferences']
    ok(reception.put('/api/workspace',json={**p,'category':'cartridge'}))
    assert ok(reception.get(BASE))['last'] is None
    assert ok(reception.get(BASE))['views'][0]['id']==vid
    removed=ok(reception.delete(BASE+'/views/'+vid))
    assert removed['default_id'] is None and not removed['views']
    assert ok(engineer.get(BASE))==e

def test_warranty_filters_use_actual_return_link_and_match_summary(env):
    make,factory=env
    a=make('engineer')
    source=intake(a)['order']
    pending=intake(a,device='Гарантийный ноутбук')['order']
    covered=intake(a,device='Гарантийный принтер')['order']
    rejected=intake(a,device='Гарантийный планшет')['order']
    refill=intake(a,'cartridge','HP 85A')['order']
    with factory.begin() as db:
        for order,state in [(pending,'pending'),(covered,'covered'),(rejected,'not_covered')]:
            o=db.get(Order,order['id']);o.return_order_id=source['id'];o.warranty_decision=state
    for kind,expected in [('returns',{pending['id'],covered['id'],rejected['id']}),('pending',{pending['id']}),('covered',{covered['id']}),('not_covered',{rejected['id']})]:
        query='?warranty='+kind+'&scope=all'
        assert {o['id'] for o in ok(a.get('/api/orders'+query))}==expected
        assert sum(ok(a.get('/api/order-summary'+query)).values())==len(expected)
    assert not ok(a.get('/api/orders?warranty=pending&category=cartridge'))
    assert {o['id'] for o in ok(a.get('/api/orders?category=cartridge'))}=={refill['id']}
    assert a.get('/api/orders?warranty=unknown').status_code==422
