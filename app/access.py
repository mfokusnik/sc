"""Staff provisioning and opt-in SMTP password recovery. No email login."""
import re,secrets,smtplib,ssl,time,logging,os
from email.message import EmailMessage
from datetime import timedelta
from collections import defaultdict
from threading import Lock
from typing import Literal
from fastapi import APIRouter,Depends,HTTPException,BackgroundTasks,Request
from sqlalchemy import select,update,delete
from sqlalchemy.orm import Session
from pydantic import Field,field_validator
from .db import db_session
from .models import User,LoginSession,PasswordRecovery,MailSettings,now
from .domain import get,event
from .schemas import Strict
from .security import require,current,can,ph,sha
from .presentation import user_dict,fields

router=APIRouter()
log=logging.getLogger(__name__)
def email_valid(v):
    return not v or bool(re.fullmatch(r'[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+',v))
def lock_account(db,uid):
    db.execute(update(User).where(User.id==uid).values(login=User.login))
    return db.get(User,uid,populate_existing=True)
def invalidate(db,uid):
    db.execute(delete(LoginSession).where(LoginSession.user_id==uid))
    db.execute(delete(PasswordRecovery).where(PasswordRecovery.user_id==uid))
def safe_staff(u,target):
    if not can(u,'users') and not (can(u,'staff_access') and set(target.roles)=={'engineer'}):
        raise HTTPException(403,'Недостаточно прав')
@router.get('/api/staff-access')
def list_staff(db:Session=Depends(db_session),u=Depends(require('staff_access'))):
    return [user_dict(x) for x in db.scalars(select(User).order_by(User.name)) if set(x.roles)=={'engineer'}]
class AccessIn(Strict):
    login:str=Field(min_length=1,max_length=80)
    email:str=Field(default='',max_length=254)
    password:str|None=Field(default=None,min_length=12,max_length=256)
    activate:bool=False
    @field_validator('email')
    @classmethod
    def valid_email(cls,v):
        if not email_valid(v):raise ValueError('Некорректная почта')
        return v
@router.patch('/api/staff-access/{uid}')
def provision(uid:int,body:AccessIn,db:Session=Depends(db_session),u=Depends(require('staff_access'))):
    target=get(db,User,uid);target=lock_account(db,uid);safe_staff(u,target)
    if not re.fullmatch(r'[A-Za-z0-9_.-]{1,80}',body.login):raise HTTPException(422,'Логин: латиница, цифры, точка, дефис')
    if body.activate and not body.password and target.password_hash=='!':raise HTTPException(422,'Сначала назначьте пароль')
    changed=target.login!=body.login.lower() or target.email!=body.email or bool(body.password) or (body.activate and not target.active)
    target.login=body.login.lower();target.email=body.email
    if body.password:target.password_hash=ph.hash(body.password)
    if body.activate:target.active=True
    if changed:invalidate(db,uid);event(db,u,'user.access_changed','user',uid)
    db.commit();return user_dict(target)

class MailIn(Strict):
    host:str=Field(default='',max_length=254)
    port:Literal[465,587]=587
    sender:str=Field(default='',max_length=254)
    username:str=Field(default='',max_length=254)
    @field_validator('host')
    @classmethod
    def host_format(cls,v):
        if v and not re.fullmatch(r'[A-Za-z0-9.-]+',v):raise ValueError('Укажите DNS-имя SMTP-сервера')
        return v
    @field_validator('sender')
    @classmethod
    def sender_format(cls,v):
        if not email_valid(v):raise ValueError('Некорректная почта')
        return v

def mail_config(db):
    m=db.get(MailSettings,1)
    return fields(m,'host','port','sender','username') if m else MailIn().model_dump()
def mail_ready(c):
    return bool(c['host'] and c['sender'] and (not c['username'] or os.getenv('SMTP_PASSWORD')))
def send_mail(c,to,subject,body,attachment=None):
    msg=EmailMessage();msg['From']=c['sender'];msg['To']=to;msg['Subject']=subject;msg.set_content(body)
    if attachment is not None:
        filename,data=attachment
        msg.add_attachment(data,maintype='application',subtype='zip',filename=filename)
    context=ssl.create_default_context()
    client=smtplib.SMTP_SSL(c['host'],465,timeout=10,context=context) if c['port']==465 else smtplib.SMTP(c['host'],587,timeout=10)
    with client as smtp:
        if c['port']==587:smtp.ehlo();smtp.starttls(context=context);smtp.ehlo()
        if c['username']:smtp.login(c['username'],os.environ['SMTP_PASSWORD'])
        smtp.send_message(msg)
