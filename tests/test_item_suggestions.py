from app.models import User
from test_workflows import ok, intake

def test_notebook_finds_imported_inactive_staff_without_enabling_login(env):
    make,factory=env
    admin=make();engineer=make('engineer')
    with factory.begin() as db:
        old=User(login='legacy-alexey',name='Алексей Шишков',password_hash='!',roles=['engineer'],active=False)
        db.add(old);db.flush();uid=old.id
    refs=ok(engineer.get('/api/personal/references',params={'kind':'staff','q':'алексей'}))
    assert refs==[{'kind':'staff','id':uid,'label':'Алексей Шишков','active':False}]
    note=ok(engineer.post('/api/personal/notes',json={'body':'Уточнить прошлый ремонт','refs':[{'kind':'staff','id':uid}]}),201)
    assert note['refs'][0]['id']==uid and not note['refs'][0]['active']
    assert all(u['id']!=uid for u in ok(admin.get('/api/assignees')))
    with factory() as db:assert not db.get(User,uid).active

def test_repair_picker_reuses_catalog_and_history_without_cost_leak(env):
    make,_=env
    admin=make();engineer=make('engineer');buyer=make('buyer')
    old=intake(engineer,'laptop','Lenovo T480')['order']
    current=intake(engineer,'laptop','ThinkPad T490')['order']
    other=intake(engineer,'phone','Phone')['order']
    def path(o,suffix):return '/api/orders/'+str(o['id'])+suffix
    def line(o,title,kind,price):
        response=engineer.post(path(o,'/lines'),json={'version':o['version'],'title':title,'qty':1,'line_kind':kind,'unit_price':price})
        assert response.status_code in (200,201),response.text
        return response.json()
    old=line(old,'Замена дисплея','labor',180000)
    old=line(old,'Дисплей 14 IPS','part',450000)
    def add_part(o,title,estimate):
        response=engineer.post(path(o,'/parts'),json={'version':o['version'],'title':title,'qty':1,'estimated':estimate,'status':'requested'})
        assert response.status_code==201,response.text
        return response.json()
    old=add_part(old,'Дисплей 14 IPS',300000)
    other=add_part(other,'Дисплей телефонный',90000)
    current=add_part(current,'Дисплей только текущий',10000)
    catalog=ok(admin.post('/api/prices',json={'category':'laptop','model':'T480','title':'Дисплей 14 IPS','line_kind':'part','price':500000,'cost':250000,'aliases':['матрица']}),201)
    service=ok(admin.post('/api/prices',json={'category':'laptop','title':'Замена дисплея','line_kind':'labor','price':200000}),201)
    url=path(current,'/item-suggestions')
    assert buyer.get(url,params={'kind':'part'}).status_code==403
    parts=ok(engineer.get(url,params={'kind':'part','q':'дисплей'}))
    assert parts['catalog']==[{'id':catalog['id'],'source':'catalog_part','title':'Дисплей 14 IPS','model':'T480'}]
    assert len(parts['history'])==1 and parts['history'][0]['title']=='Дисплей 14 IPS'
    assert parts['history'][0]['price']==300000 and parts['history'][0]['qty']==1
    assert parts['history'][0]['source']=='part_history'
    assert 'cost' not in parts['history'][0] and 'order_id' not in parts['history'][0] and 'note' not in parts['history'][0]
    assert ok(engineer.get(url,params={'kind':'part','q':'матрица'}))['catalog'][0]['id']==catalog['id']
    history=ok(engineer.get(url,params={'kind':'line','q':'дисплея замена'}))['history']
    assert len(history)==1 and history[0]['price']==180000 and history[0]['line_kind']=='labor'
    price=ok(engineer.get('/api/prices',params={'category':'laptop','q':'дисплея замена'}))
    assert [p['id'] for p in price]==[service['id']]
    # Selecting a suggestion is read-only, adding current tariff preserves its id and price.
    assert ok(engineer.get(path(current,'')))['version']==current['version']
    response=engineer.post(path(current,'/lines'),json={'version':current['version'],'price_item_id':service['id'],'qty':1})
    assert response.status_code in (200,201),response.text
    result=response.json()
    assert result['lines'][-1]['price_item_id']==service['id'] and result['lines'][-1]['unit_price']==200000
