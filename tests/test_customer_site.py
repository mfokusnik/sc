import re
from fastapi import FastAPI
from datetime import timedelta
from types import SimpleNamespace
from fastapi.testclient import TestClient
from app import public_site, db, portal_accounts
from app.models import Order, Client, PriceItem, Organization, PortalAccount, PortalGrant, PortalSession, now
from app.website_config import normalize_tracking_phone
from app.security import ph
from test_workflows import ok,intake

def portal_login(client,data):
    page=client.get('/account/login')
    csrf=re.search(r'name="csrf" value="([^"]+)"',page.text).group(1)
    return client.post('/account/login',data={**data,'csrf':csrf})


def test_tracking_section_wrapper_uses_full_width_and_inner_grid_owns_columns():
    css=public_site.theme_css(SimpleNamespace(accent='teal'))
    assert '.tracking-section{display:block}' in css
    assert '.tracking-section{display:grid' not in css
    assert '.tracking-grid{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(320px,.9fr)' in css


def test_phone_formats():
    for number in ('+7 (900) 123-45-67','79001234567','89001234567','9001234567'):
        assert normalize_tracking_phone(number)=='79001234567'
    for number in ('1234567','890012345678','9001234567x','',None):
        assert normalize_tracking_phone(number) is None

def test_public_site_defaults_to_full_active_catalog_and_supports_exclusions(env,monkeypatch):
    make,factory=env
    admin=make()
    def dep():
        with factory() as session:yield session
    public_site.app.dependency_overrides[db.db_session]=dep
    try:
        with factory.begin() as session:
            included=PriceItem(category='pc',title='DEFAULT_PUBLIC_MARKER',price=65000,cost=12000,active=True)
            excluded=PriceItem(category='pc',title='DEFAULT_PRIVATE_MARKER',price=75000,cost=15000,active=True)
            session.add_all([included,excluded]);session.flush()
            included_id,excluded_id=included.id,excluded.id
            org=session.get(Organization,1)
            org.intake_policy={**(org.intake_policy or {}),'_website':{
                'headline':'','description':'','hours':'','tracking':False,
                'price_ids':[],'categories':[],
            }}
        website_response=ok(admin.get('/api/website-settings'))
        settings=website_response['settings']
        assert website_response['origin'].endswith(':9233')
        assert settings['tracking'] is False
        root_robots=admin.get('/robots.txt')
        assert root_robots.status_code==200 and 'Disallow: /' in root_robots.text
        old=admin.get('/customer/',follow_redirects=False)
        assert old.status_code==307 and old.headers['location']==website_response['origin']+'/'
        assert settings['price_mode']=='all'
        assert settings['price_ids']==[]
        assert settings['excluded_price_ids']==[]
        assert 'pc' in settings['categories'] and 'phone' in settings['categories']
        public=TestClient(public_site.app,base_url='https://customer.example.org')
        html=public.get('/').text
        for section in ('id="devices"','id="prices"','id="process"','id="contacts"'):
            assert section in html
        assert 'data-showcase' in html and 'data-price-search' in html
        assert 'aria-label="Категории техники"' in html
        assert 'aria-labelledby="showcase-heading-' in html
        assert 'prefers-reduced-motion:reduce' in html
        assert 'property="og:type" content="website"' in html
        assert 'mobile-contact-cta' in html
        assert 'padding-bottom:84px' in html
        assert 'rel="canonical" href="https://customer.example.org/"' in html
        script=public.get('/assets/customer-site.js')
        assert script.status_code==200 and 'IntersectionObserver' in script.text
        robots=public.get('/robots.txt')
        assert robots.status_code==200 and 'Disallow: /account' in robots.text
        assert 'Sitemap: https://customer.example.org/sitemap.xml' in robots.text
        sitemap=public.get('/sitemap.xml')
        assert sitemap.status_code==200 and 'https://customer.example.org/' in sitemap.text
        assert 'в опубликованном прайсе' in html and 'Ориентир' in html
        assert 'DEFAULT_PUBLIC_MARKER' in html
        assert 'DEFAULT_PRIVATE_MARKER' in html
        settings['excluded_price_ids']=[excluded_id]
        ok(admin.put('/api/website-settings',json=settings))
        html=public.get('/').text
        assert 'DEFAULT_PUBLIC_MARKER' in html
        assert 'DEFAULT_PRIVATE_MARKER' not in html
        assert '12000' not in html and '15000' not in html
        with factory.begin() as session:
            session.add(PriceItem(category='pc',title='AUTO_PUBLISHED_MARKER',price=60000,cost=17000,active=True))
        html=public.get('/').text
        assert 'AUTO_PUBLISHED_MARKER' in html
        assert 'DEFAULT_PRIVATE_MARKER' not in html
    finally:
        public_site.app.dependency_overrides.clear()


