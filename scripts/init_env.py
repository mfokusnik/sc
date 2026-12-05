"""Generate infrastructure settings only; application credentials are created in the browser."""
from pathlib import Path
import secrets
import os

def ensure_env():
    p=Path(__file__).resolve().parents[1]/'.env'
    if p.exists():
        print('.env уже существует; настройки сохранены.')
        return p
    content='POSTGRES_PASSWORD='+secrets.token_urlsafe(32)+'\nBIND_HOST=0.0.0.0\nAPP_PORT=9232\nCOOKIE_SECURE=0\n'
    # Exclusive creation avoids overwriting existing infrastructure secrets.
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w',encoding='utf-8') as f:f.write(content)
    print('Создан .env с настройками инфраструктуры. Логин и пароль задаются в браузере.')
    return p
if __name__=='__main__':ensure_env()
