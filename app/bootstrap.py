import re
from sqlalchemy import select
from .config import settings
from .db import SessionLocal
from .models import User, Organization
from .security import ph

def bootstrap():
    with SessionLocal.begin() as db:
        if not db.get(Organization,1): db.add(Organization(id=1))
        if not db.scalar(select(User.id).limit(1)):
            pw=settings.bootstrap_password
            if len(pw)<12 or pw in ('change-this-password','REPLACE_WITH_UNIQUE_PASSWORD'): raise RuntimeError('Для первого запуска задайте BOOTSTRAP_PASSWORD (от 12 символов).')
            if not re.fullmatch(r'[A-Za-z0-9_.-]{1,80}',settings.bootstrap_login): raise RuntimeError('Некорректный BOOTSTRAP_LOGIN')
            db.add(User(login=settings.bootstrap_login.lower(),name='Администратор',password_hash=ph.hash(pw),roles=['admin','director'],active=True))
if __name__=='__main__': bootstrap()
