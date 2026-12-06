from io import BytesIO
from fastapi.testclient import TestClient
from PIL import Image
from app import main

def test_mobile_public_metadata_never_contains_account_data(env,monkeypatch,tmp_path):
    make,_=env
    anon=TestClient(main.app)
    manifest=anon.get('/mobile.webmanifest')
    assert manifest.status_code==200
    assert manifest.headers['content-type'].startswith('application/manifest+json')
    assert manifest.headers['cache-control']=='no-store'
    assert manifest.json()['start_url']=='/mobile'
    assert manifest.json()['scope']=='/mobile'
    assert manifest.json()['display']=='standalone'
    for icon in manifest.json()['icons']:
        response=anon.get(icon['src'])
        assert response.status_code==200 and response.headers['content-type']=='image/png'
        assert response.headers['cache-control']=='no-store'
        image=Image.open(BytesIO(response.content))
        assert image.size==tuple(map(int,icon['sizes'].split('x')))
    assert anon.get('/mobile-icon/999.png').status_code==404
    worker=anon.get('/mobile-sw.js')
    assert worker.status_code==200
    assert worker.headers['cache-control']=='no-store'
    assert 'caches.open' not in worker.text and 'cache.put' not in worker.text
    assert anon.get('/api/parts').status_code==401
    buyer=make('buyer')
    assert buyer.get('/api/orders').status_code==403
    assert buyer.get('/api/parts').status_code==200
    assert buyer.get('/api/personal/notes').status_code==200
    monkeypatch.setattr(main,'UI',tmp_path)
    assert anon.get('/mobile').status_code==503
    (tmp_path/'index.html').write_text('<html>SC test</html>',encoding='utf-8')
    for path in ('/','/mobile','/mobile/'):
        response=anon.get(path)
        assert response.status_code==200 and 'SC test' in response.text
        assert response.headers['cache-control']=='no-store'
        assert "style-src 'self' 'unsafe-inline'" in response.headers['content-security-policy']
