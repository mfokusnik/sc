"""Local, optional reference facts. No network requests, no repair/order mutation."""
import json
import re
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import Field, field_validator
from sqlalchemy import select, func, update
from sqlalchemy.orm import Session
from .db import db_session
from .domain import CATEGORIES, org, event, get
from .models import Organization, DeviceModel
from .schemas import Strict
from .security import current, require, can

router=APIRouter(prefix='/api/device-library')
SEED=Path(__file__).parent/'static'/'device-library.json'
def norm(value):
    return ''.join(c for c in unicodedata.normalize('NFKC',value).casefold() if c.isalnum())

def keys(name,aliases):
    return '|'+ '|'.join(sorted({norm(x) for x in [name,*aliases] if norm(x)}))+'|'

class ModelIn(Strict):
    category:str
    name:str=Field(min_length=2,max_length=240)
    aliases:list[str]=Field(default_factory=list,max_length=40)
    specs:dict[str,str]=Field(default_factory=dict,max_length=30)
    consumables:list[str]=Field(default_factory=list,max_length=30)
    source:str=Field(min_length=1,max_length=200)
    source_url:str=Field(default='',max_length=1000)
    active:bool=True

    @field_validator('category')
    @classmethod
    def category_valid(cls,v):
        if v not in CATEGORIES:raise ValueError('Неизвестная категория')
        return v

    @field_validator('name','source')
    @classmethod
    def text_valid(cls,v):
        v=v.strip()
        if not norm(v):raise ValueError('Пустое название или источник')
        return v

    @field_validator('aliases','consumables')
    @classmethod
    def items_valid(cls,v):
        if any(not norm(x) or len(x)>240 for x in v):raise ValueError('Некорректный идентификатор')
        return list(dict.fromkeys(x.strip() for x in v))

    @field_validator('specs')
    @classmethod
    def specs_valid(cls,v):
        if any(not k.strip() or len(k)>100 or len(x)>500 for k,x in v.items()):raise ValueError('Слишком длинная характеристика')
        return v

    @field_validator('source_url')
    @classmethod
    def url_valid(cls,v):
        if v:
            parsed=urlsplit(v)
            if parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.password:raise ValueError('Нужна публичная HTTPS-ссылка')
        return v

class SettingsIn(Strict):
    enabled:bool

class ImportIn(Strict):
    items:list[ModelIn]=Field(min_length=1,max_length=2000)

def record(row):
    return {k:getattr(row,k) for k in ('id','category','name','aliases','specs','consumables','source','source_url','active')}

def values(body):
    return {**body.model_dump(),'identity':norm(body.name),'exact_keys':keys(body.name,body.aliases),
            'search_text':' '.join([norm(body.name),*(norm(a) for a in body.aliases)])}

def locked(db):
    db.execute(update(Organization).where(Organization.id==1).values(id=Organization.id))

def add_missing(db,items):
    existing={(c,k) for c,k in db.execute(select(DeviceModel.category,DeviceModel.identity))}
    inserted=0
    for body in items:
        identity=(body.category,norm(body.name))
        if identity in existing:continue
        db.add(DeviceModel(**values(body)));existing.add(identity);inserted+=1
    return inserted

def find_models(db,category,q,exact=False,limit=8):
    key=norm(q)
    if not key or len(key)<2:return []
    query=select(DeviceModel).where(DeviceModel.active==True,DeviceModel.category==category)
    if exact:
        # Ignore explicit equipment type prefixes, not arbitrary words or digits.
        bare=re.sub(r'^(?:смартфон|телефон|ноутбук|принтер|мфу|картридж|планшет|компьютер)\s+', '',q.strip(),flags=re.I)
        from sqlalchemy import or_
        query=query.where(or_(*(DeviceModel.exact_keys.contains('|'+k+'|',autoescape=True) for k in {key,norm(bare)} if k)))
    else:query=query.where(DeviceModel.search_text.contains(key,autoescape=True))
    return list(db.scalars(query.order_by(DeviceModel.name,DeviceModel.id).limit(limit)))

def suggestions(db,category,q,rows):
    if not org(db).device_library_enabled or len(norm(q))<2:return rows
    seen={norm(x['value']) for x in rows}
    added=[{'value':r.name,'uses':0,'source':'library'} for r in find_models(db,category,q) if norm(r.name) not in seen]
    # Existing local history stays first, but reserve at least two slots for library matches.
    return (rows[:6]+added+rows[6:])[:8] if added else rows

@router.get('/settings')
def settings(db:Session=Depends(db_session),u=Depends(require('settings'))):
    return {'enabled':org(db).device_library_enabled,'count':db.scalar(select(func.count(DeviceModel.id)))}

@router.put('/settings')
def set_settings(body:SettingsIn,db:Session=Depends(db_session),u=Depends(require('settings'))):
    locked(db);o=org(db)
    if body.enabled and not db.scalar(select(func.count(DeviceModel.id))):
        add_missing(db,[ModelIn.model_validate(x) for x in json.loads(SEED.read_text(encoding='utf-8'))])
    o.device_library_enabled=body.enabled
    event(db,u,'device_library.settings','organization',o.id,{'enabled':body.enabled})
    db.commit();return settings(db,u)

@router.get('/lookup')
def lookup(category:str,q:str=Query(default='',max_length=240),db:Session=Depends(db_session),u=Depends(current)):
    if not (can(u,'orders') or can(u,'intake') or can(u,'buy')):raise HTTPException(403,'Недостаточно прав')
    if not org(db).device_library_enabled:return {'enabled':False,'items':[]}
    if category not in CATEGORIES:raise HTTPException(422,'Неизвестная категория')
    return {'enabled':True,'items':[record(r) for r in find_models(db,category,q,exact=True,limit=6)]}

@router.get('/models')
def list_models(q:str=Query(default='',max_length=240),offset:int=0,db:Session=Depends(db_session),u=Depends(require('settings'))):
    query=select(DeviceModel)
    if norm(q):query=query.where(DeviceModel.search_text.contains(norm(q),autoescape=True))
    total=db.scalar(select(func.count()).select_from(query.subquery()))
    return {'total':total,'items':[record(r) for r in db.scalars(query.order_by(DeviceModel.category,DeviceModel.name).offset(max(0,offset)).limit(50))]}

@router.post('/import')
def import_models(body:ImportIn,db:Session=Depends(db_session),u=Depends(require('settings'))):
    locked(db);n=add_missing(db,body.items)
    event(db,u,'device_library.import','organization',1,{'inserted':n})
    db.commit();return {'inserted':n,'skipped':len(body.items)-n}

@router.post('/models',status_code=201)
def create_model(body:ModelIn,db:Session=Depends(db_session),u=Depends(require('settings'))):
    locked(db)
    if not add_missing(db,[body]):raise HTTPException(409,'Модель уже существует')
    db.flush();row=db.scalar(select(DeviceModel).where(DeviceModel.category==body.category,DeviceModel.identity==norm(body.name)))
    event(db,u,'device_library.created','device_model',row.id);db.commit();return record(row)

@router.put('/models/{mid}')
def edit_model(mid:int,body:ModelIn,db:Session=Depends(db_session),u=Depends(require('settings'))):
    locked(db);row=get(db,DeviceModel,mid)
    if db.scalar(select(DeviceModel.id).where(DeviceModel.id!=mid,DeviceModel.category==body.category,DeviceModel.identity==norm(body.name))):raise HTTPException(409,'Модель уже существует')
    for k,v in values(body).items():setattr(row,k,v)
    event(db,u,'device_library.updated','device_model',mid);db.commit();return record(row)
