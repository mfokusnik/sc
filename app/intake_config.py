"""Server-validated intake fields, diagnostic terms and physical storage."""
from typing import Literal
from fastapi import APIRouter,Depends,HTTPException
from pydantic import Field,model_validator
from sqlalchemy import select,func
from sqlalchemy.orm import Session
from .db import db_session
from .models import Order,OrderLine,PriceItem,User,Organization,now
from .domain import CATEGORIES,org,get,event,touch,check_version,lines
from .security import require
from .schemas import Strict,Version
from .operations import lock_org
from .intake_suggestions import phrases_for,DEFAULTS

router=APIRouter()
class ExtraField(Strict):
    key:str=Field(pattern=r'^[a-z0-9-]{1,36}$')
    label:str=Field(min_length=1,max_length=100)
    required:bool=False
    options:list[str]=Field(default_factory=list,max_length=30)
    @model_validator(mode='after')
    def valid(self):
        if any(not x or len(x)>100 for x in self.options) or len(set(self.options))!=len(self.options):
            raise ValueError('Варианты должны быть уникальными и непустыми')
        return self
class CategoryPolicy(Strict):
    diagnosis_price_id:int|None=Field(default=None,ge=1)
    diagnosis_conditional:bool=True
    fields:list[ExtraField]=Field(default_factory=list,max_length=12)
    quick_phrases:dict[Literal['issue','kit','condition'],list[str]]=Field(default_factory=dict,max_length=3)
    @model_validator(mode='after')
    def quick_valid(self):
        for items in self.quick_phrases.values():
            if len(items)>20 or any(not x.strip() or len(x)>120 for x in items) or len({x.casefold().strip() for x in items})!=len(items):
                raise ValueError('До 20 неповторяющихся фраз по 120 символов')
        return self
    @model_validator(mode='after')
    def unique(self):
        if len({f.key for f in self.fields})!=len(self.fields):raise ValueError('Повтор поля')
        return self
class Location(Strict):
    key:str=Field(pattern=r'^[a-z0-9-]{1,36}$')
    label:str=Field(min_length=1,max_length=120)
    active:bool=True
class IntakePolicy(Strict):
    categories:dict[str,CategoryPolicy]=Field(default_factory=dict,max_length=7)
    locations:list[Location]=Field(default_factory=list,max_length=150)
def public_policy(db):
    o=org(db);result={}
    for k in CATEGORIES:
        rule=o.intake_policy.get(k,{})
        p=db.get(PriceItem,rule.get('diagnosis_price_id')) if rule.get('diagnosis_price_id') else None
        if p and (not p.active or p.category!=k or p.line_kind!='labor'):p=None
        result[k]={'fields':rule.get('fields',[]),'quick_phrases':phrases_for(k,rule),'diagnosis_fee':p.price if p else o.diagnosis_fee,
                   'diagnosis_conditional':rule.get('diagnosis_conditional',True),
                   'diagnosis_price_id':p.id if p else None,'diagnosis_title':p.title if p else ''}
    return result
def location_label(db,key):
    if not key:return ''
    return next((r['label'] for r in org(db).storage_locations if r['key']==key),key)
def validate_location(db,key):
    if key and not any(r['key']==key and r['active'] for r in org(db).storage_locations):
        raise HTTPException(422,'Место хранения недоступно')
def extra_details(policy,values):
    fields=policy.get('fields',[])
    if set(values)-{f['key'] for f in fields}:raise HTTPException(422,'Настройки приёмки изменились. Обновите форму.')
    result=[]
    for f in fields:
        v=values.get(f['key'],'').strip()
        if f['required'] and not v:raise HTTPException(422,'Заполните поле: '+f['label'])
        if v and f['options'] and v not in f['options']:raise HTTPException(422,'Выберите значение: '+f['label'])
        if v:result.append({'key':f['key'],'label':f['label'],'value':v})
    return result
