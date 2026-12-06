from io import BytesIO
from PIL import Image
from fastapi.testclient import TestClient
from app.main import app
from test_workflows import ok

def test_staff_duties_are_informational_and_manager_only(env):
    make,_=env
    admin=make();director=make('forms-director');employee=make('engineer');buyer=make('buyer')
    before=ok(employee.get('/api/me'))['permissions']
    profile=ok(employee.get('/api/staff-profiles/me'))['profile'];uid=profile['id']
    assert profile['suggested'] and 'repair' in profile['duties']
    path=f'/api/staff-profiles/{uid}/duties'
    body={'position':'Инженер-приёмщик','duties':['intake','refill','repair'],'duty_note':'Проверка картриджей перед выдачей'}
    assert employee.put(path,json=body).status_code==403
    assert buyer.get('/api/staff-profiles').status_code==403
    assert director.get('/api/staff-profiles').status_code==200
    assert director.put(path,json={**body,'duties':['unknown']}).status_code==422
    saved=ok(director.put(path,json=body))
    assert not saved['suggested'] and saved['duties']==body['duties']
    assert ok(employee.get('/api/staff-profiles/me'))['profile']==saved
    assert ok(employee.get('/api/me'))['permissions']==before
    assert ok(admin.put(path,json={'duties':[]}))['duties']==[]
    assert not ok(employee.get('/api/staff-profiles/me'))['profile']['suggested']

def test_avatar_upload_is_private_and_normalized(env):
    make,_=env
    employee=make('engineer');admin=make();uid=ok(employee.get('/api/me'))['user']['id']
    buf=BytesIO();Image.new('RGB',(500,400),'red').save(buf,'PNG')
    path='/api/staff-profiles/me/avatar'
    assert employee.put(path,files={'file':('bad.png',b'not image','image/png')}).status_code==422
    saved=ok(employee.put(path,files={'file':('photo.png',buf.getvalue(),'image/png')}))['profile']
    assert saved['avatar_version']
    url=f'/api/staff-profiles/{uid}/avatar'
    assert TestClient(app).get(url).status_code==401
    photo=admin.get(url);assert photo.status_code==200 and photo.headers['content-type']=='image/jpeg'
    assert Image.open(BytesIO(photo.content)).size==(256,256)
    peer=next(p for p in ok(admin.get('/api/messages/people')) if p['id']==uid)
    assert peer['avatar_version']==saved['avatar_version']
    assert ok(employee.delete(path))['profile']['avatar_version'] is None
    assert admin.get(url).status_code==404
