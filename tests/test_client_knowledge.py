from sqlalchemy import select,func
from app.models import Client,Order
from test_workflows import ok

def test_exact_phone_large_directory_and_reuse(env):
    make,factory=env; staff=make('reception');buyer=make('buyer')
    with factory.begin() as db:
        db.add_all(Client(name=f'Контакт {i}',phone=f'7901{i:07d}',phone_key=f'7901{i:07d}') for i in range(20000))
        db.add(Client(name='Иван Петров',phone='8 (900) 123-45-67',phone_key='79001234567'))
    partial=ok(staff.get('/api/clients/phone-match?q=8900'))
    assert partial['complete'] is False and any(x['name']=='Иван Петров' for x in partial['items'])
    assert any(x['name']=='Иван Петров' for x in ok(staff.get('/api/clients/name-match?q=Пет%20Ив')))
    for value in ('89001234567','+7 (900) 123-45-67','9001234567'):
        m=ok(staff.get('/api/clients/phone-match',params={'q':value}))
        assert len(m['items'])==1 and not m['multiple'] and m['items'][0]['name']=='Иван Петров'
    cid=m['items'][0]['id']
    body={'phone':'89001234567','category':'laptop','device':'ThinkPad T480','issue':'Не включается'}
    o=ok(staff.post('/api/orders',json=body),201)['order'];assert o['client']['id']==cid
    o=ok(staff.post('/api/orders',json={**body,'name':'иван петров'}),201)['order'];assert o['client']['id']==cid
    batch=ok(staff.post('/api/cartridge-intake',json={'phone':'89001234567','rows':[{'model':'85A'}]}),201)
    assert batch['client']['id']==cid
    other=ok(staff.post('/api/orders',json={**body,'name':'Мария Петрова'}),201)['order']
    assert other['client']['id']!=cid
    m=ok(staff.get('/api/clients/phone-match?q=89001234567'))
    assert m['multiple'] and len(m['items'])==2
    assert staff.post('/api/orders',json=body).status_code==422
    assert buyer.get('/api/clients/phone-match?q=89001234567').status_code==403
    with factory() as db:assert db.scalar(select(func.count(Client.id)))==20002

def test_reference_search_issued_cases_no_client_projection(env):
    make,factory=env; eng=make('engineer');buyer=make('buyer')
    p={'name':'Секретный клиент','phone':'89001234567','category':'laptop','device':'ThinkPad T480','issue':'Не включается'}
    done=ok(eng.post('/api/orders',json=p),201)['order']
    live=ok(eng.post('/api/orders',json={**p,'device':'ThinkPad T480'}),201)['order']
    with factory.begin() as db:
        o=db.get(Order,done['id']);o.status='issued';o.diagnosis='Заменён неисправный разъём питания';o.internal_note='Личная заметка'
        o=db.get(Order,live['id']);o.diagnosis='Незавершённая проверка'
    r=eng.get('/api/knowledge',params={'category':'laptop','device':'ThinkPad T480','symptom':'Не включается'})
    assert r.status_code==200,r.text
    data=r.json();assert data['references'] and [x['id'] for x in data['cases']]==[done['id']]
    assert 'Секретный клиент' not in r.text and '89001234567' not in r.text and 'Личная заметка' not in r.text
    assert ok(eng.get('/api/knowledge',params={'category':'laptop','device':'ThinkPad T480','exclude':done['id']}))['cases']==[]
    assert buyer.get('/api/knowledge?category=laptop&symptom=шум').status_code==403
    assert 'Документация SC' in ok(buyer.get('/api/guide'))['markdown']


