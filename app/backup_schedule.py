"""Opt-in encrypted backups. PostgreSQL advisory lock prevents overlapping jobs."""
import asyncio
import calendar
import logging
import os
import re
import tempfile
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import Field
from sqlalchemy import select, text, update
from sqlalchemy.orm import Session
from .db import SessionLocal, db_session, engine
from .models import BackupSchedule, BackupRun, now
from .security import require
from .schemas import Strict
from .domain import org, event
from .operations import lock_org
from .access import mail_config, mail_ready, send_mail, email_valid
from .system_backup import available, create_dump, gate

router=APIRouter(prefix='/api/system/backup-schedule')
log=logging.getLogger(__name__)
ROOT=Path(os.getenv('SC_BACKUP_DIR','/app/backups'))
MAX_MAIL_BYTES=15*1024*1024
LOCK_ID=58121024

class Policy(Strict):
    enabled:bool=False
    frequency:Literal['daily','weekly','monthly']='daily'
    hour:int=Field(default=2,ge=0,le=23)
    minute:int=Field(default=0,ge=0,le=59)
    weekday:int=Field(default=0,ge=0,le=6)
    month_days:list[int]=Field(default_factory=lambda:[1],min_length=1,max_length=31)
    recipient:str=Field(default='',max_length=254)
    password:str|None=Field(default=None,min_length=16,max_length=256)
    retain:int=Field(default=14,ge=2,le=90)
    confirm_external:bool=False

def cipher():
    from cryptography.fernet import Fernet
    key=os.getenv('SC_BACKUP_KEY','')
    try:return Fernet(key.encode()) if key else None
    except ValueError:return None

def latest_slot(policy,local):
    # Last eligible local calendar occurrence, including missed days during downtime.
    for offset in range(62):
        day=local.date()-timedelta(days=offset)
        if policy.frequency=='weekly' and day.weekday()!=policy.weekday:continue
        if policy.frequency=='monthly':
            last=calendar.monthrange(day.year,day.month)[1]
            if day.day not in {min(x,last) for x in policy.month_days}:continue
        at=datetime.combine(day,time(policy.hour,policy.minute),tzinfo=local.tzinfo)
        if at<=local:return at
    return None

def run_dict(r):
    return {k:getattr(r,k) for k in ('id','started_at','finished_at','status','filename','size','mail_status','message')}

def snapshot(db):
    p=db.get(BackupSchedule,1)
    defaults=Policy().model_dump(exclude={'password','confirm_external'})
    data={k:getattr(p,k) for k in defaults} if p else defaults
    return {**data,'password_configured':bool(p and p.password_token),'key_configured':cipher() is not None,
        'mail_configured':mail_ready(mail_config(db)),'available':available(),
        'runs':[run_dict(r) for r in db.scalars(select(BackupRun).order_by(BackupRun.id.desc()).limit(30))]}

@router.get('')
def status(db:Session=Depends(db_session),u=Depends(require('settings'))):
    return snapshot(db)

@router.put('')
def configure(body:Policy,db:Session=Depends(db_session),u=Depends(require('settings'))):
    if any(x<1 or x>31 for x in body.month_days):raise HTTPException(422,'Дни месяца от 1 до 31')
    lock_org(db)
    p=db.get(BackupSchedule,1)
    if not p:p=BackupSchedule(id=1);db.add(p);db.flush()
    f=cipher()
    if body.password:
        if not f:raise HTTPException(422,'Настройте SC_BACKUP_KEY на сервере')
        p.password_token=f.encrypt(body.password.encode()).decode()
    if body.enabled and (not available() or not f or not p.password_token):
        raise HTTPException(422,'Для расписания нужны PostgreSQL, ключ сервера и пароль архива')
    if body.enabled:
        try:f.decrypt(p.password_token.encode())
        except Exception:raise HTTPException(422,'Ключ сервера изменился. Задайте пароль архива заново.')
    if body.recipient and (not email_valid(body.recipient) or not mail_ready(mail_config(db)) or not body.confirm_external):
        raise HTTPException(422,'Настройте SMTP, проверьте адрес и подтвердите отправку данных')
    for k,v in body.model_dump(exclude={'password','confirm_external'}).items():setattr(p,k,v)
    p.month_days=sorted(set(p.month_days))
    p.configured_at=now()
    # Saving a policy does not trigger a past occurrence. Use "Создать сейчас".
    p.last_slot=''
    event(db,u,'backup.schedule_updated','organization',1);db.commit()
    return snapshot(db)

