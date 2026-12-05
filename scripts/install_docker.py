"""Convenient Docker installation; never overwrites .env or deletes data."""
import json
import subprocess
from pathlib import Path
from init_env import ensure_env

ROOT=Path(__file__).resolve().parents[1]
def run(*args,**kwargs):return subprocess.run(['docker','compose',*args],cwd=ROOT,check=True,**kwargs)
def main():
    ensure_env()
    run('up','-d','--build','--wait')
    cfg=json.loads(run('config','--format','json',capture_output=True,text=True).stdout)
    ports=cfg.get('services',{}).get('web',{}).get('ports',[])
    port=next((str(p['published']) for p in ports if p.get('target')==9232),'9232')
    print('Откройте http://localhost:'+port+' (или адрес сервера).')
    # Code goes directly to the installing operator, not the container log.
    result=subprocess.run(['docker','compose','exec','-T','web','python','-m','app.bootstrap','--setup-code'],cwd=ROOT,capture_output=True,text=True)
    if result.returncode==0:
        print('Одноразовый код установки (30 минут): '+result.stdout.strip())
        print('Введите этот код и придумайте логин и пароль в браузере.')
    elif result.returncode==2 and 'уже завершена' in result.stderr:
        print('Учётная запись уже создана. Войдите с существующим логином и паролем.')
    else:
        raise SystemExit('Не удалось получить код установки: '+result.stderr.strip())
if __name__=='__main__':main()