def test_knowledge_history_summary_only_exact_completed_cases(env):
    from app.models import OrderLine
    make,factory=env; eng=make('engineer')
    p={'name':'Клиент','phone':'89001234567','category':'printer','device':'HP M404','issue':'Не захватывает бумагу'}
    ids=[]
    for extra in ({},{},{},{'issue':'Не печатает'},{'device':'HP M402'},{}):
        ids.append(ok(eng.post('/api/orders',json={**p,**extra}),201)['order']['id'])
    with factory.begin() as db:
        for i,oid in enumerate(ids):
            o=db.get(Order,oid);o.diagnosis='Результат диагностики'
            o.status='issued' if i<5 else 'repair'
            db.add(OrderLine(order_id=oid,title='Замена ролика',line_kind='labor',qty=1,unit_price=10000))
        db.add(OrderLine(order_id=ids[0],title='Замена ролика',line_kind='labor',qty=2,unit_price=10000))
        db.add(OrderLine(order_id=ids[1],title='Ролик',line_kind='part',qty=1,unit_price=10000))
    data=ok(eng.get('/api/knowledge',params={'category':'printer','device':'hp m404','symptom':'не захватывает бумагу'}))
    assert data['references']
    assert data['history_summary']=={'sample_size':3,'limited':False,'exact_model':True,'works':[{'title':'Замена ролика','orders':3}]}
    assert {x['id'] for x in data['cases'][:3]}==set(ids[:3])
    assert ids[5] not in {x['id'] for x in data['cases']}
    assert ok(eng.get('/api/knowledge',params={'category':'printer','device':'HP M404','symptom':'Не захватывает бумагу','exclude':ids[0]}))['history_summary'] is None


def test_knowledge_abbreviations_and_symptom_aliases(env):
    make,factory=env;eng=make('engineer')
    def done(category,device,issue):
        o=ok(eng.post('/api/orders',json={'name':'Клиент','phone':'89001234567','category':category,
            'device':device,'issue':issue}),201)['order']
        with factory.begin() as db:
            row=db.get(Order,o['id']);row.status='issued';row.diagnosis='Осмотр выполнен'
        return o['id']
    match=done('laptop','XQZ-42','Нет питания')
    other=done('laptop','XQZ-42','Разбит корпус')
    wrong_category=done('phone','XQZ-42','Нет питания')
    data=ok(eng.get('/api/knowledge',params={'category':'laptop','symptom':'не вкл'}))
    assert [c['id'] for c in data['cases']]==[match]
    assert data['symptom_groups']==[{'key':'power','label':'Нет питания / запуска'}]
    assert any(r['title']=='Нет питания / нет запуска' for r in data['references'])
    assert data['history_summary'] is None
    data=ok(eng.get('/api/knowledge',params={'category':'laptop','device':'XQZ-42','symptom':'не вкл'}))
    assert data['cases'][0]['id']==match
    assert wrong_category not in {c['id'] for c in data['cases']}
    printer=done('printer','M404','Не захватывает бумагу')
    data=ok(eng.get('/api/knowledge',params={'category':'printer','symptom':'зажёвывает бумагу'}))
    assert data['cases'][0]['id']==printer
    assert any(g['key']=='paper_feed' for g in data['symptom_groups'])

def test_shared_phone_and_scoped_history(env):
    make,factory=env
    staff=make('reception')
    body={'phone':'89001234567','category':'printer','issue':'Шум'}
    first=ok(staff.post('/api/orders',json={**body,'name':'Анна','device':'Принтер A'}),201)['order']
    second=ok(staff.post('/api/orders',json={**body,'name':'Инна','device':'Принтер B'}),201)['order']
    with factory.begin() as db:
        order=db.get(Order,first['id'])
        order.attributes={**order.attributes,'legacy_number':'N-900','legacy_raw':['исходная строка']}
    matches=ok(staff.get('/api/clients/phone-match',params={'q':body['phone'],'name':'Анн'}))
    assert matches['multiple'] and len(matches['items'])==1
    assert matches['items'][0]['last_device']=='Принтер A'
    path='/api/client-directory/'+str(first['client']['id'])
    refill=ok(staff.post('/api/cartridge-intake',json={'client_id':first['client']['id'],'rows':[{'model':'85A'}]}),201)
    assert refill['client']['id']==first['client']['id']
    for term in ('N-900', 'Принтер', 'Шум'):
        history=ok(staff.get(path,params={'q':term,'kind':'repair'}))
        assert history['total']==1 and history['orders'][0]['id']==first['id']
        assert 'legacy_raw' not in history['orders'][0]['attributes']
    assert ok(staff.get(path,params={'kind':'refill'}))['total']==1
    assert ok(staff.get(path,params={'q':second['device']}))['total']==0
    assert ok(staff.get('/api/orders/'+str(first['id'])))['attributes']['legacy_raw']