def test_public_site_isolated_and_tracking_private(env,monkeypatch):
    make,factory=env
    admin=make();engineer=make('engineer')
    def dep():
        with factory() as session:yield session
    public_site.app.dependency_overrides[db.db_session]=dep
    public_site._buckets.clear()
    try:
        data=ok(admin.get('/api/website-settings'))['settings']
        data['tracking']=True
        ok(admin.put('/api/website-settings',json=data))
        public=TestClient(public_site.app)
        assert public.get('/api/me').status_code==404
        assert public.get('/api/orders').status_code==404
        assert '<body class="site-portal">' in public.get('/account/login').text
        assert public.get('/docs').status_code==404
        assert public.post('/track',json={'code':'x','phone':'secret'}).status_code==415
        assert public.post('/track',data={'phone':'x'*5000}).status_code==413
        invalid=public.post('/track',data={'code':'bad','phone':'PRIVATE_INVALID_PHONE'})
        assert invalid.status_code==400 and 'PRIVATE_INVALID_PHONE' not in invalid.text
        assert engineer.get('/api/website-settings').status_code==403
        with factory.begin() as session:
            published=PriceItem(category='pc',title='Публичная услуга',price=50000,cost=23456,active=True)
            private=PriceItem(category='pc',title='PRIVATE_COST_MARKER',price=99900,active=True)
            session.add_all([published,private]);session.flush();pid=published.id
        data=ok(admin.get('/api/website-settings'))['settings']
        data.update(tracking=True,price_mode='selected',price_ids=[pid],categories=['pc'])
        ok(admin.put('/api/website-settings',json=data))
        html=public.get('/').text
        assert 'Публичная услуга' in html and 'PRIVATE_COST_MARKER' not in html and '23456' not in html
        item=intake(admin);oid=item['order']['id'];did=item['document_id']
        with factory.begin() as session:
            order=session.get(Order,oid);order.internal_note='INTERNAL_SECRET_MARKER'
            order.diagnosis='DIAGNOSIS_SECRET_MARKER'
            session.get(Client,order.client_id).phone='8 (900) 123-45-67'
        endpoint='/api/orders/'+str(oid)+'/customer-link'
        link=ok(engineer.post(endpoint))['url'];token=link.rsplit('/',1)[1]
        assert re.fullmatch(r'[A-Za-z0-9_-]{22}',token)
        assert ok(engineer.post(endpoint))['url']==link
        path='/t/'+token
        receipt=admin.get('/print/'+str(did))
        assert link in receipt.text and 'QR проверки ремонта' in receipt.text
        before=public.get(path)
        assert before.status_code==200 and 'INTERNAL_SECRET_MARKER' not in before.text
        assert '<body class="site-portal">' in before.text
        assert 'id="main-content"' in before.text
        assert before.headers['cache-control']=='no-store' and before.headers['referrer-policy']=='no-referrer'
        assert public.post(path,data={'phone':'79009999999'}).status_code==400
        for number in ('+7 (900) 123-45-67','79001234567','89001234567','9001234567'):
            response=public.post(path,data={'phone':number})
            assert response.status_code==200 and 'Заявка №' in response.text
            assert 'INTERNAL_SECRET_MARKER' not in response.text and 'DIAGNOSIS_SECRET_MARKER' not in response.text and '9001234567' not in response.text
        for _ in range(3):assert public.post(path,data={'phone':'79009999999'}).status_code==400
        assert public.post(path,data={'phone':'79001234567'}).status_code==400
        replacement=ok(admin.post(endpoint+'/rotate'))['url']
        assert replacement!=link and public.post(path,data={'phone':'79001234567'}).status_code==400
        assert public.get('/t/'+replacement.rsplit('/',1)[1]).status_code==200
        data['tracking']=False;ok(admin.put('/api/website-settings',json=data))
        assert public.get('/t/'+replacement.rsplit('/',1)[1]).status_code==404
    finally:
        public_site.app.dependency_overrides.clear()
        public_site._buckets.clear()


