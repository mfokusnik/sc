"""Install/update the managed Compose stack without deleting its data."""
import json
from datetime import datetime, timezone
import subprocess
from pathlib import Path
if __package__:
    from .init_env import ensure_env
else:
    from init_env import ensure_env

ROOT=Path(__file__).resolve().parents[1]

def run(*args,**kwargs):
    return subprocess.run(['docker','compose',*args],cwd=ROOT,check=True,**kwargs)

# Use the Compose network address, not a loopback connection which may be trusted.
# Keep the password inside the database container: no command-line secret or log.
AUTH_PROBE = r'''export LC_ALL=C PGCONNECT_TIMEOUT=5 PGPASSWORD="$POSTGRES_PASSWORD"
exec psql -X -w -h db -U service -d service -Atqc 'SELECT 1'
'''
# Official PostgreSQL containers normally permit a local socket connection.
# psql's \password hashes the new password client-side instead of sending cleartext SQL.
AUTH_REPAIR = r'''set -eu
test "$POSTGRES_USER" = service
test "$POSTGRES_DB" = service
test -n "$POSTGRES_PASSWORD"
unset PGHOST PGHOSTADDR PGPASSWORD
export PGCONNECT_TIMEOUT=5
printf '%s\n%s\n' "$POSTGRES_PASSWORD" "$POSTGRES_PASSWORD" |
    psql -X -w -h /var/run/postgresql -U service -d service -v ON_ERROR_STOP=1 -c '\password service'
'''

def db_command(script):
    return subprocess.run(['docker','compose','exec','-T','db','sh','-ec',script],
                          cwd=ROOT,check=False,capture_output=True,text=True,timeout=30)

def ensure_db_auth():
    probe=db_command(AUTH_PROBE)
    if probe.returncode==0 and probe.stdout.strip()=='1':
        print('PostgreSQL: авторизация приложения проверена.',flush=True)
        return
    if 'password authentication failed for user "service"' not in probe.stderr:
        raise RuntimeError('PostgreSQL: не удалось проверить подключение по сети. Автоматическое изменение пароля не выполнялось.')
    print('PostgreSQL: пароль существующего тома не совпадает с настройками установки. Восстанавливаем доступ без удаления данных.',flush=True)
    repair=db_command(AUTH_REPAIR)
    if repair.returncode:
        raise RuntimeError('PostgreSQL: восстановление пароля через локальный сокет недоступно. База сохранена; требуется диагностика администратора.')
    probe=db_command(AUTH_PROBE)
    if probe.returncode or probe.stdout.strip()!='1':
        raise RuntimeError('PostgreSQL: повторная проверка авторизации не прошла. База не удалялась.')
    print('PostgreSQL: доступ восстановлен, авторизация подтверждена.',flush=True)

def main():
    ensure_env()
    started=datetime.now(timezone.utc).isoformat(timespec='seconds')
    try:
        run('up','-d','--wait','db')
        ensure_db_auth()
        # A restarting container can retain old credentials, image and health state.
        # Recreate only web; the verified database container and volumes stay untouched.
        print('SC: пересоздаём веб-контейнер с актуальной конфигурацией.',flush=True)
        run('up','-d','--build','--wait','--remove-orphans','--no-deps','--force-recreate','web')
        print('SC: запускаем отдельный клиентский сайт на порту 9233.',flush=True)
        run('up','-d','--build','--wait','--no-deps','--force-recreate','site')
    except (subprocess.CalledProcessError,subprocess.TimeoutExpired,RuntimeError) as exc:
        if isinstance(exc,RuntimeError) and not isinstance(exc,subprocess.SubprocessError):
            print(str(exc),flush=True)
        print('SC не запустился. Диагностика контейнеров:',flush=True)
        subprocess.run(['docker','compose','ps','-a'],cwd=ROOT,check=False)
        subprocess.run(['docker','compose','logs','--since',started,'--timestamps','--tail=120','web','db','site'],cwd=ROOT,check=False)
        raise SystemExit(getattr(exc,'returncode',1)) from None
    cfg=json.loads(run('config','--format','json',capture_output=True,text=True).stdout)
    ports=cfg.get('services',{}).get('web',{}).get('ports',[])
    port=next((str(p['published']) for p in ports if p.get('target')==9232),'9232')
    print('Откройте http://localhost:'+port+' (или адрес сервера).')
    print('Клиентский сайт: http://localhost:9233 (или адрес сервера, порт 9233).')
    print('Публикация прайса и ссылки на ремонт включаются в админке → «Сайт сервисного центра».')
    print('На пустой базе первый посетитель создаёт администратора. Ограничьте сетевой доступ до завершения настройки.')
    print('Для существующей базы войдите с прежними учётными данными.')
if __name__=='__main__':main()
