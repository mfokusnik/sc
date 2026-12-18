"""Private, advisory annotations. Never include these in public serializers."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .db import db_session
from .domain import get, event
from .models import InternalTag, InternalTagAssignment, Client, Order, User
from .security import require

router=APIRouter(prefix='/api/internal-tags')
Scope=Literal['client','order']
Icon=Literal['tag','star','building','handshake','message','wallet','alert','user','clock','shield','camera','package','check','tool','info']

class NewTag(BaseModel):
    model_config=ConfigDict(extra='forbid')
    name:str=Field(min_length=1,max_length=80)
    description:str=Field(default='',max_length=300)
    icon:Icon='tag'

    @field_validator('name')
    @classmethod
    def clean_name(cls,name):
        name=' '.join(name.split())
        if not name or any(ord(c)<32 for c in name):
            raise ValueError('Укажите название тега')
        return name

class TagSettings(NewTag):
    show_in_summary:bool=False
    active:bool=True

class TagCreate(TagSettings):
    scope:Scope

class Assign(BaseModel):
    model_config=ConfigDict(extra='forbid')
    tag_id:int|None=Field(default=None,gt=0)
    new_tag:NewTag|None=None
    note:str=Field(default='',max_length=500)

    @model_validator(mode='after')
    def one_tag(self):
        if (self.tag_id is None)==(self.new_tag is None):
            raise ValueError('Выберите тег или создайте новый')
        return self

def tag_dict(t):
    return dict(id=t.id,scope=t.scope,name=t.name,description=t.description,icon=t.icon,
                show_in_summary=t.show_in_summary,active=t.active)

def target_column(scope):
    return InternalTagAssignment.client_id if scope=='client' else InternalTagAssignment.order_id

def target(db,scope,identifier):
    return get(db,Client if scope=='client' else Order,identifier)

def duplicate(db,scope,name,exclude=None):
    stmt=select(InternalTag).where(InternalTag.scope==scope,InternalTag.name_key==name.casefold())
    if exclude is not None:stmt=stmt.where(InternalTag.id!=exclude)
    return db.scalar(stmt)

def commit(db):
    try:db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409,'Тег уже существует или запись изменилась. Обновите список.')

@router.get('/settings')
def settings(db:Session=Depends(db_session),u=Depends(require('settings'))):
    return [tag_dict(t) for t in db.scalars(select(InternalTag).order_by(InternalTag.scope,InternalTag.name_key))]

@router.post('/settings',status_code=201)
def create_tag(body:TagCreate,db:Session=Depends(db_session),u=Depends(require('settings'))):
    if duplicate(db,body.scope,body.name):raise HTTPException(409,'Тег с таким названием уже существует')
    t=InternalTag(**body.model_dump(),name_key=body.name.casefold())
    db.add(t);commit(db);return tag_dict(t)

@router.put('/settings/{tid}')
def edit_tag(tid:int,body:TagSettings,db:Session=Depends(db_session),u=Depends(require('settings'))):
    t=get(db,InternalTag,tid)
    if duplicate(db,t.scope,body.name,tid):raise HTTPException(409,'Тег с таким названием уже существует')
    for k,v in body.model_dump().items():setattr(t,k,v)
    t.name_key=t.name.casefold()
    commit(db);return tag_dict(t)

@router.get('/catalog/{scope}')
def catalog(scope:Scope,db:Session=Depends(db_session),u=Depends(require('orders'))):
    return [tag_dict(t) for t in db.scalars(select(InternalTag).where(InternalTag.scope==scope,InternalTag.active.is_(True)).order_by(InternalTag.name_key))]

@router.get('/summary/{scope}')
def summary(scope:Scope,ids:str='',db:Session=Depends(db_session),u=Depends(require('orders'))):
    # Bounded batch, deliberately omit hidden names, notes and actor details.
    parts=ids.split(',') if ids else []
    if len(parts)>100 or any(not p.isascii() or not p.isdecimal() or len(p)>10 or not 0<int(p)<=2147483647 for p in parts):
        raise HTTPException(422,'Некорректный список карточек')
    result={i:[] for i in set(map(int,parts))}
    col=target_column(scope)
    if result:
        rows=db.execute(select(col,InternalTag).select_from(InternalTagAssignment).join(InternalTag,InternalTagAssignment.tag_id==InternalTag.id)
            .where(col.in_(result),InternalTag.scope==scope,InternalTag.active.is_(True),InternalTag.show_in_summary.is_(True))
            .order_by(InternalTag.name_key))
        for identifier,t in rows:
            result[identifier].append(dict(id=t.id,icon=t.icon,name=t.name))
    return result

@router.get('/{scope}/{identifier}')
def assigned(scope:Scope,identifier:int,db:Session=Depends(db_session),u=Depends(require('orders'))):
    target(db,scope,identifier)
    rows=db.execute(select(InternalTagAssignment,InternalTag,User.name)
        .join(InternalTag,InternalTag.id==InternalTagAssignment.tag_id)
        .outerjoin(User,User.id==InternalTagAssignment.actor_id)
        .where(target_column(scope)==identifier,InternalTag.scope==scope)
        .order_by(InternalTag.name_key))
    return [{**tag_dict(t),'assignment_id':a.id,'note':a.note,'actor_name':name,'created_at':a.created_at} for a,t,name in rows]

@router.post('/{scope}/{identifier}',status_code=201)
def assign(scope:Scope,identifier:int,body:Assign,db:Session=Depends(db_session),u=Depends(require('orders'))):
    target(db,scope,identifier)
    if body.new_tag:
        new=body.new_tag
        t=duplicate(db,scope,new.name)
        if t is None:
            t=InternalTag(scope=scope,**new.model_dump(),name_key=new.name.casefold(),active=True,show_in_summary=False)
            db.add(t)
            try:db.flush()
            except IntegrityError:
                db.rollback();raise HTTPException(409,'Тег уже создан другим сотрудником. Выберите его из списка.')
    else:t=get(db,InternalTag,body.tag_id)
    if t.scope!=scope or not t.active:raise HTTPException(422,'Тег недоступен для этой карточки')
    col=target_column(scope)
    if db.scalar(select(InternalTagAssignment.id).where(col==identifier,InternalTagAssignment.tag_id==t.id)):
        raise HTTPException(409,'Этот тег уже назначен')
    a=InternalTagAssignment(tag_id=t.id,actor_id=u.id,note=body.note.strip(),**{scope+'_id':identifier})
    db.add(a)
    event(db,u,'internal_tag.assigned','internal_tag_'+scope,identifier,{'tag_id':t.id,'name':t.name})
    commit(db);return {'id':a.id}

@router.delete('/{scope}/{identifier}/{assignment_id}')
def unassign(scope:Scope,identifier:int,assignment_id:int,db:Session=Depends(db_session),u=Depends(require('orders'))):
    target(db,scope,identifier)
    a=db.scalar(select(InternalTagAssignment).where(InternalTagAssignment.id==assignment_id,target_column(scope)==identifier))
    if not a:raise HTTPException(404,'Пометка не найдена')
    t=get(db,InternalTag,a.tag_id)
    event(db,u,'internal_tag.removed','internal_tag_'+scope,identifier,{'tag_id':t.id,'name':t.name})
    db.delete(a);commit(db);return {'ok':True}
