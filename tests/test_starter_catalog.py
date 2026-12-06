"""Cold-start regression: useful references with no invented business records."""
from fastapi.testclient import TestClient
from sqlalchemy import select,delete,func
from app.main import app
from app.models import User,LoginSession,SetupState,Organization,Order,Client,PriceItem,PartRequest,OrderLine,WageEntry
from app.starter_catalog import MODELS,UNPRICED_CARTRIDGES,WORKS,PARTS,TYPES,PRESETS,reference_models,model_suggestions,cartridge_suggestions,item_templates
from app.starter_prices import ROWS
from app.cartridge_models import exact_model_key,exact_tariff_model

def test_starter_data_has_no_ambiguous_exact_tariffs_or_fake_prices():
    keys={}
    for category,model,title,price,aliases,kind,evidence in ROWS:
        assert price>0 and evidence and title
        if category!='cartridge':continue
        for alias in (model,*aliases):
            key=exact_model_key(alias)
            assert key not in keys or keys[key]==model,(alias,keys.get(key),model)
            keys[key]=model
    for name in ('Brother DR-1075','Brother TN-1075','DR-2275','CF219A','CF232A','TK-5240','TK-5240C','Xerox 3140','Xerox 3100','Xerox 3119'):
        assert not any(exact_tariff_model(name,m,a) for c,m,t,p,a,k,e in ROWS if c=='cartridge'),name
    assert cartridge_suggestions('TN 1075')[0]['value']=='Brother TN-1075'
    assert cartridge_suggestions('DR-1075')[0]['value']=='Brother DR-1075'
    assert cartridge_suggestions('Canon 052H')[0]['value']=='Canon 052H'
    assert {x['value'] for x in cartridge_suggestions('Xerox 3140')}=={'Xerox 108R00908','Xerox 108R00909'}
    assert all('DR-' not in row['value'] for row in cartridge_suggestions('TN1075'))
    for category in TYPES:
        assert WORKS[category] and PARTS[category] and PRESETS[category]
        names=reference_models(category)
        assert len(names)==len(set(x.casefold() for x in names))
        assert all('price' not in row for row in item_templates(category,'line',''))
        assert all('price' not in row for row in item_templates(category,'part',''))
    assert model_suggestions('laptop','ноутбук lenovo b590')==[{'value':'Lenovo B590','uses':0}]
    assert model_suggestions('laptop','lenovo b590',[])==[]
    assert cartridge_suggestions('TN-1075',[])==[]
    assert item_templates('phone','line','дисплей',['Замена дисплея'])==[]
    assert any(p['title']=='Матрица ноутбука' for p in item_templates('laptop','part','дисплей'))

