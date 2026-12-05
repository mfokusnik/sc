"""Test-only helper, not copied into the Docker runtime. Seed disposable SQLite."""
from pathlib import Path
from app.bootstrap import bootstrap
from app.config import settings
from app.db import SessionLocal
from app.setup import SetupIn,create_initial_admin

def main():
    if not settings.database_url.startswith('sqlite:///'):
        raise SystemExit('This test helper requires disposable SQLite')
    path=Path(settings.database_url[len('sqlite:///'):]).resolve()
    if not path.parent.name.startswith(('sc-','service-')):
        raise SystemExit('This test helper requires a disposable test directory')
    bootstrap()
    with SessionLocal.begin() as db:
        create_initial_admin(db,SetupIn(login='admin',password='test-password-123'))
if __name__=='__main__':main()
