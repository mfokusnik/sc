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

def test_purchase_overview_is_bounded_and_role_scoped(env):
    from app.models import PartRequest,Order
    from test_workflows import intake
    make,factory=env
    order=intake(make())['order']
    with factory.begin() as db:
        o=db.get(Order,order['id'])
        items=[PartRequest(order_id=o.id,created_by=o.created_by,title='Деталь',status=status) for status in ['approved']*7+['requested','ordered','purchased']]
        db.add_all(items)
        db.flush()
        ids=[item.id for item in items]
    overview=make('buyer').get('/api/parts/overview').json()
    assert [overview[k] for k in ('approved','requested','ordered','purchased')]==[7,1,1,1]
    assert [p['id'] for p in overview['priority']]==ids[:5]
    assert make('reception').get('/api/parts/overview').status_code==403
    with factory.begin() as db:
        db.get(Order,order['id']).status='issued'
    closed=make('buyer').get('/api/parts/overview').json()
    assert not closed['priority'] and closed['requested']==closed['approved']==0
    assert closed['purchased']==1