def test_clean_setup_reference_and_editable_prices_without_history(env,tmp_path,monkeypatch):
    from app import initial_seed
    monkeypatch.setattr(initial_seed,'ROOT',tmp_path)
    make,factory=env
    with factory.begin() as db:
        db.execute(delete(LoginSession));db.execute(delete(User))
        db.add(SetupState(id=1))
    admin=TestClient(app)
    body={'login':'clean-admin','password':'test-password-123','restore':False,'timezone':'Europe/Moscow','wage_trigger':'paid_issued','wage_default_percent':None}
    assert admin.post('/api/setup',json={**body,'timezone':'Not/A_Zone'}).status_code==422
    result=admin.post('/api/setup',json=body)
    assert result.status_code==201,result.text
    admin.headers['X-CSRF-Token']=result.json()['csrf']
    with factory() as db:
        assert db.scalar(select(func.count(User.id)))==1
        for model in (Order,Client,OrderLine,PartRequest,WageEntry):
            assert db.scalar(select(func.count(model.id)))==0,model
        assert db.scalar(select(func.count(PriceItem.id)))==len(ROWS)
        o=db.get(Organization,1)
        assert o.timezone=='Europe/Moscow' and o.wage_trigger=='paid_issued' and o.wage_default_percent is None
    meta=admin.get('/api/meta').json()
    for category in TYPES:
        assert meta['intake_policy'][category]['equipment_types']
        assert meta['intake_policy'][category]['templates']
        assert meta['intake_policy'][category]['quick_phrases']['issue']
    assert admin.get('/api/intake/models',params={'category':'laptop','q':'B590'}).json()==[{'value':'Lenovo B590','uses':0}]
    assert admin.get('/api/intake/models',params={'category':'cartridge','q':'TN1075'}).json()[0]['value']=='Brother TN-1075'
    assert not any(x['model_match'] for x in admin.get('/api/prices',params={'category':'cartridge','q':'TN1075'}).json())
    assert any(x['model_match'] for x in admin.get('/api/prices',params={'category':'cartridge','q':'HP 85A'}).json())
    assert any(x['title']=='Замена дисплейного модуля клиента (работа)' for x in admin.get('/api/prices',params={'category':'phone','q':'замена дисплея'}).json())
    cfg=admin.get('/api/intake-settings').json()
    payload={k:cfg[k] for k in ('categories','locations','printing')}
    payload['categories']['laptop']['model_examples']=['Модель тестовая 42']
    result=admin.put('/api/intake-settings',json=payload)
    assert result.status_code==200,result.text
    assert admin.get('/api/intake/models',params={'category':'laptop','q':'B590'}).json()==[]
    assert admin.get('/api/intake/models',params={'category':'laptop','q':'тестовая'}).json()==[{'value':'Модель тестовая 42','uses':0}]
    payload['categories']['laptop']['model_examples']=['Пароль 1234']
    assert admin.put('/api/intake-settings',json=payload).status_code==422
    result=admin.post('/api/orders',json={'name':'Тестовый клиент','phone':'89001234567','category':'laptop','device':'Lenovo B590','issue':'Разбит экран'})
    assert result.status_code==201,result.text
    order=result.json()['order']
    url='/api/orders/'+str(order['id'])+'/item-suggestions'
    for kind,expected in [('line','Замена дисплея (матрицы)'),('part','Матрица ноутбука')]:
        result=admin.get(url,params={'kind':kind,'q':'дисплей'})
        assert result.status_code==200,result.text
        data=result.json()
        assert not data['history']
        selected=next(x for x in data['templates'] if x['title']==expected)
        assert 'price' not in selected and 'cost' not in selected
    with factory() as db:
        assert db.scalar(select(func.count(PartRequest.id)))==0
        assert db.scalar(select(func.count(OrderLine.id)))==0
    result=admin.post('/api/cartridge-intake',json={'name':'Тест','phone':'89001234567','rows':[{'model':'Brother DR-1075','equipment_type':'drum','quantity':1,'price':None}]})
    assert result.status_code==201,result.text
    assert result.json()['orders'][0]['service']=='Обслуживание фотобарабана'
    assert result.json()['orders'][0]['price'] is None


def test_extended_equipment_on_existing_installation(env):
    from app.domain import CATEGORIES
    from app.starter_catalog import ADDITIONAL_CATEGORIES
    make,_=env
    admin=make()
    meta=admin.get('/api/meta').json()
    config=admin.get('/api/intake-settings').json()
    assert set(ADDITIONAL_CATEGORIES)<=set(meta['categories'])
    for category in ADDITIONAL_CATEGORIES:
        policy=meta['intake_policy'][category]
        assert policy['equipment_types'] and policy['templates'] and policy['quick_phrases']['issue']
        assert config['categories'][category]['equipment_types']
        response=admin.post('/api/orders',json={'name':'Клиент','phone':'89001234567','category':category,'device':CATEGORIES[category],'equipment_type':policy['equipment_types'][0]['key'],'issue':'Не включается'})
        assert response.status_code==201,response.text
        row=response.json()['order']
        assert row['category']==category and row['equipment_type']['key']==policy['equipment_types'][0]['key']
        assert item_templates(category,'line','') and item_templates(category,'part','')
    payload={k:config[k] for k in ('categories','locations','printing')}
    payload['categories']['tv']['equipment_types'][0]['active']=False
    response=admin.put('/api/intake-settings',json=payload)
    assert response.status_code==200,response.text
    assert admin.get('/api/meta').json()['intake_policy']['tv']['equipment_types'][0]['active'] is False
