from test_workflows import ok,intake
from app.domain import STATUSES,CATEGORIES
from app.intake_suggestions import FIELDS
def test_status_names_keep_workflow_and_permissions(env):
    make,_=env;admin=make();eng=make('engineer');buyer=make('buyer')
    o=intake(eng)['order'];url='/api/orders/'+str(o['id'])
    labels=dict(STATUSES,received='Новый ремонт',ready='Ожидает выдачи')
    assert eng.get('/api/status-settings').status_code==403
    assert buyer.put('/api/status-settings',json={'labels':labels}).status_code==403
    assert admin.put('/api/status-settings',json={'labels':{'ready':'Готово'}}).status_code==422
    assert admin.put('/api/status-settings',json={'labels':dict(labels,ready='Новый ремонт')}).status_code==422
    assert admin.put('/api/status-settings',json={'labels':dict(labels,ready='  ')}).status_code==422
    ok(admin.put('/api/status-settings',json={'labels':labels}))
    assert ok(eng.get('/api/meta'))['statuses']==labels
    row=next(r for r in ok(admin.get('/api/status-settings'))['items'] if r['key']=='received')
    assert row['count']==1 and row['label']=='Новый ремонт'
    assert ok(eng.get(url))['status']=='received'
    o=ok(eng.patch(url,json={'version':o['version'],'status':'diagnostics'}))
    o=ok(eng.patch(url,json={'version':o['version'],'status':'ready'}))
    assert o['status']=='ready' and 'issued' in o['next_statuses']
    ok(admin.put('/api/status-settings',json={'labels':STATUSES}))
    assert ok(eng.get('/api/meta'))['statuses']==STATUSES

def test_standard_phrase_lists_are_complete_and_custom_lists_preserved(env):
    make,_=env;admin=make();eng=make('engineer')
    data=ok(admin.get('/api/intake-settings'))
    assert set(data['phrase_defaults'])==set(CATEGORIES)
    for cat,fields in data['phrase_defaults'].items():
        assert set(fields)==set(FIELDS)
        assert 'Требуется диагностика' in fields['issue']
        for values in fields.values():
            assert 0<len(values)<=20
            assert len(set(v.casefold() for v in values))==len(values)
    custom={'categories':{'pc':{'quick_phrases':{'issue':['Свой шаблон'],'kit':[]}}},'locations':[]}
    ok(admin.put('/api/intake-settings',json=custom))
    p=ok(eng.get('/api/meta'))['intake_policy']['pc']['quick_phrases']
    assert p['issue']==['Свой шаблон'] and p['kit']==[]
    assert 'Следы эксплуатации' in p['condition']
