"""Operational queues, numbering and administration, not legal ownership."""
from datetime import date,timedelta
from typing import Literal
import re
from fastapi import APIRouter,Depends,HTTPException
from pydantic import Field,model_validator
from sqlalchemy import select,func,update,or_,insert
from sqlalchemy.orm import Session
from .db import db_session
from .models import Order,Organization,PriceItem,AuditEvent,now
from .domain import org,get,event,touch,check_version,business_date,CATEGORIES,STATUSES,category_labels
from .security import require,current,can
from .schemas import Strict,Version

router=APIRouter()
def lock_org(db):
    db.execute(update(Organization).where(Organization.id==1).values(next_sequence=Organization.next_sequence))
    return db.get(Organization,1,populate_existing=True)
def assign_number(db,o):
    settings=lock_org(db)
    if settings.order_series:
        o.series=settings.order_series;o.sequence=settings.next_sequence
        settings.next_sequence+=1
def archive_filters(scope,q):
    if scope=='all' or (scope=='auto' and q.strip()):return []
    if scope=='archived':return [Order.archived==True]
    return [Order.archived==False]
def queue_filters(db,queue):
    if not queue:return []
    if queue=='open':return [Order.status.not_in(('issued','cancelled'))]
    if queue=='stale':return [Order.status.in_(['received','diagnostics','repair']),Order.updated_at<=now()-timedelta(days=3)]
    if queue=='storage-missing':return [Order.storage_key=='',Order.status.not_in(['issued','cancelled'])]
    if queue.startswith('storage-'):return [Order.storage_key==queue.removeprefix('storage-')]
    if queue=='stored':return [Order.storage_key!='']
    if queue=='due':return [Order.callback_on<=date.fromisoformat(business_date(db)),Order.status.not_in(['issued','cancelled'])]
    if queue=='callbacks':return [Order.callback_on.is_not(None),Order.status.not_in(['issued','cancelled'])]
    if queue=='unclaimed':
        return [Order.status=='ready',or_(Order.ready_since.is_(None),Order.ready_since<=now()-timedelta(days=org(db).unclaimed_days))]
    for rule in org(db).review_rules:
        if queue=='rule-'+rule['key']:
            col=Order.ready_since if rule['basis']=='ready' else Order.created_at
            return [Order.status==rule['status'],col.is_not(None),col<=now()-timedelta(days=rule['days']),or_(Order.attributes['legacy_missing_intake'].as_boolean().is_(None),Order.attributes['legacy_missing_intake'].as_boolean()==False)]
    raise HTTPException(422,'Неизвестная очередь')
def queue_count(db,queue,scope='all'):
    return db.scalar(select(func.count(Order.id)).where(*archive_filters(scope,''),*queue_filters(db,queue)))
@router.get('/api/operations/queues')
def queues(scope:Literal['all','active','archived']='all',db:Session=Depends(db_session),u=Depends(require('orders'))):
    count=lambda key:queue_count(db,key,scope)
    settings=org(db)
    return {'callbacks':count('callbacks'),'due':count('due'),'stale':count('stale'),'stale_days':3,
        'unclaimed':count('unclaimed'),'unclaimed_days':settings.unclaimed_days,'rules':[dict(r,count=count('rule-'+r['key'])) for r in settings.review_rules]}
@router.get('/api/operations/settings')
def settings_get(db:Session=Depends(db_session),u=Depends(require('settings'))):
    o=org(db)
    return {'series':o.order_series,'next_sequence':o.next_sequence,'callback_days':o.callback_days,'unclaimed_days':o.unclaimed_days,
        'review_rules':o.review_rules,'active':db.scalar(select(func.count(Order.id)).where(Order.archived==False)),
        'open':db.scalar(select(func.count(Order.id)).where(Order.archived==False,Order.status.not_in(['issued','cancelled'])))}
class ReviewRule(Strict):
    key:str=Field(pattern=r'^[a-z0-9-]{1,36}$')
    title:str=Field(min_length=1,max_length=100)
    status:str
    basis:Literal['ready','intake']='intake'
    days:int=Field(ge=1,le=3650)
    note:str=Field(default='',max_length=1000)
    @model_validator(mode='after')
    def valid(self):
        if self.status not in STATUSES or self.basis=='ready' and self.status!='ready':raise ValueError('Некорректный статус правила')
        return self
class WorkflowIn(Strict):
    review_rules:list[ReviewRule]=Field(default_factory=list,max_length=20)
    callback_days:int=Field(ge=1,le=90)
    unclaimed_days:int=Field(ge=1,le=3650)
@router.put('/api/operations/settings')
def settings_put(body:WorkflowIn,db:Session=Depends(db_session),u=Depends(require('settings'))):
    o=lock_org(db);o.callback_days=body.callback_days;o.unclaimed_days=body.unclaimed_days
    if len({r.key for r in body.review_rules})!=len(body.review_rules):raise HTTPException(422,'Повтор идентификатора правила')
    o.review_rules=[r.model_dump() for r in body.review_rules]
    event(db,u,'workflow.settings','organization',1,body.model_dump());db.commit();return {'ok':True}
class Rollover(Strict):
    series:str=Field(min_length=1,max_length=24)
    keep_open:bool=True
    confirm:bool