def test_legacy_category_only_settings_keep_prices_private(env,monkeypatch):
    make,factory=env
    admin=make()
    def dep():
        with factory() as session:yield session
    public_site.app.dependency_overrides[db.db_session]=dep
    try:
        with factory.begin() as session:
            session.add(PriceItem(category='pc',title='LEGACY_PRIVATE_PRICE_MARKER',price=90000,cost=20000,active=True))
            org=session.get(Organization,1)
            org.intake_policy={**(org.intake_policy or {}),'_website':{
                'headline':'','description':'','hours':'','tracking':False,
                'price_ids':[],'categories':['pc'],
            }}
        settings=ok(admin.get('/api/website-settings'))['settings']
        assert settings['price_mode']=='selected'
        assert settings['categories']==['pc']
        assert settings['price_ids']==[]
        public=TestClient(public_site.app)
        html=public.get('/').text
        assert 'LEGACY_PRIVATE_PRICE_MARKER' not in html
    finally:
        public_site.app.dependency_overrides.clear()


def test_legacy_custom_copy_without_selected_prices_stays_private(env,monkeypatch):
    make,factory=env
    admin=make()
    def dep():
        with factory() as session:yield session
    public_site.app.dependency_overrides[db.db_session]=dep
    try:
        with factory.begin() as session:
            session.add(PriceItem(category='pc',title='LEGACY_COPY_ONLY_PRIVATE_MARKER',price=99000,cost=25000,active=True))
            org=session.get(Organization,1)
            org.intake_policy={**(org.intake_policy or {}),'_website':{
                'headline':'Наш сервисный центр','description':'Описание сервиса','hours':'',
                'tracking':False,'price_ids':[],'categories':[],
            }}
        settings=ok(admin.get('/api/website-settings'))['settings']
        assert settings['price_mode']=='selected'
        assert settings['headline']=='Наш сервисный центр'
        assert settings['price_ids']==[] and settings['categories']==[]
        html=TestClient(public_site.app).get('/').text
        assert 'LEGACY_COPY_ONLY_PRIVATE_MARKER' not in html
    finally:
        public_site.app.dependency_overrides.clear()


def test_legacy_selected_prices_without_category_selection_remain_visible(env,monkeypatch):
    make,factory=env
    admin=make()
    def dep():
        with factory() as session:yield session
    public_site.app.dependency_overrides[db.db_session]=dep
    try:
        with factory.begin() as session:
            item=PriceItem(category='pc',title='LEGACY_SELECTED_PRICE_MARKER',price=85000,cost=19000,active=True)
            session.add(item);session.flush();price_id=item.id
            org=session.get(Organization,1)
            org.intake_policy={**(org.intake_policy or {}),'_website':{
                'headline':'','description':'','hours':'','tracking':False,
                'price_ids':[price_id],'categories':[],
            }}
        settings=ok(admin.get('/api/website-settings'))['settings']
        assert settings['price_mode']=='selected'
        assert settings['price_ids']==[price_id]
        assert 'pc' in settings['categories']
        html=TestClient(public_site.app).get('/').text
        assert 'LEGACY_SELECTED_PRICE_MARKER' in html
    finally:
        public_site.app.dependency_overrides.clear()