@router.get('/api/intake-settings')
def settings_get(db:Session=Depends(db_session),u=Depends(require('settings'))):
    o=org(db)
    return {'categories':o.intake_policy,'locations':o.storage_locations,'phrase_defaults':{k:phrases_for(k,{}) for k in CATEGORIES}}
@router.put('/api/intake-settings')
def settings_put(body:IntakePolicy,db:Session=Depends(db_session),u=Depends(require('settings'))):
    if set(body.categories)-set(CATEGORIES):raise HTTPException(422,'Неизвестная категория')
    if len({x.key for x in body.locations})!=len(body.locations) or len({x.label.casefold() for x in body.locations})!=len(body.locations):
        raise HTTPException(422,'Места хранения должны быть уникальными')
    o=lock_org(db)
    # Retain stable location identity; deactivate rather than erase existing references.
    if set(x['key'] for x in o.storage_locations)-{x.key for x in body.locations}:
        raise HTTPException(422,'Отключите старое место вместо удаления')
    for k,r in body.categories.items():
        if r.diagnosis_price_id:
            p=get(db,PriceItem,r.diagnosis_price_id)
            if not p.active or p.category!=k or p.line_kind!='labor':raise HTTPException(422,'Выберите активную работу той же категории')
    o.intake_policy={k:v.model_dump() for k,v in body.categories.items()}
    o.storage_locations=[x.model_dump() for x in body.locations]
    event(db,u,'intake.settings','organization',1);db.commit()
    return {'ok':True}
class MoveIn(Version):
    storage_key:str=Field(default='',max_length=36)
@router.patch('/api/orders/{oid}/storage')
def move(oid:int,body:MoveIn,db:Session=Depends(db_session),u=Depends(require('orders'))):
    o=get(db,Order,oid);check_version(o,body.version)
    if o.storage_key!=body.storage_key:
        validate_location(db,body.storage_key)
        if o.status=='issued' and body.storage_key:raise HTTPException(422,'Техника уже выдана')
        previous=location_label(db,o.storage_key);o.storage_key=body.storage_key
        touch(o);event(db,u,'storage.moved','order',oid,{'from':previous,'to':location_label(db,o.storage_key)})
        db.commit()
    return {'ok':True}
@router.get('/api/storage')
def storage(db:Session=Depends(db_session),u=Depends(require('orders'))):
    counts=dict(db.execute(select(Order.storage_key,func.count(Order.id)).where(Order.storage_key!='').group_by(Order.storage_key)).all())
    return [{'key':x['key'],'label':x['label'],'active':x['active'],'count':counts.get(x['key'],0)} for x in org(db).storage_locations]
@router.post('/api/orders/{oid}/diagnosis-line',status_code=201)
def diagnosis_line(oid:int,body:Version,db:Session=Depends(db_session),u=Depends(require('orders'))):
    o=get(db,Order,oid);check_version(o,body.version)
    if o.status in ('issued','cancelled') or o.paid_at:raise HTTPException(422,'Смета закрыта')
    if o.diagnosis_fee<=0:raise HTTPException(422,'Диагностика бесплатна')
    if any(x.is_diagnosis or (o.diagnosis_price_id and x.price_item_id==o.diagnosis_price_id) for x in lines(db,oid)):
        raise HTTPException(409,'Диагностика уже в смете')
    p=db.get(PriceItem,o.diagnosis_price_id) if o.diagnosis_price_id else None
    db.add(OrderLine(order_id=oid,price_item_id=p.id if p else None,title=o.diagnosis_title or 'Диагностика',
        qty=1,unit_price=o.diagnosis_fee,unit_cost=p.cost if p else 0,line_kind='labor',is_diagnosis=True))
    touch(o);event(db,u,'diagnosis.charged','order',oid,{'amount':o.diagnosis_fee});db.commit()
    from .presentation import order_dict
    return order_dict(db,o,u,True)

def release_storage(db,u,o):
    if o.storage_key:
        event(db,u,'storage.released','order',o.id,{'from':location_label(db,o.storage_key)})
        o.storage_key=''
