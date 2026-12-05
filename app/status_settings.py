"""Names are customizable; semantic states, payment and warranty logic stay stable."""
from fastapi import APIRouter,Depends,HTTPException
from typing import Literal
from pydantic import Field
from sqlalchemy import select,func
from sqlalchemy.orm import Session
from .db import db_session
from .domain import STATUSES,status_labels,org,event
from .models import Order
from .operations import lock_org
from .schemas import Strict
from .security import require
router=APIRouter()

class StatusVariant(Strict):
    key:str=Field(pattern=r'^[a-z0-9-]{1,36}={
 'received':'Техника принята, работа ещё не начата.',
 'diagnostics':'Выясняем причину неисправности и объём работ.',
 'approval':'Ожидаем решения клиента по стоимости или объёму ремонта.',
 'repair':'Выполняем согласованные работы.',
 'waiting_parts':'Ожидаем детали или материалы.',
 'outsource':'Оборудование передано стороннему исполнителю.',
 'ready':'Работа закончена, оборудование ещё не выдано.',
 'issued':'Оборудование выдано. Оплата учитывается отдельной отметкой.',
 'cancelled':'Ремонт не выполняется или отменён. Не подтверждает возврат техники.',
}
@router.get('/api/status-settings')
def read(db:Session=Depends(db_session),u=Depends(require('forms'))):
    counts=dict(db.execute(select(Order.status,func.count(Order.id)).group_by(Order.status)).all())
    labels=status_labels(db)
    return {'variants':status_variants(db),'items':[{'key':k,'label':labels[k],'default':v,'meaning':MEANINGS[k],'count':counts.get(k,0)} for k,v in STATUSES.items()]}
class Labels(Strict):
    labels:dict[str,str]=Field(max_length=9)
    variants:list[StatusVariant]|None=Field(default=None,max_length=40)
@router.put('/api/status-settings')
def write(body:Labels,db:Session=Depends(db_session),u=Depends(require('forms'))):
    if set(body.labels)!=set(STATUSES):raise HTTPException(422,'Укажите названия всех этапов')
    labels={k:v.strip() for k,v in body.labels.items()}
    if any(not v or len(v)>50 or any(ord(c)<32 for c in v) for v in labels.values()) or len({v.casefold() for v in labels.values()})!=len(labels):
        raise HTTPException(422,'Названия должны быть непустыми, уникальными и не длиннее 50 символов')
    o=lock_org(db);old=status_labels(db);previous=o.status_labels.get('_variants',[])
    variants=[v.model_dump() for v in body.variants] if body.variants is not None else previous
    if len({v['key'] for v in variants})!=len(variants) or len({v['label'].casefold() for v in variants if v['active']})!=sum(v['active'] for v in variants) or any(v['active'] and v['label'].casefold() in {x.casefold() for x in labels.values()} for v in variants):
        raise HTTPException(422,'Названия и идентификаторы дополнительных статусов должны быть уникальны')
    # Retain retired identities so existing orders can still display their status.
    retained={v['key'] for v in variants}
    variants.extend({**v,'active':False} for v in previous if v['key'] not in retained)
    if len(variants)>100:raise HTTPException(422,'Слишком много исторических статусов')
    o.status_labels={**{k:v for k,v in labels.items() if v!=STATUSES[k]},'_variants':variants}
    event(db,u,'status.labels_updated','organization',1,{'before':old,'after':labels,'variants_before':previous,'variants_after':variants});db.commit()
    return {'ok':True}
)
    label:str=Field(min_length=1,max_length=50)
    base:Literal['received','diagnostics','approval','repair','waiting_parts','outsource','ready','issued','cancelled']
    color:Literal['gray','blue','cyan','teal','green','orange','red','indigo','violet','yellow']='gray'
    active:bool=True

def status_variants(db):
    return org(db).status_labels.get('_variants',[])

def order_variant(db,o):
    saved=o.attributes.get('_status_variant')
    if not isinstance(saved,dict) or saved.get('base')!=o.status:return None
    current=next((v for v in status_variants(db) if v['key']==saved.get('key') and v['base']==o.status),None)
    return current or saved

MEANINGS={
 'received':'Техника принята, работа ещё не начата.',
 'diagnostics':'Выясняем причину неисправности и объём работ.',
 'approval':'Ожидаем решения клиента по стоимости или объёму ремонта.',
 'repair':'Выполняем согласованные работы.',
 'waiting_parts':'Ожидаем детали или материалы.',
 'outsource':'Оборудование передано стороннему исполнителю.',
 'ready':'Работа закончена, оборудование ещё не выдано.',
 'issued':'Оборудование выдано. Оплата учитывается отдельной отметкой.',
 'cancelled':'Ремонт не выполняется или отменён. Не подтверждает возврат техники.',
}
@router.get('/api/status-settings')
def read(db:Session=Depends(db_session),u=Depends(require('forms'))):
    counts=dict(db.execute(select(Order.status,func.count(Order.id)).group_by(Order.status)).all())
    labels=status_labels(db)
    return {'items':[{'key':k,'label':labels[k],'default':v,'meaning':MEANINGS[k],'count':counts.get(k,0)} for k,v in STATUSES.items()]}
class Labels(Strict):
    labels:dict[str,str]=Field(max_length=9)
@router.put('/api/status-settings')
def write(body:Labels,db:Session=Depends(db_session),u=Depends(require('forms'))):
    if set(body.labels)!=set(STATUSES):raise HTTPException(422,'Укажите названия всех этапов')
    labels={k:v.strip() for k,v in body.labels.items()}
    if any(not v or len(v)>50 or any(ord(c)<32 for c in v) for v in labels.values()) or len({v.casefold() for v in labels.values()})!=len(labels):
        raise HTTPException(422,'Названия должны быть непустыми, уникальными и не длиннее 50 символов')
    o=lock_org(db);old=status_labels(db);o.status_labels={k:v for k,v in labels.items() if v!=STATUSES[k]}
    event(db,u,'status.labels_updated','organization',1,{'before':old,'after':labels});db.commit()
    return {'ok':True}
