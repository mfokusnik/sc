from datetime import date
from test_workflows import ok
from app.wage_bonuses import presets,reward_for,BonusRule,award_key

def test_examples_are_disabled_and_formulas():
    rules=presets()
    assert all(not x.enabled and not x.employees for x in rules)
    r=next(x for x in rules if x.key=='refill-100')
    assert reward_for(r,99)==0 and reward_for(r,100)==150000 and reward_for(r,200)==150000
    r=next(x for x in rules if x.key=='retail-percent')
    assert reward_for(r,100000)==15000
    assert award_key(r.key,1,'2026-11')!=award_key(r.key,1,'2026-12')

def test_manager_preview_and_no_automatic_salary(env,monkeypatch):
    from app import wage_bonuses as wb
    make,_=env;a=make();e=make('engineer')
    uid=ok(e.get('/api/me'))['user']['id']
    root='/api/wage-bonuses'
    assert e.get(root+'/settings').status_code==403
    monkeypatch.setattr(wb,'business_date',lambda db:'2026-11-15')
    s=ok(a.get(root+'/settings'))
    r=next(x for x in s['rules'] if x['metric']=='salary')
    r.update(enabled=True,employees=[uid],value=3500000)
    ok(a.put(root+'/settings',json={'revision':s['revision'],'rules':s['rules']}))
    p=ok(a.get(root+'/preview?month=2026-11'))
    row=p['rows'][0]
    assert not p['closed'] and row['amount']==3500000
    body={'month':'2026-11','key':row['key'],'amount':row['amount']}
    assert a.post(root+'/award',json=body).status_code==422
    assert ok(e.get('/api/wages/mine/balance'))['balance']==0
    monkeypatch.setattr(wb,'business_date',lambda db:'2026-12-01')
    assert e.post(root+'/award',json=body).status_code==403
    x=ok(a.post(root+'/award',json=body),201)
    assert x['kind']=='salary'
    assert ok(a.post(root+'/award',json=body),201)['id']==x['id']
    assert ok(e.get('/api/wages/mine/balance'))['balance']==3500000
