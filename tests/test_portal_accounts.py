import re
from fastapi.testclient import TestClient
from sqlalchemy import select
from app import public_site, portal_accounts, db
from app.models import Order, Client, PortalAccount, PortalGrant, PortalSession
from test_workflows import intake,ok

def csrf(response):
    return re.search(r'name="csrf" value="([^"]+)"',response.text).group(1)

def test_guest_and_email_portal_lifecycle(env,monkeypatch):
    make,factory=env;admin=make()
    monkeypatch.setenv('SC_SITE_ORIGIN','https://customer.example.org')
    def dep():
        with factory() as session:yield session
    public_site.app.dependency_overrides[db.db_session]=dep
    public_site._buckets.clear()
    delivered=[]
    monkeypatch.setattr(portal_accounts,'mail_ready',lambda c:True)
    monkeypatch.setattr(portal_accounts,'send_code',lambda c,email,code:delivered.append((email,code)))
    try:
        public=TestClient(public_site.app,base_url='https://customer.example.org')
        other=TestClient(public_site.app,base_url='https://customer.example.org')
        settings=ok(admin.get('/api/website-settings'))['settings'];settings['tracking']=True
        ok(admin.put('/api/website-settings',json=settings))
        first=intake(admin)['order'];second=intake(admin)['order']
        with factory.begin() as session:
            for order_id,title in ((first['id'],'FIRST_DEVICE_MARKER'),(second['id'],'SECOND_DEVICE_MARKER')):
                order=session.get(Order,order_id);order.device=title
                order.internal_note='PRIVATE_INTERNAL_MARKER'
                session.get(Client,order.client_id).phone='8 (900) 123-45-67'
        path=lambda oid:'/api/orders/'+str(oid)+'/customer-link'
        link1=ok(admin.post(path(first['id'])))['url'];link2=ok(admin.post(path(second['id'])))['url']
        token1='/t/'+link1.rsplit('/',1)[1];token2='/t/'+link2.rsplit('/',1)[1]
        assert 'FIRST_DEVICE_MARKER' not in public.get(token1).text
        assert public.post(token1,data={'phone':'79009999999','remember':'1'}).status_code==400
        assert 'sc_customer' not in public.cookies
        response=public.post(token1,data={'phone':'9001234567','remember':'1'})
        assert response.status_code==200 and 'FIRST_DEVICE_MARKER' in response.text
        assert 'HttpOnly' in response.headers['set-cookie'] and 'Secure' in response.headers['set-cookie']
        assert 'FIRST_DEVICE_MARKER' in public.get(token1).text
        home=public.get('/account')
        assert 'FIRST_DEVICE_MARKER' in home.text and 'SECOND_DEVICE_MARKER' not in home.text and 'PRIVATE_INTERNAL_MARKER' not in home.text
        assert 'FIRST_DEVICE_MARKER' not in other.get('/account').text
        assert 'SECOND_DEVICE_MARKER' not in public.get(token2).text
        assert public.post(token2,data={'phone':'79001234567','remember':'1'}).status_code==200
        assert 'SECOND_DEVICE_MARKER' in public.get('/account').text
        assert 'FIRST_DEVICE_MARKER' not in public.get('/account?section=completed').text
        email='customer@example.org';password='Strong customer password!'
        page=public.get('/account/register');assert page.status_code==200
        assert public.post('/account/register',data={'email':email,'csrf':'wrong'},follow_redirects=False).status_code==303
        assert not delivered
        register=public.post('/account/register',data={'email':email,'csrf':csrf(page)})
        assert register.status_code==200 and len(delivered)==1
        code=delivered[-1][1]
        old_session=public.cookies.get('sc_customer')
        result=public.post('/account/register/confirm',data={'email':email,'code':code,'password':password,'csrf':csrf(register)},follow_redirects=False)
        assert result.status_code==303 and public.cookies.get('sc_customer')!=old_session
        assert 'FIRST_DEVICE_MARKER' in public.get('/account').text
        assert other.post('/account/login',data={'email':email,'password':'wrong'}).status_code==400
        assert other.post('/account/login',data={'email':email,'password':password},follow_redirects=False).status_code==303
        assert 'FIRST_DEVICE_MARKER' in other.get('/account').text and 'SECOND_DEVICE_MARKER' in other.get('/account').text
        with factory.begin() as session:
            session.get(Order,first['id']).status='issued'
        assert 'FIRST_DEVICE_MARKER' not in other.get('/account').text
        assert 'FIRST_DEVICE_MARKER' in other.get('/account?section=completed').text
        assert public.post('/account/recovery',data={'email':email}).status_code==200
        reset=delivered[-1][1]
        assert reset!=code
        assert public.post('/account/recovery/confirm',data={'email':email,'code':reset,'password':'A different strong password!'},follow_redirects=False).status_code==303
        assert 'SECOND_DEVICE_MARKER' not in other.get('/account').text
        assert other.post('/account/login',data={'email':email,'password':password}).status_code==400
        assert other.post('/account/login',data={'email':email,'password':'A different strong password!'},follow_redirects=False).status_code==303
        assert other.post('/account/recovery/confirm',data={'email':email,'code':reset,'password':password}).status_code==400
        ok(admin.post(path(second['id'])+'/rotate'))
        assert 'SECOND_DEVICE_MARKER' not in other.get('/account').text
        assert 'FIRST_DEVICE_MARKER' in other.get('/account?section=completed').text
        assert other.post('/account/logout',data={'csrf':csrf(other.get('/account'))},follow_redirects=False).status_code==303
        assert 'FIRST_DEVICE_MARKER' not in other.get('/account?section=completed').text
    finally:
        public_site.app.dependency_overrides.clear();public_site._buckets.clear()
