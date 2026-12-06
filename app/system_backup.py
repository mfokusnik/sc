"""On-demand private PostgreSQL dump for authenticated administrators."""
import os
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.engine import make_url
from starlette.background import BackgroundTask
from .config import settings
from .security import require

router=APIRouter()
gate=Lock()

def available():
    return (make_url(settings.database_url).get_backend_name()=='postgresql'
            and bool(shutil.which('pg_dump')) and bool(shutil.which('pg_restore')))

def create_dump(dest):
    url=make_url(settings.database_url)
    env={**os.environ,'PGPASSWORD':url.password or '', 'PGCONNECT_TIMEOUT':'10'}
    args=['pg_dump','--format=custom','--no-password','--file',str(dest)]
    if url.host:args+=['--host',url.host]
    if url.port:args+=['--port',str(url.port)]
    if url.username:args+=['--username',url.username]
    args+=['--dbname',url.database]
    subprocess.run(args,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True,timeout=600)
    if not dest.stat().st_size:raise RuntimeError('empty dump')
    subprocess.run(['pg_restore','--list',str(dest)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True,timeout=30)

@router.get('/api/system/backup-status')
def backup_status(u=Depends(require('settings'))):
    return {'available':available()}

@router.get('/api/system/backup')
def backup(u=Depends(require('settings'))):
    if not available():
        raise HTTPException(503,'Создание копии из интерфейса доступно в PostgreSQL с установленным pg_dump.')
    if not gate.acquire(blocking=False):
        raise HTTPException(409,'Резервная копия уже создаётся.')
    folder=None
    try:
        folder=tempfile.TemporaryDirectory(prefix='sc-backup-')
        dest=Path(folder.name)/'backup.dump'
        create_dump(dest)
        stamp=datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%SZ')
        response=FileResponse(dest,filename=f'sc-{stamp}.dump',media_type='application/octet-stream',
                              headers={'Cache-Control':'no-store'},background=BackgroundTask(folder.cleanup))
        folder=None
        return response
    except (OSError,subprocess.SubprocessError,RuntimeError):
        raise HTTPException(503,'Не удалось создать резервную копию. Проверьте сервер и свободное место.')
    finally:
        if folder is not None:folder.cleanup()
        gate.release()
