from sqlalchemy import select,func
from app.models import Client,Order
from test_workflows import ok

def test_exact_phone_large_directory_and_reuse(env):
    make,factory=env; staff=make('reception');buyer=make('buyer')
    with factory.begin() as db:
        db.add_all(Client(name=f'Контакт {i}',phone=f'7901{i:07d}',phone_key=f'7901{i:07d}') for i in range(20000))
        db.add(Client(name='Иван Петров',phone='8 (900) 123-45-67',phone_key='79001234567'))
    assert ok(staff.get('/api/clients/phone-match?q=8900'))['complete'] is False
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
    assert 'Работа в сервисном центре' in ok(buyer.get('/api/guide'))['markdown']