@router.post('/api/operations/rollover')
def rollover(body:Rollover,db:Session=Depends(db_session),u=Depends(require('settings'))):
    label=body.series.strip().upper()
    if not body.confirm or not re.fullmatch(r'[A-Z0-9]{1,24}',label):raise HTTPException(422,'Подтвердите операцию и укажите уникальную серию (латиница, цифры)')
    o=lock_org(db)
    if label==o.order_series or db.scalar(select(Order.id).where(Order.series==label).limit(1)):
        raise HTTPException(409,'Серия уже использовалась')
    conditions=[Order.archived==False]
    if body.keep_open:conditions.append(Order.status.in_(['issued','cancelled']))
    ids=db.execute(update(Order).where(*conditions).values(archived=True,version=Order.version+1).returning(Order.id)).scalars().all()
    n=len(ids)
    reason='Начата новая серия '+label
    for offset in range(0,n,500):
        db.execute(insert(AuditEvent),[{'user_id':u.id,'kind':'order.archived','entity':'order','entity_id':oid,'detail':{'reason':reason,'actor_name':u.name,'series':label}} for oid in ids[offset:offset+500]])
    old=o.order_series;o.order_series=label;o.next_sequence=1
    event(db,u,'orders.rollover','organization',1,{'previous':old,'series':label,'archived':n,'keep_open':body.keep_open})
    db.commit();return {'archived':n,'series':label,'next_sequence':1}
class ArchiveIn(Version):
    archived:bool
    reason:str=Field(min_length=1,max_length=1000)
@router.patch('/api/orders/{oid}/archive')
def archive(oid:int,body:ArchiveIn,db:Session=Depends(db_session),u=Depends(require('archive'))):
    o=get(db,Order,oid);check_version(o,body.version)
    if o.archived!=body.archived:
        o.archived=body.archived;touch(o);event(db,u,'order.archived' if body.archived else 'order.restored','order',oid,{'reason':body.reason,'actor_name':u.name});db.commit()
    return {'ok':True}
class ContactIn(Version):
    result:Literal['no_answer','contacted','retry','clear']
    note:str=Field(default='',max_length=2000)
    callback_on:date|None=None
@router.post('/api/orders/{oid}/contact')
def contact(oid:int,body:ContactIn,db:Session=Depends(db_session),u=Depends(require('orders'))):
    o=get(db,Order,oid);check_version(o,body.version)
    today=date.fromisoformat(business_date(db))
    if o.status in ('issued','cancelled') and body.result not in ('contacted','clear'):raise HTTPException(422,'Заявка закрыта')
    if body.callback_on and body.callback_on<today:raise HTTPException(422,'Укажите сегодняшнюю или будущую дату')
    o.callback_on=None if body.result=='clear' else body.callback_on or (today+timedelta(days=org(db).callback_days) if body.result in ('no_answer','retry') else None)
    event(db,u,'contact.'+body.result,'order',oid,{'note':body.note,'callback_on':o.callback_on.isoformat() if o.callback_on else None})
    touch(o);db.commit();return {'ok':True}
class WageRule(Strict):
    mode:Literal['inherit','percent','fixed','none']='inherit'
    value:int=Field(default=0,ge=0,le=100000000)
    @model_validator(mode='after')
    def valid(self):
        if self.mode=='percent' and self.value>100:raise ValueError('Процент от 0 до 100')
        if self.mode in ('none','inherit') and self.value:raise ValueError('Для этого режима сумма не нужна')
        return self
class WagePolicy(Strict):
    trigger:Literal['paid_issued','paid','completed']|None=None
    default_percent:int|None=Field(default=None,ge=0,le=100)
    refill_fixed:int|None=Field(default=None,ge=0,le=100000000)
    rules:dict[str,WageRule]=Field(default_factory=dict,max_length=100)
@router.get('/api/wage-policy')
def wage_get(db:Session=Depends(db_session),u=Depends(require('wages'))):
    o=org(db)
    return {'rules':o.wage_rules,'trigger':o.wage_trigger,'default_percent':o.wage_default_percent,'refill_fixed':o.wage_refill_fixed}
@router.put('/api/wage-policy')
def wage_put(body:WagePolicy,db:Session=Depends(db_session),u=Depends(require('wages'))):
    if set(body.rules)-set(category_labels(db)):raise HTTPException(422,'Неизвестная категория')
    o=lock_org(db)
    before={'rules':o.wage_rules,'trigger':o.wage_trigger,'default_percent':o.wage_default_percent,'refill_fixed':o.wage_refill_fixed}
    o.wage_rules={k:v.model_dump() for k,v in body.rules.items()}
    if body.trigger is not None:o.wage_trigger=body.trigger
    if 'default_percent' in body.model_fields_set:o.wage_default_percent=body.default_percent
    if 'refill_fixed' in body.model_fields_set:o.wage_refill_fixed=body.refill_fixed
    after={'rules':o.wage_rules,'trigger':o.wage_trigger,'default_percent':o.wage_default_percent,'refill_fixed':o.wage_refill_fixed}
    event(db,u,'wage.policy','wage',0,{'before':before,'after':after});db.commit();return after
