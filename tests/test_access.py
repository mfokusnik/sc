from app import access
from app.models import PasswordRecovery
from test_workflows import ok

def test_smtp_recovery_one_use_and_permissions(env,monkeypatch):
    make,factory=env;admin=make();eng=make('engineer')
    uid=ok(eng.get('/api/me'))['user']['id']
    assert eng.get('/api/mail-settings').status_code==403
    ok(admin.patch('/api/staff-access/'+str(uid),json={'login':'engineer','email':'test@example.org'}))
    ok(admin.put('/api/mail-settings',json={'host':'smtp.example.org','port':587,'sender':'sc@example.org','username':''}))
    captured=[]
    monkeypatch.setattr(access,'send_recovery',lambda cfg,to,code:captured.append((to,code)))
    access.attempts.clear()
    assert ok(admin.post('/api/recovery/request',json={'login':'nonexistent'}))=={'ok':True}
    assert not captured
    assert ok(admin.post('/api/recovery/request',json={'login':'engineer'}))=={'ok':True}
    assert len(captured)==1
    with factory() as db:assert db.get(PasswordRecovery,uid).token_hash!=captured[0][1]
    body={'login':'engineer','code':captured[0][1],'password':'replacement-password-123'}
    assert admin.post('/api/recovery/reset',json={**body,'code':'x'*43}).status_code==422
    ok(admin.post('/api/recovery/reset',json=body))
    assert admin.post('/api/recovery/reset',json=body).status_code==422
    assert eng.get('/api/me').status_code==401
    assert admin.post('/api/login',json={'login':'engineer','password':body['password']}).status_code==200
