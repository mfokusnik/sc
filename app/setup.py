"""First visitor creates the administrator on a deliberately isolated empty installation."""
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from fastapi import APIRouter, Depends, HTTPException, Response, UploadFile, File, Form
from pydantic import Field, field_validator, ValidationError
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from .config import settings
from .db import db_session
from .models import SetupState, User
from .schemas import Strict
from .security import ph, COOKIE, new_session
from .domain import event
from .presentation import user_dict
from .initial_seed import describe_seed, restore_seed, MAX_BYTES
from .diagnostics import log_event
from typing import Literal

router=APIRouter(prefix='/api/setup')

class SetupIn(Strict):
    login:str=Field(min_length=1,max_length=80)
    password:str=Field(min_length=12,max_length=256)
    restore:bool=False
    seed_token:str|None=Field(default=None,max_length=64)
    completed_status:Literal['ready','issued']='ready'
    timezone:str|None=Field(default=None,max_length=80)
    wage_trigger:Literal['paid_issued','paid','completed']='paid'
    # Preserve API defaults for old clients; current UI explicitly sends the selected rate or null.
    wage_default_percent:int|None=Field(default=50,ge=0,le=100)

    @field_validator('timezone')
    @classmethod
    def valid_timezone(cls,v):
        if v is not None:
            try:ZoneInfo(v)
            except (ZoneInfoNotFoundError,ValueError):raise ValueError('Неизвестный часовой пояс IANA') from None
        return v

    @field_validator('login')
    @classmethod
    def login_format(cls,v):
        if not re.fullmatch(r'[A-Za-z0-9_.-]{1,80}',v):
            raise ValueError('Логин: латиница, цифры, точка, дефис')
        return v

    @field_validator('password',mode='before')
    @classmethod
    def password_format(cls,v):
        if isinstance(v,str) and (v!=v.strip() or v in ('change-this-password','REPLACE_WITH_UNIQUE_PASSWORD')):
            raise ValueError('Выберите пароль без пробелов по краям')
        return v

def initialized(db):
    return db.scalar(select(User.id).limit(1)) is not None

def lock_setup(db):
    # An UPDATE takes a database write lock in SQLite and a row lock in PostgreSQL.
    # Every initial account creation uses the same lock, including concurrent workers.
    result=db.execute(update(SetupState).where(SetupState.id==1).values(token_hash=SetupState.token_hash))
    if result.rowcount!=1:
        raise HTTPException(503,'Первичная настройка недоступна')
    state=db.get(SetupState,1,populate_existing=True)
    if initialized(db):
        raise HTTPException(409,'Первичная настройка уже завершена')
    return state

def create_initial_admin(db,body):
    state=lock_setup(db)
    u=User(login=body.login.lower(),name='Администратор',password_hash=ph.hash(body.password),roles=['admin','director'],active=True)
    db.add(u);db.flush()
    state.token_hash=None;state.expires_at=None
    event(db,u,'setup.completed','user',u.id)
    return u

@router.get('/status')
def setup_status(db:Session=Depends(db_session)):
    if initialized(db):return {'required':False}
    seed=describe_seed()
    return {'required':True, **({'seed':seed} if seed is not None else {})}

def finish_setup(body, response, db, raw=None):
    log_event('setup_stage',stage='create_admin',restore=body.restore)
    u=create_initial_admin(db,body)
    from .starter_prices import seed_prices
    log_event('setup_stage',stage='starter_prices')
    seed_prices(db)
    from .domain import org
    settings_row=org(db)
    if body.timezone is not None:settings_row.timezone=body.timezone
    settings_row.wage_trigger=body.wage_trigger
    settings_row.wage_default_percent=body.wage_default_percent
    settings_row.wage_refill_fixed=5000
    if body.restore:log_event('setup_stage',stage='restore_workbook')
    restored=restore_seed(db,u,body.seed_token,body.completed_status,raw) if body.restore else None
    log_event('setup_stage',stage='create_session')
    token,session=new_session(db,u,settings.session_hours)
    log_event('setup_stage',stage='commit')
    db.commit()
    log_event('setup_stage',stage='completed')
    response.set_cookie(COOKIE,token,httponly=True,secure=settings.cookie_secure,samesite='strict',max_age=settings.session_hours*3600,path='/')
    return {'user':user_dict(u),'csrf':session.csrf,**({'restored':restored} if restored is not None else {})}


@router.post('',status_code=201)
def setup_create(body:SetupIn,response:Response,db:Session=Depends(db_session)):
    return finish_setup(body,response,db)


def uploaded_seed(db, file):
    if initialized(db):
        raise HTTPException(409,'Первичная настройка уже завершена')
    try:
        if not (file.filename or '').lower().endswith('.xlsx'):
            log_event('seed_rejected',reason='extension')
            raise HTTPException(422,'Выберите готовую книгу .xlsx')
        raw=file.file.read(MAX_BYTES+1)
        if not raw or len(raw)>MAX_BYTES:
            log_event('seed_rejected',reason='size',bytes=len(raw))
            raise HTTPException(413,'Файл должен быть не больше 10 МБ')
        log_event('seed_upload',bytes=len(raw))
        return raw
    finally:
        file.file.close()


@router.post('/seed/inspect')
def inspect_uploaded_seed(file:UploadFile=File(...),db:Session=Depends(db_session)):
    return describe_seed(uploaded_seed(db,file))


@router.post('/seed/restore',status_code=201)
def restore_uploaded_seed(response:Response,file:UploadFile=File(...),config:str=Form(...),db:Session=Depends(db_session)):
    raw=uploaded_seed(db,file)
    try:
        body=SetupIn.model_validate_json(config)
    except ValidationError as exc:
        log_event('setup_config_rejected',count=exc.error_count())
        raise HTTPException(422,'Проверьте параметры установки') from None
    if not body.restore or not body.seed_token:
        raise HTTPException(422,'Сначала проверьте файл и подтвердите восстановление')
    return finish_setup(body,response,db,raw)
