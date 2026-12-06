from datetime import datetime, timezone
from types import SimpleNamespace
from app.backup_schedule import latest_slot, encrypt_dump
from app.models import BackupSchedule
from test_workflows import ok
import pyzipper

def test_schedule_daily_month_end_and_downtime():
    p=SimpleNamespace(frequency='daily',hour=2,minute=0,weekday=0,month_days=[31])
    assert latest_slot(p,datetime(2026,12,6,1,tzinfo=timezone.utc)).day==5
    p.frequency='monthly'
    assert latest_slot(p,datetime(2027,2,28,3,tzinfo=timezone.utc)).day==28
    p.frequency='weekly';p.weekday=0
    assert latest_slot(p,datetime(2026,12,6,3,tzinfo=timezone.utc)).day==30

def test_zip_password_and_private_configuration(env,tmp_path,monkeypatch):
    from cryptography.fernet import Fernet
    monkeypatch.setenv('SC_BACKUP_KEY',Fernet.generate_key().decode())
    password='long-backup-password-123'
    source=tmp_path/'backup.dump';source.write_bytes(b'backup fixture')
    target=tmp_path/'backup.zip'
    encrypt_dump(source,target,password.encode())
    with pyzipper.AESZipFile(target) as z:
        z.setpassword(password.encode());assert z.read('backup.dump')==b'backup fixture'
    make,factory=env;admin=make();eng=make('engineer')
    url='/api/system/backup-schedule'
    assert eng.get(url).status_code==403
    r=ok(admin.put(url,json={'password':password,'enabled':False}))
    assert r['password_configured'] and 'password' not in r and 'password_token' not in r
    with factory() as db:
        assert password not in db.get(BackupSchedule,1).password_token
    assert admin.put(url,json={'enabled':True}).status_code==422 # SQLite fixture
