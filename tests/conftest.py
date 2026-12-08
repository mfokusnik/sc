import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker
from app import main, db, models, public_site
from app.security import ph

@pytest.fixture
def env(tmp_path, monkeypatch):
    engine=db.make_engine('sqlite:///'+str(tmp_path/'test.db'))
    db.Base.metadata.create_all(engine)
    factory=sessionmaker(bind=engine,expire_on_commit=False)
    def dep():
        with factory() as session: yield session
    main.app.dependency_overrides[db.db_session]=dep
    monkeypatch.setattr(main,'SessionLocal',factory)
    main.attempts.clear()
    public_site._buckets.clear()
    with factory.begin() as s:
        s.add(models.Organization(id=1,name='Тестовый сервис',diagnosis_fee=50000))
        for login,roles in [('admin',['admin','director']),('engineer',['engineer']),('buyer',['buyer']),('reception',['reception']),('forms-director',['director'])]:
            s.add(models.User(login=login,name=login,password_hash=ph.hash('test-password-123'),roles=roles,active=True))
    def client(role='admin'):
        c=TestClient(main.app); r=c.post('/api/login',json={'login':role,'password':'test-password-123'}); assert r.status_code==200,r.text
        c.headers['X-CSRF-Token']=r.json()['csrf']; return c
    yield client,factory
    main.app.dependency_overrides.clear()
    public_site.app.dependency_overrides.clear()
    public_site.app.dependency_overrides[db.db_session]=db.customer_db_session
    public_site._buckets.clear()
    engine.dispose()
