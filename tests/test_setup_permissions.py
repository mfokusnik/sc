from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from fastapi.testclient import TestClient
from sqlalchemy import select,delete,func
from app.main import app
from app.models import User,LoginSession,SetupState,now
from app.setup import issue_setup_code
from app.security import sha

def test_admin_only_configuration(env):
    make,factory=env
    admin=make()
    r=admin.post('/api/users',json={'login':'director','name':'Руководитель','password':'test-password-123','roles':['director']})
    assert r.status_code==201,r.text
    settings=admin.get('/api/settings').json()
    for role in ('director','engineer','reception','buyer'):
        staff=make(role)
        permissions=staff.get('/api/me').json()['permissions']
        assert 'settings' not in permissions and 'users' not in permissions
        assert staff.get('/api/settings').status_code==403
        assert staff.put('/api/settings',json=settings).status_code==403
        assert staff.delete('/api/settings/icon').status_code==403
        assert staff.put('/api/settings/icon',files={'file':('x.png',b'bad','image/png')}).status_code==403
        assert staff.post('/api/import/inspect',files={'file':('x.xlsx',b'bad')}).status_code==403
        assert staff.post('/api/import/run',files={'file':('x.xlsx',b'bad')},data={'config':'{}'}).status_code==403
        if role=='director':
            assert {'reports','pricing','buy','orders'}<=set(permissions)
            assert staff.get('/api/analytics').status_code==200
    assert admin.put('/api/settings',json=settings).status_code==200

def test_first_setup_single_use_and_existing_accounts(env):
    _,factory=env
    c=TestClient(app)
    assert c.get('/api/setup/status').json()=={'required':False}
    with factory.begin() as db:
        db.execute(delete(LoginSession));db.execute(delete(User))
        db.add(SetupState(id=1))
    assert c.get('/api/setup/status').json()=={'required':True}
    payload={'login':'first-admin','password':'test-password-123','code':'x'*43}
    assert c.post('/api/setup',json=payload).status_code==403
    with factory.begin() as db:
        expired=issue_setup_code(db)
        db.get(SetupState,1).expires_at=now()-timedelta(seconds=1)
    assert c.post('/api/setup',json={**payload,'code':expired}).status_code==403
    with factory.begin() as db:code=issue_setup_code(db)
    with factory() as db:
        state=db.get(SetupState,1)
        assert state.token_hash==sha(code) and state.token_hash!=code
    assert c.post('/api/setup',json={**payload,'code':code,'password':'short'}).status_code==422
    assert c.post('/api/setup',json={**payload,'code':code},headers={'Origin':'https://evil.example'}).status_code==403
    def create(login):
        with TestClient(app) as client:
            return client.post('/api/setup',json={**payload,'code':code,'login':login}).status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses=list(pool.map(create,['first-admin','second-admin']))
    assert sorted(statuses)==[201,409]
    assert c.get('/api/setup/status').json()=={'required':False}
    assert c.post('/api/setup',json={**payload,'code':code}).status_code==409
    with factory() as db:
        assert db.scalar(select(func.count(User.id)))==1
        user=db.scalar(select(User))
        assert 'admin' in user.roles and user.password_hash!=payload['password']
        assert db.get(SetupState,1).token_hash is None
        login=user.login
    r=c.post('/api/login',json={'login':login,'password':payload['password']})
    assert r.status_code==200,r.text
    assert 'settings' in c.get('/api/me').json()['permissions']
