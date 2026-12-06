from fastapi.testclient import TestClient
from app.main import app

URL='/api/workspace'

def test_preferences_per_user_and_role_permissions(env):
    make,_=env
    a=make();b=make('engineer');buyer=make('buyer')
    assert TestClient(app).get(URL).status_code==401
    p=a.get(URL).json()['preferences']
    assert p['home']=='overview' and p['learning'] is False
    assert a.put(URL,json={**p,'home':'orders','pinned':['orders','clients'],'tabs':['docs','work','lines','parts','history'],'intake_first':'device'}).status_code==200
    assert make().get(URL).json()['preferences']['home']=='orders'
    assert b.get(URL).json()['preferences']['tabs'][0]=='work'
    assert buyer.get(URL).json()['allowed']==['parts','messages']
    bp=buyer.get(URL).json()['preferences']
    assert buyer.put(URL,json={**bp,'home':'orders'}).status_code==403
    assert a.put(URL,json={**p,'columns':['id','status','total']}).status_code==422
    assert a.put(URL,json={**p,'tabs':['work']*5}).status_code==422
    assert a.post(URL+'/activity',json={'kind':'nav','value':'settings'}).status_code==422
    assert buyer.post(URL+'/activity',json={'kind':'tab','value':'work'}).status_code==422


def test_recommendation_uses_only_opted_in_counts_and_does_not_save(env):
    make,_=env
    a=make('engineer')
    p=a.get(URL).json()['preferences']
    for _ in range(10):assert a.post(URL+'/activity',json={'kind':'nav','value':'parts'}).status_code==204
    assert a.get(URL+'/recommendation').json()['observations']==0
    assert a.put(URL,json={**p,'learning':True}).status_code==200
    for kind,value,n in [('nav','parts',9),('nav','clients',2),('tab','docs',6),('tab','work',1),('intake','device',6),('action','cartridges',6),('assignment','mine',5),('category','cartridge',5),('status','ready',5)]:
        for _ in range(n):assert a.post(URL+'/activity',json={'kind':kind,'value':value}).status_code==204
    r=a.get(URL+'/recommendation').json()
    assert r['basis']=='activity'
    assert r['observations']==sum(n for _,_,n in [('nav','parts',9),('nav','clients',2),('tab','docs',6),('tab','work',1),('intake','device',6),('action','cartridges',6),('assignment','mine',5),('category','cartridge',5),('status','ready',5)])
    assert r['preferences']['pinned']==['parts','clients']
    assert r['preferences']['home']=='parts' and r['preferences']['tabs'][0]=='docs'
    assert r['preferences']['intake_first']=='device' and r['preferences']['assignment']=='mine'
    assert r['preferences']['quick_actions']==['cartridges','intake']
    assert r['preferences']['category']=='cartridge' and r['preferences']['status']=='ready'
    assert a.get(URL).json()['preferences']['home']=='orders'
    assert make().get(URL+'/recommendation').json()['observations']==0
    assert a.delete(URL+'/activity').status_code==204
    assert a.get(URL+'/recommendation').json()['observations']==0
    assert a.put(URL,json={**p,'learning':False}).status_code==200


def test_activity_window_and_disable_clears_counts(env):
    from app.models import UserWorkspace,User,now
    from sqlalchemy import select
    from datetime import timedelta
    make,factory=env
    a=make()
    p=a.get(URL).json()['preferences']
    assert a.put(URL,json={**p,'learning':True}).status_code==200
    with factory.begin() as db:
        uid=db.scalar(select(User.id).where(User.login=='admin'))
        row=db.get(UserWorkspace,uid)
        row.activity={(now().date()-timedelta(days=31)).isoformat():{'nav:clients':200}}
    assert a.get(URL+'/recommendation').json()['observations']==0
    assert a.post(URL+'/activity',json={'kind':'nav','value':'orders'}).status_code==204
    with factory() as db:
        assert len(db.get(UserWorkspace,uid).activity)==1
    assert a.put(URL,json={**p,'learning':False}).status_code==200
    with factory() as db:assert db.get(UserWorkspace,uid).activity=={}