def encrypt_dump(source,dest,password):
    import pyzipper
    with pyzipper.AESZipFile(dest,'w',compression=pyzipper.ZIP_STORED,encryption=pyzipper.WZ_AES) as z:
        z.setpassword(password);z.setencryption(pyzipper.WZ_AES,nbits=256)
        z.write(source,'backup.dump')
    # Read and authenticate the whole encrypted member before publishing the archive.
    with pyzipper.AESZipFile(dest) as z:
        z.setpassword(password)
        with z.open('backup.dump') as f:
            while f.read(1024*1024):pass

def rotate(retain):
    files=sorted((p for p in ROOT.glob('sc-*.zip') if re.fullmatch(r'sc-\d{8}-\d{6}Z-\d+\.zip',p.name)),reverse=True)
    for p in files[retain:]:p.unlink()

def execute(force=False):
    if not available():return None
    if not gate.acquire(blocking=False):return None
    try:
        with engine.connect() as conn:
            # This is a session lock; explicit unlock before connection returns to pool.
            acquired=conn.scalar(text('SELECT pg_try_advisory_lock(:id)'),{'id':LOCK_ID})
            conn.commit()
            if not acquired:return None
            try:
                return run_locked(force)
            finally:
                conn.execute(text('SELECT pg_advisory_unlock(:id)'),{'id':LOCK_ID});conn.commit()
    finally:gate.release()

def run_locked(force):
    with SessionLocal() as db:
        lock_org(db)
        p=db.get(BackupSchedule,1)
        if not p or not p.password_token or (not force and not p.enabled):return None
        if not force:
            slot=latest_slot(p,datetime.now(ZoneInfo(org(db).timezone)))
            if not slot:return None
            scheduled=slot.astimezone(timezone.utc).replace(tzinfo=None)
            if scheduled<p.configured_at or p.last_slot==slot.strftime('%Y-%m-%d %H:%M'):return None
            p.last_slot=slot.strftime('%Y-%m-%d %H:%M')
        # Any earlier "running" row belongs to a process that stopped before reporting.
        db.execute(update(BackupRun).where(BackupRun.status=='running').values(status='interrupted',finished_at=now(),message='Предыдущий процесс прерван'))
        recipient=p.recipient;retain=p.retain;token=p.password_token;mail=mail_config(db)
        r=BackupRun(mail_status='pending' if recipient else 'not_requested');db.add(r);db.commit()
        rid=r.id
        try:
            f=cipher()
            if not f:raise RuntimeError('key unavailable')
            password=f.decrypt(token.encode())
            ROOT.mkdir(mode=0o700,parents=True,exist_ok=True)
            name='sc-'+datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%SZ')+'-'+str(rid)+'.zip'
            with tempfile.TemporaryDirectory(prefix='.sc-backup-',dir=ROOT) as tmp:
                source=Path(tmp)/'backup.dump';archive=Path(tmp)/name
                create_dump(source);encrypt_dump(source,archive,password)
                archive.chmod(0o600)
                os.replace(archive,ROOT/name)
            r.filename=name;r.size=(ROOT/name).stat().st_size;r.status='saved'
            # Commit the successful local copy before attempting remote delivery.
            db.commit()
            if recipient:
                if not mail_ready(mail):r.mail_status='not_configured'
                elif r.size>MAX_MAIL_BYTES:r.mail_status='too_large'
                else:
                    try:
                        send_mail(mail,recipient,'SC: резервная копия','Зашифрованная резервная копия SC. Пароль передаётся отдельно.',(name,(ROOT/name).read_bytes()))
                        r.mail_status='sent'
                    except Exception:r.mail_status='failed'
            try:rotate(retain)
            except OSError:r.message='Копия создана, но не удалось удалить старые архивы'
        except Exception:
            log.warning('SC backup failed')
            r.status='failed';r.message='Не удалось создать зашифрованную копию. Проверьте ключ, пароль, PostgreSQL и свободное место.'
        r.finished_at=now();db.commit();return run_dict(r)

@router.post('/run')
def run_now(u=Depends(require('settings'))):
    result=execute(force=True)
    if result is None:raise HTTPException(409,'Настройте пароль и PostgreSQL либо дождитесь завершения копирования')
    return result

@router.get('/files/{rid}')
def download(rid:int,db:Session=Depends(db_session),u=Depends(require('settings'))):
    r=db.get(BackupRun,rid)
    if not r or not re.fullmatch(r'sc-\d{8}-\d{6}Z-\d+\.zip',r.filename or ''):raise HTTPException(404,'Архив не найден')
    path=ROOT/r.filename
    if not path.is_file():raise HTTPException(404,'Архив уже удалён по сроку хранения')
    return FileResponse(path,filename=r.filename,media_type='application/zip',headers={'Cache-Control':'no-store'})

async def scheduler():
    while True:
        try:await asyncio.to_thread(execute)
        except Exception:log.warning('SC backup scheduler tick failed')
        await asyncio.sleep(30)
