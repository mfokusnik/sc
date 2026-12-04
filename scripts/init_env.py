from pathlib import Path
import secrets
p=Path(__file__).resolve().parents[1]/'.env'
if p.exists(): raise SystemExit('.env already exists; not overwritten')
p.write_text('POSTGRES_PASSWORD='+secrets.token_urlsafe(32)+'\nBOOTSTRAP_LOGIN=admin\nBOOTSTRAP_PASSWORD='+secrets.token_urlsafe(24)+'\nBIND_HOST=0.0.0.0\nAPP_PORT=9232\nCOOKIE_SECURE=0\n',encoding='utf-8')
p.chmod(0o600)
print('Created .env. Initial login: admin. Read BOOTSTRAP_PASSWORD from .env; do not share this file.')