def test_workbench_uses_only_published_categories(env,monkeypatch):
    make,factory=env
    admin=make()
    def dep():
        with factory() as session:yield session
    public_site.app.dependency_overrides[db.db_session]=dep
    try:
        settings=ok(admin.get('/api/website-settings'))['settings']
        settings.update(categories=['pc'],price_mode='all',price_ids=[],excluded_price_ids=[])
        ok(admin.put('/api/website-settings',json=settings))
        html=TestClient(public_site.app).get('/').text
        bench=html.split('data-workbench>',1)[1].split('</section>',1)[0]
        assert 'data-bench-choice="computers">Компьютеры</a>' in bench
        assert 'data-bench-panel="computers"' in bench
        assert 'data-bench-choice="mobile"' not in bench
        assert 'data-bench-choice="printing"' not in bench
    finally:
        public_site.app.dependency_overrides.clear()


def test_returning_customer_home_opens_account_without_reentering_receipt(env,monkeypatch):
    make,factory=env
    admin=make();engineer=make('engineer')
    def dep():
        with factory() as session:yield session
    public_site.app.dependency_overrides[db.db_session]=dep
    try:
        settings=ok(admin.get('/api/website-settings'))['settings']
        settings['tracking']=True
        ok(admin.put('/api/website-settings',json=settings))
        item=intake(admin);oid=item['order']['id']
        with factory.begin() as session:
            session.get(Client,session.get(Order,oid).client_id).phone='8 (900) 123-45-67'
        link=ok(engineer.post('/api/orders/'+str(oid)+'/customer-link'))['url']
        token=link.rsplit('/',1)[1]
        public=TestClient(public_site.app,base_url='https://customer.example.org')
        response=public.post('/t/'+token,data={'phone':'79001234567','remember':'1'})
        assert response.status_code==200
        home=public.get('/')
        assert home.status_code==200
        assert 'Мой кабинет' in home.text
        assert 'Ваши сохранённые ремонты доступны в кабинете' in home.text
        add_more=home.text.index('<details class="tracking-add-more">')
        add_more_end=home.text.index('</details>',add_more)
        assert add_more < home.text.index('id="code"',add_more) < add_more_end
        assert add_more < home.text.index('id="phone"',add_more) < add_more_end
        assert public.get('/account').status_code==200
        add_page=public.get('/?add=1')
        assert '<details class="tracking-add-more" open>' in add_page.text
    finally:
        public_site.app.dependency_overrides.clear()


def test_customer_can_log_in_with_verified_phone_or_email(env,monkeypatch):
    make,factory=env
    admin=make()
    settings=ok(admin.get('/api/website-settings'))['settings']
    settings['tracking']=True
    ok(admin.put('/api/website-settings',json=settings))
    def dep():
        with factory() as session:yield session
    public_site.app.dependency_overrides[db.db_session]=dep
    try:
        with factory.begin() as session:
            session.add(PortalAccount(
                email='customer@example.com',
                phone='79001234567',
                password_hash=ph.hash('customer-password-123'),
            ))
        phone_client=TestClient(public_site.app,base_url='https://customer.example.org')
        response=portal_login(phone_client,{
            'login':'8 (900) 123-45-67',
            'password':'customer-password-123',
        })
        assert response.status_code==200
        assert 'Мои ремонты' in response.text
        assert phone_client.get('/account').status_code==200

        email_client=TestClient(public_site.app,base_url='https://customer.example.org')
        response=portal_login(email_client,{
            'email':'customer@example.com',
            'password':'customer-password-123',
        })
        assert response.status_code==200
        assert 'Мои ремонты' in response.text
    finally:
        public_site.app.dependency_overrides.clear()


