from uuid import uuid4
from test_workflows import ok
from app.models import PriceItem, TonerMovement, RefillCost
from sqlalchemy import select, func

def test_refill_costs_wages_and_no_duplicate_consumption(env):
    make,factory=env;admin=make();eng=make('engineer')
    base='/api/refill-economics'
    assert eng.get(base).status_code==403
    uid=ok(eng.get('/api/me'))['user']['id']
    ok(admin.put('/api/wage-policy',json={'rules':{},'refill_fixed':5000}))
    with factory.begin() as db:
        p=PriceItem(category='cartridge',model='Test 85',title='Заправка Test 85',price=65000,cost=0,line_kind='labor',wage_mode='inherit',wage_value=0)
        db.add(p);db.flush();pid=p.id
    m=ok(admin.post(base+'/materials',json={'title':'Тестовый тонер','minimum':200}),201)['id']
    receipt={'material_id':m,'grams':1000,'cost':150000,'request_key':str(uuid4())}
    first=ok(admin.post(base+'/receipts',json=receipt),201)
    assert ok(admin.post(base+'/receipts',json=receipt),201)['id']==first['id']
    ok(admin.put(base+'/norms/'+str(pid),json={'material_id':m,'grams':100}))
    chip=ok(admin.post(base+'/materials',json={'title':'Чип','unit':'pcs'}),201)['id']
    ok(admin.post(base+'/receipts',json={'material_id':chip,'grams':10,'cost':10000,'request_key':str(uuid4())}),201)
    ok(admin.put(base+'/extra-norms/'+str(pid),json={'material_id':chip,'grams':1}))
    o=ok(eng.post('/api/orders',json={'name':'Тест','phone':'89001234567','category':'cartridge','device':'Test 85','issue':'Заправка'}),201)['order']
    url='/api/orders/'+str(o['id'])
    o=ok(eng.patch(url,json={'version':o['version'],'assignee_id':uid,'status':'repair'}))
    o=ok(eng.post(url+'/lines',json={'version':o['version'],'price_item_id':pid,'qty':2}),201)
    o=ok(eng.patch(url,json={'version':o['version'],'status':'ready'}))
    o=ok(eng.patch(url,json={'version':o['version'],'status':'repair'}))
    o=ok(eng.patch(url,json={'version':o['version'],'status':'ready'}))
    o=ok(eng.patch(url+'/payment',json={'version':o['version'],'paid':True,'issue':True}))
    result=ok(admin.get(base))
    assert next(m for m in result['materials'] if m['id']!=chip)['grams']==800
    assert next(m for m in result['materials'] if m['id']==chip)['grams']==8
    assert next(m for m in result['materials'] if m['id']!=chip)['stock_cost']==120000
    assert result['purchases']==160000 and result['used_cost']==32000
    assert result['covered_count']==1 and result['revenue']==130000
    assert result['accrued']==10000 and result['contribution']==88000
    assert ok(eng.get('/api/wages/mine'))['account']['balance']==10000
    with factory() as db:
        assert db.scalar(select(func.count(TonerMovement.id)))==4
        assert db.get(RefillCost,o['id']).complete

def test_debit_rounding_preserves_remaining_value():
    from app.refill_economics import debit
    from app.models import TonerMaterial
    m=TonerMaterial(title='x',grams=3,stock_cost=100,minimum=0)
    assert [debit(m,1) for _ in range(3)]==[33,34,33]
    assert m.grams==m.stock_cost==0
