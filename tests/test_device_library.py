import json
from app.device_packages import Catalog
from test_workflows import ok

def sample_catalog(tmp_path):
    printers=tmp_path/'printers';printers.mkdir()
    (printers/'HP-Test.xml').write_text('<printer><make>HP</make><model>Test 123</model><mechanism><laser/><resolution><dpi><x>600</x><y>600</y></dpi></resolution></mechanism><driver>test-driver</driver></printer>')
    android=tmp_path/'devices.json'
    android.write_text(json.dumps({'models':{'infinix-x6860':{'b':'Infinix','m':'ZERO 40'},'sm-test':{'b':'Samsung','m':'Test Phone','c':{'name':'Test CPU'},'y':{'ram':4096,'rom':64}},'ambiguous':{'b':'Samsung','m':'Test Phone','a':1}},'codenames':{}}))
    return Catalog(printers,android)

def test_package_catalog_exact_and_unknown(tmp_path):
    cat=sample_catalog(tmp_path)
    assert all(s['available'] for s in cat.sources)
    android=next(s for s in cat.sources if s['key']=='android')
    assert android['count']==2 and android['technical_count']==1
    items=cat.find('printer','Принтер HP Test 123',exact=True)
    assert len(items)==1 and items[0]['specs']['Разрешение из каталога']=='600 × 600 dpi'
    assert not cat.find('printer','Test 12',exact=True)
    assert cat.find('phone','SM-TEST',exact=True)[0]['specs']['ОЗУ']=='4096 МБ'
    assert not cat.find('phone','ambiguous',exact=True)
    assert not cat.find('laptop','SM-TEST',exact=True)
    assert cat.find('phone','X6860',exact=True)[0]['name']=='Infinix ZERO 40'
    assert cat.find('phone','Телефонг Infinix ZERO 40 чёрный',exact=True)[0]['match_kind']=='description'
    assert cat.find('phone','Infinix ZERO 40 5G',exact=True)[0]['match_kind']=='possible'
    assert cat.find('printer','HP Test 123 без коробки',exact=True)[0]['match_kind']=='description'

def test_optional_library_and_permissions(env,tmp_path,monkeypatch):
    import app.device_library as module
    cat=sample_catalog(tmp_path)
    monkeypatch.setattr(module,'catalog',lambda:cat)
    make,_=env;a=make();e=make('engineer');url='/api/device-library'
    assert ok(a.get(url+'/settings'))['enabled']
    lookup=ok(e.get(url+'/lookup',params={'category':'printer','q':'HP Test 123'}))
    assert lookup['enabled'] and len(lookup['items'])==1
    assert lookup['repair_facts'][0]['label']=='Печать'
    assert e.put(url+'/settings',json={'enabled':True}).status_code==403
    result=ok(a.put(url+'/settings',json={'enabled':True}))
    assert result['enabled'] and result['count']==3
    assert len(ok(e.get(url+'/lookup',params={'category':'printer','q':'HP Test 123'}))['items'])==1
    assert any(x['value']=='HP Test 123' for x in ok(e.get('/api/intake/models',params={'category':'printer','q':'Test 123'})))
    assert a.post(url+'/models',json={}).status_code==404
    assert a.post(url+'/import',json={}).status_code==404
    assert ok(a.put(url+'/settings',json={'enabled':False}))['count']==3
    assert not ok(e.get(url+'/lookup',params={'category':'printer','q':'HP Test 123'}))['items']

def test_missing_packages_are_safe(tmp_path):
    cat=Catalog(tmp_path/'missing',tmp_path/'missing.json')
    assert all(not s['available'] for s in cat.sources)
    assert not cat.find('phone','SM-TEST',exact=True)


def test_techapi_snapshot_uses_explicit_model_codes(tmp_path):
    import gzip
    from app.device_techapi import normalize_record
    from app.device_packages import Catalog
    sample={'slug':'huawei-honor-5c-nem-l21','name':'Huawei Honor 5C NEM-L21','brand':'huawei','verified':True,'source_urls':['https://example.org/device'],'model_numbers':['NEM-L21'],'ram_gb':2,'storage_options_gb':[16],'battery_mah':3000,'display':{'size_inch':5.2,'resolution':'1080x1920'}}
    row=normalize_record('smartphone',sample)
    assert row['specs']['Аккумулятор']=='3000 мА·ч'
    assert row['specs']['ОЗУ']=='2 ГБ'
    assert normalize_record('smartphone',{**sample,'verified':False}) is None
    assert normalize_record('smartphone',{**sample,'source_urls':['javascript:alert(1)']}) is None
    android=tmp_path/'devices.json'
    android.write_text(json.dumps({'models':{'nem-l21':{'b':'Huawei','m':'Honor 5C'}},'codenames':{}}))
    tech=tmp_path/'tech.jsonl.gz'
    with gzip.open(tech,'wt',encoding='utf-8') as f:f.write(json.dumps(row)+'\n')
    cat=Catalog(tmp_path/'missing',android,tech)
    found=cat.find('phone','Huawei Honor 5C',exact=True)
    assert found[0]['id']==row['id'] and found[0]['match_kind']=='possible'
    assert cat.find('phone','NEM-L21',exact=True)[0]['specs']['Аккумулятор']=='3000 мА·ч'
    assert not any(r['id']==row['id'] for r in cat.find('tablet','NEM-L21',exact=True))


def test_repair_facts_are_automatic_compact_and_variant_safe():
    from app.device_library import repair_facts
    one={'match_kind':'exact','upstream_verified':True,'specs':{
        'Производитель':'Huawei','Платформа (SoC)':'HiSilicon Honor Kirin 650','ОЗУ':'2 ГБ',
        'Накопитель (варианты)':'16 ГБ','Диагональ':'5.2 дюйма','Разрешение':'1080x1920',
        'Аккумулятор':'3000 мА·ч','Масса':'156 г'}}
    facts=repair_facts('phone',[one])
    assert [f['label'] for f in facts]==['Платформа','ОЗУ','Память','Экран','Разрешение','Аккумулятор']
    assert not repair_facts('phone',[{**one,'match_kind':'possible'}])
    assert not repair_facts('phone',[{**one,'upstream_verified':False}])
    other={**one,'specs':{**one['specs'],'ОЗУ':'4 ГБ','Накопитель (варианты)':'64 ГБ'}}
    shared=repair_facts('phone',[one,other])
    assert [f['label'] for f in shared]==['Платформа','Экран','Разрешение','Аккумулятор']
    assert not repair_facts('phone',[one,other],more=True)
    assert repair_facts('printer',[{'match_kind':'exact','source':'OpenPrinting Foomatic','specs':{'Технология печати':'Лазерная','Разрешение из каталога':'600 × 600 dpi'}}])[0]['label']=='Печать'
