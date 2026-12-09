"""Print the staff URL and enable HTTPS by IP for a fresh VPS installation."""
import os
import time

from fastapi import HTTPException

from .db import SessionLocal
from .infrastructure import OPENER, Routes, addresses, caddyfile, proxy, public_ip, stored
from .operations import lock_org
from .setup import initialized


def server_ip():
    manual = os.getenv('SC_PUBLIC_IP', '').strip()
    if manual:
        return public_ip(manual)
    ssh = os.getenv('SSH_CONNECTION', '').split()
    if len(ssh) == 4:
        try:
            return public_ip(ssh[2])
        except HTTPException:
            pass
    with OPENER.open('https://api.ipify.org', timeout=6) as res:
        return public_ip(res.read(64).decode('ascii'))


def first_access():
    with SessionLocal() as db:
        org = lock_org(db)
        policy = org.intake_policy or {}
        if '_infrastructure' in policy or initialized(db):
            return addresses(stored(db))['staff']
        if os.getenv('SC_FIRST_ACCESS') == 'private':
            return ''
        routes = Routes(ip=server_ip(), staff_mode='ip')
        # Compose may return while the Caddy admin listener is still starting.
        for attempt in range(10):
            try:
                previous = proxy('GET', '/config/')
                break
            except HTTPException:
                if attempt == 9:
                    raise
                time.sleep(1)
        proxy('POST', '/load', caddyfile(routes).encode(), 'text/caddyfile')
        try:
            org.intake_policy = {**policy, '_infrastructure': routes.model_dump()}
            db.commit()
        except Exception:
            db.rollback()
            proxy('POST', '/load', previous)
            raise
        return addresses(routes)['staff']


if __name__ == '__main__':
    try:
        url = first_access()
    except (HTTPException, OSError, UnicodeError) as exc:
        raise SystemExit('Не удалось настроить первый вход: ' + str(getattr(exc, 'detail', exc)) +
                         '. Проверьте Caddy и повторите: SC_PUBLIC_IP=ВАШ_IP sh install_vps.sh')
    if url:
        print('SC запущен. Откройте в браузере: ' + url)
        print('На новой установке сразу создайте администратора. Для выпуска HTTPS откройте TCP 80 и 443.')
    else:
        print('SC запущен в закрытом режиме. Для входа используйте ранее настроенный доступ или SSH-туннель.')
