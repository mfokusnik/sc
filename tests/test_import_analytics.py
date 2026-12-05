from io import BytesIO
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import json
from openpyxl import Workbook
from app.models import Order, Client, LegacyImport
from sqlalchemy import select, func

def xlsx(rows):
    book=Workbook();ws=book.active;ws.title='Архив'
    for row in rows:ws.append(row)
    b=BytesIO();book.save(b);book.close();return b.getvalue()

def send(c,raw,cfg=None,commit=False):
    files={'file':('archive.xlsx',raw,'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')}
    if cfg is None:return c.post('/api/import/inspect',files=files,data={'kind':'orders'})
    return c.post('/api/import/run',files=files,data={'config':json.dumps(cfg,ensure_ascii=False),'commit':str(commit).lower()})

def test_import_mapping_duplicate_and_analytics(env):
    make,factory=env;admin=make();engineer=make('engineer')
    assert admin.get('/api/settings').json()['timezone']=='Asia/Novosibirsk'
    local_today=datetime.now(timezone.utc).astimezone(ZoneInfo('Asia/Novosibirsk')).date()
    day=local_today-timedelta(days=10);finish=day+timedelta(days=2)
    old=day-timedelta(days=40)
    headers=['Номер заявки','ФИО','Телефон','Модель','Статус','Дата приёма','Дата выдачи','Сумма','Дата оплаты','Категория','Гарантия']
    rows=[headers,['OLD-001','Иванов','89000000123','Ноутбук A','Закрыт',old.isoformat(),(old+timedelta(days=1)).isoformat(),1000,(old+timedelta(days=1)).isoformat(),'Лэптоп',3],['OLD-002','Иванов','+79000000123','Ноутбук A','Закрыт',day.isoformat(),finish.isoformat(),2000,finish.isoformat(),'Лэптоп',6],['OLD-003','Петров','89000000456','Ноутбук B','Ожидание',day.isoformat(),None,500,None,'Лэптоп',None]]
    raw=xlsx(rows)
    assert send(engineer,raw).status_code==403
    inspect=send(admin,raw);assert inspect.status_code==200,inspect.text
    info=inspect.json(); assert info['count']==3 and info['suggestions']['name']=='1'
    cfg={'kind':'orders','source':'Прежняя CRM','sheet':'Архив','header_row':1,
        'mapping':dict(zip(['external_id','name','phone','device','status','created_at','issued_on','amount','paid_at','category','warranty'],map(str,range(11)))),
        'statuses':{'Закрыт':'issued','Ожидание':'waiting_parts'},'categories':{'Лэптоп':'laptop'}}
    bad=send(admin,raw,{**cfg,'statuses':{}});assert bad.status_code==200 and bad.json()['error_count']==3
    preview=send(admin,raw,cfg);assert preview.status_code==200,preview.text
    v=preview.json();assert v['ready']==3 and not v['error_count']
    assert admin.get('/api/orders').json()==[]
    assert send(admin,raw,{**cfg,'token':'wrong'},True).status_code==409
    result=send(admin,raw,{**cfg,'token':v['token']},True);assert result.status_code==200,result.text
    assert result.json()['imported']==3
    assert len(admin.get('/api/client-directory').json()['items'])==2
    found=admin.get('/api/orders?q=OLD-002').json();assert len(found)==1 and found[0]['paid_total']==200000
    assert found[0]['attributes']['legacy_number']=='OLD-002'
    o=admin.get('/api/orders/'+str(found[0]['id'])).json()
    assert o['paid_by'] is None and o['issued_on']==finish.isoformat() and o['lines'][0]['warranty_months']==6
    retry=send(admin,raw,cfg).json();assert retry['skipped']==3 and retry['ready']==0
    changed=[list(r) for r in rows];changed[2][7]=999
    conflict=send(admin,xlsx(changed),cfg).json();assert conflict['error_count']==1
    start=day-timedelta(days=1)
    r=admin.get('/api/analytics',params={'start':start.isoformat(),'end':local_today.isoformat(),'category':'laptop'})
    assert r.status_code==200,r.text
    data=r.json();a=data['current']
    assert a['received']==2 and a['issued']==1 and a['paid_total']==200000 and a['average_paid']==200000
    assert a['median_days']==2 and a['p90_days']==2 and a['repeat_clients']==1
    assert data['backlog']['total']==1 and data['backlog']['oldest'][0]['device']=='Ноутбук B'
    assert sum(x['paid_total'] for x in data['trend'])==200000
    assert data['services'][0]['qty']==1
    assert engineer.get('/api/analytics').status_code==403
    assert admin.get('/api/analytics?start=2000-01-01&end=2002-01-01').status_code==422

def test_import_formula_and_clients_only(env):
    make,factory=env;admin=make()
    raw=xlsx([['Клиент','Телефон'],['Иванов','89000000123'],['=1+1','89000000456']])
    cfg={'kind':'clients','source':'CRM','sheet':'Архив','mapping':{'name':'0','phone':'1'}}
    v=send(admin,raw,cfg).json()
    assert v['ready']==1 and v['error_count']==1
    assert send(admin,raw,{**cfg,'token':v['token']},True).status_code==422
    assert admin.get('/api/client-directory').json()['total']==0
    valid=xlsx([['Клиент','Телефон'],['Иванов','89000000123']])
    v=send(admin,valid,cfg).json()
    assert send(admin,valid,{**cfg,'token':v['token']},True).json()['imported']==1
    assert send(admin,valid,cfg).json()['skipped']==1

def test_payment_by_date_not_intake_period(env):
    make,factory=env;admin=make()
    today=datetime.now(timezone.utc).astimezone(ZoneInfo('Asia/Novosibirsk')).date()
    r=admin.post('/api/orders',json={'name':'Клиент','phone':'89000000000','category':'pc','device':'ПК','issue':'Тест'})
    assert r.status_code==201
    oid=r.json()['order']['id']
    with factory.begin() as db:
        o=db.get(Order,oid);o.created_at=datetime.now(timezone.utc).replace(tzinfo=None)-timedelta(days=90)
        o.paid_at=datetime.now(timezone.utc).replace(tzinfo=None);o.paid_total=123000
    r=admin.get('/api/analytics',params={'start':today.isoformat(),'end':today.isoformat()})
    assert r.status_code==200,r.text
    a=r.json()['current'];assert a['received']==0 and a['paid_total']==123000 and a['paid_count']==1
