import io
from PIL import Image
from fastapi.testclient import TestClient
from app.main import app


def test_public_branding_and_admin_update(env):
    client, _ = env
    public = TestClient(app)
    assert public.get('/api/branding').json() == {'name': 'Тестовый сервис', 'accent': 'teal', 'timezone': 'Asia/Novosibirsk', 'icon': None}
    admin = client()
    settings = admin.get('/api/settings').json()
    settings.update(name='Ремонтная мастерская', accent='blue')
    assert admin.put('/api/settings', json=settings).status_code == 200
    assert public.get('/api/branding').json()['name'] == 'Ремонтная мастерская'
    assert public.get('/api/branding').json()['accent'] == 'blue'
    assert client('buyer').put('/api/settings', json=settings).status_code == 403
    assert admin.put('/api/settings', json={**settings, 'accent': 'invalid'}).status_code == 422


def test_icon_upload_and_reset(env):
    client, _ = env
    admin = client()
    public = TestClient(app)
    assert public.get('/favicon.ico').headers['content-type'] == 'image/svg+xml'
    f = io.BytesIO(); Image.new('RGB',(64,32),'red').save(f,'PNG')
    files = {'file': ('logo.png', f.getvalue(), 'image/png')}
    assert client('engineer').put('/api/settings/icon',files=files).status_code == 403
    assert admin.put('/api/settings/icon',files={'file':('bad.png',b'bad','image/png')}).status_code == 422
    assert admin.put('/api/settings/icon',files=files).status_code == 200
    assert public.get('/api/branding').json()['icon']
    res = public.get('/favicon.ico'); assert res.headers['content-type'] == 'image/png'
    assert Image.open(io.BytesIO(res.content)).size == (256,256)
    assert admin.delete('/api/settings/icon').status_code == 200
    assert public.get('/api/branding').json()['icon'] is None


def test_brand_name_is_separate_from_legal_name(env):
    make,_=env;admin=make();public=TestClient(app)
    settings=admin.get('/api/settings').json()
    settings.update(name='ООО «Меркурий»',brand_name='Альфа-М')
    assert admin.put('/api/settings',json=settings).status_code==200
    assert public.get('/api/branding').json()['name']=='Альфа-М'
    assert admin.get('/api/settings').json()['name']=='ООО «Меркурий»'
    assert public.get('/mobile.webmanifest').json()['short_name']=='Альфа-М'
    from test_workflows import intake
    doc=intake(admin)['document_id']
    assert admin.get('/api/documents/'+str(doc)).json()['snapshot']['organization']['name']=='ООО «Меркурий»'
    # Older clients may omit brand_name, without erasing it.
    settings.pop('brand_name')
    assert admin.put('/api/settings',json=settings).status_code==200
    assert public.get('/api/branding').json()['name']=='Альфа-М'
    settings['brand_name']=''
    assert admin.put('/api/settings',json=settings).status_code==200
    assert public.get('/api/branding').json()['name']=='ООО «Меркурий»'


def test_custom_brand_color(env):
    make,_=env;admin=make();settings=admin.get('/api/settings').json()
    assert admin.put('/api/settings',json={**settings,'accent':'#FF9D32'}).status_code==200
    assert TestClient(app).get('/api/branding').json()['accent']=='#FF9D32'
    for invalid in ('#123','#GGGGGG','red;display:none','url(x)'):
        assert admin.put('/api/settings',json={**settings,'accent':invalid}).status_code==422