def test_receipt_saved_to_guest_account_remembers_verified_phone(env,monkeypatch):
    make,factory=env
    admin=make();engineer=make('engineer')
    def dep():
        with factory() as session:yield session
    public_site.app.dependency_overrides[db.db_session]=dep
    try:
        settings=ok(admin.get('/api/website-settings'))['settings']
        settings['tracking']=True
        ok(admin.put('/api/website-settings',json=settings))
        item=intake(admin);oid=item['order']['id']
        with factory.begin() as session:
            session.get(Client,session.get(Order,oid).client_id).phone='8 (900) 123-45-67'
        link=ok(engineer.post('/api/orders/'+str(oid)+'/customer-link'))['url']
        public=TestClient(public_site.app,base_url='https://customer.example.org')
        response=public.post('/t/'+link.rsplit('/',1)[1],data={'phone':'79001234567','remember':'1'})
        assert response.status_code==200
        with factory() as session:
            account=session.query(PortalAccount).filter_by(phone='79001234567').first()
            assert account is not None and account.email is None
    finally:
        public_site.app.dependency_overrides.clear()


def test_shared_phone_requires_email_to_disambiguate_customer_accounts(env,monkeypatch):
    make,factory=env
    admin=make()
    settings=ok(admin.get('/api/website-settings'))['settings']
    settings['tracking']=True
    ok(admin.put('/api/website-settings',json=settings))
    def dep():
        with factory() as session:yield session
    public_site.app.dependency_overrides[db.db_session]=dep
    try:
        with factory.begin() as session:
            session.add_all([
                PortalAccount(email='first@example.com',phone='79001234567',password_hash=ph.hash('first-password-123')),
                PortalAccount(email='second@example.com',phone='79001234567',password_hash=ph.hash('second-password-123')),
            ])
        public=TestClient(public_site.app,base_url='https://customer.example.org')
        ambiguous=portal_login(public,{
            'login':'79001234567','password':'first-password-123',
        })
        assert ambiguous.status_code==400
        assert 'Не удалось войти' in ambiguous.text
        by_email=portal_login(public,{
            'login':'first@example.com','password':'first-password-123',
        })
        assert by_email.status_code==200 and 'Мои ремонты' in by_email.text
    finally:
        public_site.app.dependency_overrides.clear()


def test_existing_email_account_backfills_phone_from_verified_repair(env,monkeypatch):
    make,factory=env
    admin=make();engineer=make('engineer')
    def dep():
        with factory() as session:yield session
    public_site.app.dependency_overrides[db.db_session]=dep
    try:
        settings=ok(admin.get('/api/website-settings'))['settings']
        settings['tracking']=True
        ok(admin.put('/api/website-settings',json=settings))
        item=intake(admin);oid=item['order']['id']
        with factory.begin() as session:
            order=session.get(Order,oid)
            session.get(Client,order.client_id).phone='8 (900) 123-45-67'
        token=ok(engineer.post('/api/orders/'+str(oid)+'/customer-link'))['url'].rsplit('/',1)[1]
        with factory.begin() as session:
            order=session.get(Order,oid)
            account=PortalAccount(email='legacy@example.com',password_hash=ph.hash('legacy-password-123'))
            session.add(account);session.flush()
            session.add(PortalGrant(account_id=account.id,order_id=oid,client_id=order.client_id,tracking_token=token))
        public=TestClient(public_site.app,base_url='https://customer.example.org')
        response=portal_login(public,{
            'login':'legacy@example.com','password':'legacy-password-123',
        })
        assert response.status_code==200 and 'Мои ремонты' in response.text
        with factory() as session:
            account=session.query(PortalAccount).filter_by(email='legacy@example.com').first()
            assert account.phone=='79001234567'
    finally:
        public_site.app.dependency_overrides.clear()

