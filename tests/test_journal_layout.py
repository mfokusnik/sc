from fastapi.testclient import TestClient
from app.main import app
from app.models import Organization

URL='/api/journal-layout'

def test_shared_journal_layout_permissions_and_personal_override(env):
    make,factory=env
    admin=make();director=make('forms-director');engineer=make('engineer');buyer=make('buyer')
    with factory.begin() as db:
        o=db.get(Organization,1)
        o.intake_policy={'pc':{'fields':[{'key':'promo','label':'Акция недели','active':True,'show_in_journal':False},{'key':'old','label':'Старое поле','active':False,'show_in_journal':True}]},'laptop':{'fields':[{'key':'promo','label':'Акция ноутбуков','active':True,'show_in_journal':True}]}}
    assert TestClient(app).get(URL).status_code==401
    assert buyer.get(URL).status_code==403
    initial=engineer.get(URL).json()
    assert initial['columns']==['id','device','client.name','status','total','created_at','custom-fields']
    assert initial['choices']['extra:pc:promo']=='Акция недели · Компьютер'
    assert initial['choices']['extra:laptop:promo']=='Акция ноутбуков · Ноутбук'
    assert 'extra:pc:old' not in initial['choices']
    cols=['id','status','device','extra:pc:promo','assignee_name']
    assert engineer.put(URL,json={'columns':cols}).status_code==403
    assert buyer.put(URL,json={'columns':cols}).status_code==403
    for bad in [['id','status'],['id','status','device','id'],['id','status','device','extra:pc:old'],['id','status','device','unit_cost']]:
        assert director.put(URL,json={'columns':bad}).status_code==422
    result=director.put(URL,json={'columns':cols})
    assert result.status_code==200,result.text
    assert result.json()['columns']==cols
    assert admin.get('/api/meta').json()['journal_layout']['columns']==cols
    assert make('engineer').get(URL).json()['columns']==cols
    assert buyer.get('/api/meta').json()['journal_layout'] is None
    p=engineer.get('/api/workspace').json()['preferences']
    own=['id','device','status','extra:laptop:promo','total']
    result=engineer.put('/api/workspace',json={**p,'columns':own,'follow_journal_layout':False})
    assert result.status_code==200,result.text
    assert make('engineer').get('/api/workspace').json()['preferences']['columns']==own
    assert admin.get('/api/workspace').json()['preferences']['follow_journal_layout'] is None
    # Disabling an additional field must not prevent opening the journal.
    with factory.begin() as db:
        o=db.get(Organization,1)
        o.intake_policy={'pc':{'fields':[]},'laptop':{'fields':[{'key':'promo','label':'Акция ноутбуков','active':True,'show_in_journal':True}]}}
    assert engineer.get(URL).json()['columns']==['id','status','device','assignee_name']
    reset=admin.put(URL,json={'columns':None})
    assert reset.status_code==200 and reset.json()['columns']==initial['standard']
    assert engineer.get('/api/workspace').json()['preferences']['columns']==own
