"""First-run setup: possession of a locally issued code, not first visitor wins."""
import re
import secrets
from datetime import timedelta
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import Field, field_validator
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from .config import settings
from .db import db_session
from .models import SetupState, User, now
from .schemas import Strict
from .security import ph, sha, COOKIE, new_session
from .domain import event
from .presentation import user_dict

router=APIRouter(prefix='/api/setup')

class SetupIn(Strict):
    code:str=Field(min_length=20,max_length=100)
    login:str=Field(min_length=1,max_length=80)
    password:str=Field(min_length=12,max_length=256)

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
    # All code issuance and creation use this same lock, including concurrent workers.
    result=db.execute(update(SetupState).where(SetupState.id==1).values(token_hash=SetupState.token_hash))
    if result.rowcount!=1:
        raise HTTPException(503,'Первичная настройка недоступна')
    state=db.get(SetupState,1,populate_existing=True)
    if initialized(db):
        raise HTTPException(409,'Первичная настройка уже завершена')
    return state

def issue_setup_code(db):
    state=lock_setup(db)
    code=secrets.token_urlsafe(32)
    state.token_hash=sha(code)
    state.expires_at=now()+timedelta(minutes=30)
    return code

def create_initial_admin(db,body):
    state=lock_setup(db)
    if not state.token_hash or not state.expires_at or state.expires_at<=now() or not secrets.compare_digest(state.token_hash,sha(body.code)):
        raise HTTPException(403,'Код установки недействителен или истёк. Получите новый код на сервере.')
    u=User(login=body.login.lower(),name='Администратор',password_hash=ph.hash(body.password),roles=['admin','director'],active=True)
    db.add(u);db.flush()
    state.token_hash=None;state.expires_at=None
    event(db,u,'setup.completed','user',u.id)
    return u

@router.get('/status')
def setup_status(db:Session=Depends(db_session)):
    return {'required':not initialized(db)}

@router.post('',status_code=201)
def setup_create(body:SetupIn,response:Response,db:Session=Depends(db_session)):
    u=create_initial_admin(db,body)
    token,session=new_session(db,u,settings.session_hours)
    db.commit()
    response.set_cookie(COOKIE,token,httponly=True,secure=settings.cookie_secure,samesite='strict',max_age=settings.session_hours*3600,path='/')
    return {'user':user_dict(u),'csrf':session.csrf}