def test_customer_login_rejects_missing_csrf_token(env,monkeypatch):
    make,factory=env
    admin=make()
    settings=ok(admin.get('/api/website-settings'))['settings']
    settings['tracking']=True
    ok(admin.put('/api/website-settings',json=settings))
    def dep():
        with factory() as session:yield session
    public_site.app.dependency_overrides[db.db_session]=dep
    try:
        with factory.begin() as session:
            session.add(PortalAccount(email='csrf@example.com',password_hash=ph.hash('csrf-password-123')))
        public=TestClient(public_site.app,base_url='https://customer.example.org')
        response=public.post('/account/login',data={
            'login':'csrf@example.com','password':'csrf-password-123','csrf':'A'*43,
        })
        assert response.status_code==403
        assert 'Форма входа устарела' in response.text
        account=public.get('/account')
        assert account.status_code==200 and 'Мои ремонты' not in account.text
        csrf=re.search(r'name="csrf" value="([^"]+)"',account.text).group(1)
        second_form=public.get('/account/login')
        csrf_again=re.search(r'name="csrf" value="([^"]+)"',second_form.text).group(1)
        assert csrf_again==csrf
        response=public.post('/account/login',data={
            'login':'csrf@example.com','password':'csrf-password-123','csrf':csrf,
        })
        assert response.status_code==200 and 'Мои ремонты' in response.text
    finally:
        public_site.app.dependency_overrides.clear()

def test_rate_limit_uses_socket_peer_not_forwarded_headers():
    request=SimpleNamespace(
        client=SimpleNamespace(host='127.0.0.1'),
        headers={'x-forwarded-for':'198.51.100.23, 10.2.3.4'},
    )
    assert public_site.client_ip(request)=='127.0.0.1'
def test_expired_guest_accounts_are_purged_but_registered_and_active_accounts_remain(env,monkeypatch):
    make,factory=env
    monkeypatch.setattr(portal_accounts,'customer_session',factory)
    old=now()-timedelta(days=31)
    expired_hash='a'*64;registered_hash='b'*64;active_hash='c'*64
    with factory.begin() as session:
        expired=PortalAccount(created_at=old)
        registered=PortalAccount(email='retained@example.com',created_at=old)
        active_guest=PortalAccount(created_at=old)
        session.add_all([expired,registered,active_guest]);session.flush()
        expired_id,registered_id,active_id=expired.id,registered.id,active_guest.id
        session.add_all([
            PortalSession(token_hash=expired_hash,account_id=expired_id,csrf='x'*43,expires_at=now()-timedelta(hours=1)),
            PortalSession(token_hash=registered_hash,account_id=registered_id,csrf='y'*43,expires_at=now()-timedelta(hours=1)),
            PortalSession(token_hash=active_hash,account_id=active_id,csrf='z'*43,expires_at=now()+timedelta(days=1)),
        ])
    portal_accounts.cleanup_expired_guests()
    with factory() as session:
        assert session.get(PortalAccount,expired_id) is None
        assert session.get(PortalAccount,registered_id) is not None
        assert session.get(PortalAccount,active_id) is not None
        assert session.get(PortalSession,expired_hash) is None
        assert session.get(PortalSession,registered_hash) is None
        assert session.get(PortalSession,active_hash) is not None

def test_customer_site_same_origin_mount_rewrites_paths_and_cookies(env):
    make,factory=env
    admin=make()
    def dep():
        with factory() as session:yield session
    public_site.app.dependency_overrides[db.db_session]=dep
    try:
        settings=ok(admin.get('/api/website-settings'))['settings']
        settings['tracking']=True
        ok(admin.put('/api/website-settings',json=settings))
        parent=FastAPI()
        parent.mount('/customer',public_site.app)
        public=TestClient(parent,base_url='https://customer.example.org')
        home=public.get('/customer/')
        assert home.status_code==200
        assert 'href="/customer/#devices"' in home.text
        assert 'src="/customer/assets/customer-site.js"' in home.text
        assert public.get('/customer/assets/customer-site.js').status_code==200
        assert public.get('/customer/logo').status_code in (200,404)
        login=public.get('/customer/account/login')
        assert login.status_code==200
        assert 'action="/customer/account/login"' in login.text
        cookie=login.headers.get('set-cookie','').lower()
        assert 'sc_login_csrf=' in cookie and 'path=/customer/account' in cookie
        response=public.post('/customer/account/login',data={
            'login':'missing@example.com','password':'wrong-password-123','csrf':'A'*43,
        })
        assert response.status_code==403
    finally:
        public_site.app.dependency_overrides.clear()


