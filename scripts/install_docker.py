"""Convenient Docker installation; never overwrites .env or deletes data."""
import json
import subprocess
from pathlib import Path
from init_env import ensure_env

ROOT=Path(__file__).resolve().parents[1]
def run(*args,**kwargs):return subprocess.run(['docker','compose',*args],cwd=ROOT,check=True,**kwargs)
def main():
    ensure_env()
    run('up','-d','--build','--wait','--remove-orphans')
    cfg=json.loads(run('config','--format','json',capture_output=True,text=True).stdout)
    ports=cfg.get('services',{}).get('web',{}).get('ports',[])
    port=next((str(p['published']) for p in ports if p.get('target')==9232),'9232')
    print('Откройте http://localhost:'+port+' (или адрес сервера).')
    print('Клиентская страница: тот же адрес + /customer.')
    print('Публикация прайса и ссылки на ремонт включаются в админке → «Сайт сервисного центра».')
    print('На пустой базе первый посетитель создаёт администратора. Ограничьте сетевой доступ до завершения настройки.')
    print('Для существующей базы войдите с прежними учётными данными.')
if __name__=='__main__':main()