def send_recovery(c,to,code):
    try:send_mail(c,to,'Service Center: восстановление доступа','Код восстановления: '+code+'\nДействует 20 минут. Введите код на странице входа. Если вы не запрашивали восстановление, проигнорируйте письмо.')
    except Exception:log.warning('Password recovery email delivery failed')
@router.get('/api/mail-settings')
def get_mail(db:Session=Depends(db_session),u=Depends(require('settings'))):
    c=mail_config(db);return {**c,'configured':mail_ready(c),'password_configured':bool(os.getenv('SMTP_PASSWORD'))}
@router.put('/api/mail-settings')
def put_mail(body:MailIn,db:Session=Depends(db_session),u=Depends(require('settings'))):
    if bool(body.host)!=bool(body.sender):raise HTTPException(422,'Укажите сервер и адрес отправителя')
    m=db.get(MailSettings,1)
    if not m:m=MailSettings(id=1);db.add(m)
    for k,v in body.model_dump().items():setattr(m,k,v)
    event(db,u,'mail.settings_updated','organization',1);db.commit()
    return {**body.model_dump(),'configured':mail_ready(body.model_dump()),'password_configured':bool(os.getenv('SMTP_PASSWORD'))}
class TestMail(Strict):
    to:str=Field(min_length=3,max_length=254)
@router.post('/api/mail-settings/test')
def test_mail(body:TestMail,db:Session=Depends(db_session),u=Depends(require('settings'))):
    c=mail_config(db)
    if not mail_ready(c) or not email_valid(body.to):raise HTTPException(422,'Настройте SMTP и укажите адрес')
    try:send_mail(c,body.to,'Service Center: проверка почты','Почтовое подключение работает.')
    except Exception:raise HTTPException(422,'Не удалось отправить письмо. Проверьте SMTP, TLS и пароль приложения.')
    return {'ok':True}

attempts=defaultdict(list);guard=Lock()
def throttle(req):
    t=time.monotonic();key=req.client.host if req.client else 'unknown'
    with guard:
        if len(attempts)>2000:
            for k in list(attempts):
                if not any(t-a<60 for a in attempts[k]):attempts.pop(k,None)
            if len(attempts)>2000:raise HTTPException(429,'Повторите позже')
        attempts[key]=[a for a in attempts[key] if t-a<60]
        if len(attempts[key])>=10:raise HTTPException(429,'Повторите позже')
        attempts[key].append(t)
class RecoveryStart(Strict):
    login:str=Field(min_length=1,max_length=80)
class RecoveryFinish(RecoveryStart):
    code:str=Field(min_length=32,max_length=100)
    password:str=Field(min_length=12,max_length=256)
@router.get('/api/recovery/status')
def recovery_status(db:Session=Depends(db_session)):
    return {'enabled':mail_ready(mail_config(db))}
@router.post('/api/recovery/request')
def recovery_request(body:RecoveryStart,request:Request,tasks:BackgroundTasks,db:Session=Depends(db_session)):
    throttle(request);c=mail_config(db)
    target=db.scalar(select(User).where(User.login==body.login.lower()))
    if mail_ready(c) and target and target.active and target.email:
        target=lock_account(db,target.id)
        if target.login!=body.login.lower() or not target.active or not target.email:return {'ok':True}
        previous=db.get(PasswordRecovery,target.id)
        if not previous or previous.created_at<now()-timedelta(minutes=2):
            code=secrets.token_urlsafe(32);t=now()
            if previous:db.delete(previous);db.flush()
            db.add(PasswordRecovery(user_id=target.id,token_hash=sha(code),created_at=t,expires_at=t+timedelta(minutes=20)))
            db.commit();tasks.add_task(send_recovery,c,target.email,code)
    return {'ok':True}
@router.post('/api/recovery/reset')
def recovery_reset(body:RecoveryFinish,request:Request,db:Session=Depends(db_session)):
    throttle(request)
    target=db.scalar(select(User).where(User.login==body.login.lower()))
    if not target:raise HTTPException(422,'Неверный или истёкший код')
    target=lock_account(db,target.id);r=db.get(PasswordRecovery,target.id)
    if target.login!=body.login.lower() or not target.active or not r or r.expires_at<=now() or not secrets.compare_digest(r.token_hash,sha(body.code)):
        raise HTTPException(422,'Неверный или истёкший код')
    target.password_hash=ph.hash(body.password);invalidate(db,target.id)
    event(db,target,'user.password_recovered','user',target.id);db.commit();return {'ok':True}