def test_price_catalog_has_compact_independent_groups_and_russian_counts(env):
    from app.public_site import ru_count
    assert [ru_count(n,'позиция','позиции','позиций') for n in (1,2,5,11,21,24)]==[
        '1 позиция','2 позиции','5 позиций','11 позиций','21 позиция','24 позиции']
    _,factory=env
    def dep():
        with factory() as session:yield session
    public_site.app.dependency_overrides[db.db_session]=dep
    try:
        with factory.begin() as session:
            for i in range(40):
                session.add(PriceItem(category='cartridge',title=f'Заправка тест-{i}',price=65000,active=True))
            session.add(PriceItem(category='printer',title='Проверка принтера',price=50000,active=True))
        html=TestClient(public_site.app).get('/').text.split('</style>',1)[1]
        assert 'data-showcase-tab="printing"' in html and 'data-showcase-tab="refills"' in html
        assert '<details class="price-group" data-price-group data-category="cartridge">' in html
        assert '<details class="price-group" data-price-group data-category="printer">' in html
        assert 'data-price-jump="printer"' in html and 'data-price-jump="cartridge"' in html
        assert 'Заправка тест-39' in html and 'Проверка принтера' in html
    finally:
        public_site.app.dependency_overrides.clear()


def test_service_chapters_are_visible_without_script_and_use_only_public_tariffs(env):
    make,factory=env
    admin=make()
    def dep():
        with factory() as session:yield session
    public_site.app.dependency_overrides[db.db_session]=dep
    try:
        with factory.begin() as session:
            public=PriceItem(category='printer',title='PUBLIC_CHAPTER_MARKER',price=65000,active=True)
            private=PriceItem(category='printer',title='PRIVATE_CHAPTER_MARKER',price=10000,active=True)
            session.add_all([public,private]);session.flush()
            public_id=public.id
        settings=ok(admin.get('/api/website-settings'))['settings']
        settings.update(categories=['printer','cartridge'],price_mode='selected',price_ids=[public_id])
        ok(admin.put('/api/website-settings',json=settings))
        html=TestClient(public_site.app).get('/').text.split('</style>',1)[1]
        assert 'href="#showcase-panel-printing"' in html
        assert 'href="#showcase-panel-refills"' in html
        assert 'chapter-printing' in html and 'chapter-refills' in html
        assert 'class="device-art"' in html
        assert 'PUBLIC_CHAPTER_MARKER' in html and 'PRIVATE_CHAPTER_MARKER' not in html
        assert 'data-reading-progress' in html
        assert 'Примеры цен из прайса' in html
        assert 'Стоимость уточняется после диагностики' in html
    finally:
        public_site.app.dependency_overrides.clear()


def test_seo_settings_and_public_favicon(env):
    make,factory=env;admin=make()
    def dep():
        with factory() as session:yield session
    public_site.app.dependency_overrides[db.db_session]=dep
    try:
        public=TestClient(public_site.app,base_url='https://customer.example.org')
        assert public.get('/favicon.ico').status_code==200
        cfg=ok(admin.get('/api/website-settings'))['settings']
        cfg.update(seo_title='Ремонт & сервис',seo_description='Описание сервиса',seo_keywords='ремонт, ноутбук',seo_city='Обь',seo_google_verification='abc-123',seo_yandex_verification='def456',seo_index=False)
        ok(admin.put('/api/website-settings',json=cfg))
        page=public.get('/')
        assert '<title>Ремонт &amp; сервис</title>' in page.text
        assert 'name="keywords" content="ремонт, ноутбук"' in page.text
        assert 'name="google-site-verification" content="abc-123"' in page.text
        assert 'name="yandex-verification" content="def456"' in page.text
        assert 'application/ld+json' in page.text and '"addressLocality": "Обь"' in page.text
        assert 'rel="icon" href="/favicon.ico"' in page.text
        assert page.headers['X-Robots-Tag']=='noindex, follow'
        assert public.get('/account/login').headers['X-Robots-Tag']=='noindex, nofollow'
    finally:
        public_site.app.dependency_overrides.clear()
