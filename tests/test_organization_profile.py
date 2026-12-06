from sqlalchemy.orm import sessionmaker
from app import bootstrap, db, models
from app.organization_profiles import initial_organization

def test_new_database_and_restart_preserve_settings(tmp_path,monkeypatch):
    engine=db.make_engine('sqlite:///'+str(tmp_path/'profile.db'))
    db.Base.metadata.create_all(engine)
    factory=sessionmaker(bind=engine,expire_on_commit=False)
    monkeypatch.setattr(bootstrap,'SessionLocal',factory)
    monkeypatch.setenv('SC_ORGANIZATION_PROFILE','mercury')
    bootstrap.bootstrap()
    with factory.begin() as session:
        row=session.get(models.Organization,1)
        assert row.name=='ООО «Меркурий»'
        assert row.brand_name=='Альфа-М' and row.brand_icon.startswith(b'\x89PNG')
        assert row.accent=='#FF9D32'
        assert row.inn=='5404362809'
        assert row.ogrn=='1085404015729'
        assert row.timezone=='Asia/Novosibirsk'
        assert row.phone=='+7 (952) 915-56-89'
        assert '25Б' in row.address
        row.name='Другой сервис'
        row.brand_name='Другой бренд'
        row.brand_icon=None
        row.inn=''
    bootstrap.bootstrap()
    with factory() as session:
        row=session.get(models.Organization,1)
        assert row.name=='Другой сервис' and row.inn==''
        assert row.brand_name=='Другой бренд' and row.brand_icon is None
    engine.dispose()

def test_generic_profile(monkeypatch):
    monkeypatch.setenv('SC_ORGANIZATION_PROFILE','generic')
    assert initial_organization()=={}
