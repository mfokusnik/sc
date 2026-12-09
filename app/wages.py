"""Internal piecework balance. Money in integer kopecks; no banking or payroll tax."""
from datetime import date,datetime,time,timedelta,timezone
from collections import defaultdict
from typing import Literal
from uuid import UUID
from zoneinfo import ZoneInfo
from fastapi import APIRouter,Depends,HTTPException
from pydantic import Field
from sqlalchemy import select,func,update,or_
from sqlalchemy.orm import Session
from .db import db_session
from .models import User,Order,OrderLine,WageEntry,WageRequest,StaffNotification,PartRequest,RetailSale,PriceItem,now
from .schemas import Strict,Version
from .domain import get,check_version,lines,event,org,touch,business_date
from .security import current,require,can
from .presentation import fields
from .order_payments import cash_events

router=APIRouter()

def lock_user(db,uid):
    # Serialize accruals, payouts and rate edits for the same employee.
    db.execute(update(User).where(User.id==uid).values(commission_percent=User.commission_percent))
    return db.get(User,uid,populate_existing=True)

def balance(db,uid):
    return int(db.scalar(select(func.coalesce(func.sum(WageEntry.amount),0)).where(WageEntry.user_id==uid)) or 0)

def active_accruals(db,oid):
    reversed_ids=select(WageEntry.reverses_id).where(WageEntry.reverses_id.is_not(None))
    return list(db.scalars(select(WageEntry).where(WageEntry.order_id==oid,WageEntry.kind=='accrual',WageEntry.id.not_in(reversed_ids)).order_by(WageEntry.id)))

def active_accrual(db,oid):
    rows=active_accruals(db,oid)
    return rows[-1] if rows else None

def has_accrual(db,oid):
    return db.scalar(select(WageEntry.id).where(WageEntry.order_id==oid,WageEntry.kind=='accrual').limit(1)) is not None

def freeze_performers(db,o):
    if o.assignee_id is not None:
        for x in lines(db,o.id):
            if x.line_kind=='labor' and x.performed_by_id is None:x.performed_by_id=o.assignee_id

def accrue_on_close(db,actor,o):
    if o.status not in ('ready','issued') or o.attributes.get('legacy_no_accrual'):return
    settings=org(db)
    if not o.wage_trigger:o.wage_trigger=settings.wage_trigger
    trigger=o.wage_trigger
    if o.status=='issued':freeze_performers(db,o)
    if trigger=='paid_issued' and (o.status!='issued' or not o.paid_at):return
    if trigger=='paid' and not o.paid_at:return
    if active_accruals(db,o.id):return
    # Restore each employee's original award after reversing payment.
    previous={}
    for e in db.scalars(select(WageEntry).where(WageEntry.order_id==o.id,WageEntry.kind=='accrual').order_by(WageEntry.id)):
        previous[e.user_id]=e
    work=lines(db,o.id)
    groups=defaultdict(list)
    for x in work:
        if x.line_kind!='labor':continue
        uid=x.performed_by_id or o.assignee_id
        if uid is None and x.qty*x.unit_price-x.discount>0 and not previous:return
        if uid is not None:groups[uid].append(x)
    employees={uid:lock_user(db,uid) for uid in sorted(previous or groups)}
    if active_accruals(db,o.id):return
    if previous:
        for uid,e in previous.items():
            db.add(WageEntry(user_id=uid,actor_id=actor.id,order_id=o.id,kind='accrual',amount=e.amount,basis=e.basis,percent=e.percent,breakdown=e.breakdown,trigger=e.trigger or 'paid_issued',note='Восстановление первоначального начисления'))
            event(db,actor,'wage.accrued','wage',uid,{'order_id':o.id})
        return
    policy=settings.wage_rules.get(o.category,{})
    awarded=False
    for uid,work in groups.items():
        employee=employees[uid]
        if not employee:continue
        basis=0;amount=0;breakdown=[];rates=set()
        for x in work:
            net=x.qty*x.unit_price-x.discount
            p=db.get(PriceItem,x.price_item_id) if x.price_item_id else None
            if p and p.wage_mode!='inherit':mode,value=p.wage_mode,p.wage_value
            elif o.category=='cartridge' and (p.title if p else x.title).casefold().startswith('заправка') and settings.wage_refill_fixed is not None:
                mode,value='fixed',settings.wage_refill_fixed
            else:mode,value=policy.get('mode','inherit'),policy.get('value',0)
            if mode=='inherit':mode,value='percent',employee.commission_percent if employee.commission_percent is not None else settings.wage_default_percent
            if value is None or mode=='none' or net<=0:continue
            accrued=(net*value+50)//100 if mode=='percent' else x.qty*value
            basis+=net;amount+=accrued;rates.add((mode,value))
            breakdown.append({'line_id':x.id,'title':x.title,'qty':x.qty,'basis':net,'mode':mode,'value':value,'amount':accrued})
        if not breakdown:continue
        rate=next(iter(rates))[1] if len(rates)==1 and next(iter(rates))[0]=='percent' else None
        if rate is not None:
            amount=(basis*rate+50)//100
            breakdown[-1]['amount']+=amount-sum(r['amount'] for r in breakdown)
        db.add(WageEntry(user_id=uid,actor_id=actor.id,order_id=o.id,kind='accrual',amount=amount,basis=basis,percent=rate,breakdown=breakdown,trigger=trigger))
        event(db,actor,'wage.accrued','wage',uid,{'order_id':o.id})
        awarded=True
    if awarded:freeze_performers(db,o)

def reverse_accrual(db,actor,o):
    rows=[a for a in active_accruals(db,o.id) if (a.trigger or 'paid_issued')!='completed']
    for uid in sorted({a.user_id for a in rows}):lock_user(db,uid)
    for a in active_accruals(db,o.id):
        if (a.trigger or 'paid_issued')=='completed':continue
        db.add(WageEntry(user_id=a.user_id,actor_id=actor.id,order_id=o.id,kind='reversal',amount=-a.amount,basis=a.basis,percent=a.percent,breakdown=a.breakdown,trigger=a.trigger or 'paid_issued',reverses_id=a.id,note='Исправление отметки оплаты'))
        event(db,actor,'wage.reversed','wage',a.user_id,{'order_id':o.id})

def entry_dict(e):
    return fields(e,'id','user_id','order_id','kind','amount','basis','percent','note','created_at','reverses_id','breakdown','trigger','wage_request_id')
def request_dict(r):
    return {**fields(r,'id','user_id','amount','note','state','created_at','decided_at','decided_by','entry_id','approved_amount','approved_at','approved_by','decision_note','paid_amount','closed_note'),
            'remaining':max(0,(r.approved_amount or 0)-r.paid_amount) if r.state=='approved' else 0}

def notify_wage(db,actor,req,kind,message,recipients):
    # Self notifications are intentional: a manager can also request their own pay.
    for uid in set(recipients):
        db.add(StaffNotification(recipient_id=uid,actor_id=actor.id,wage_request_id=req.id,kind=kind,message=message))
def account(db,u):
    counts=dict(db.execute(select(Order.status,func.count(Order.id)).where(Order.assignee_id==u.id).group_by(Order.status)).all())
    accepted=db.scalar(select(func.count(Order.id)).where(Order.created_by==u.id))
    return {**fields(u,'id','name','active','commission_percent'),'default_percent':org(db).wage_default_percent,'effective_percent':u.commission_percent if u.commission_percent is not None else org(db).wage_default_percent,'balance':balance(db,u.id),'can_set_rate':'engineer' in u.roles,'assigned':counts,'accepted':accepted}

@router.get('/api/wages/mine/balance')
def mine_balance(db:Session=Depends(db_session),u=Depends(require('own_wages'))):
    return {'balance':balance(db,u.id)}

@router.get('/api/wages/mine')
def mine(offset:int=0,db:Session=Depends(db_session),u=Depends(require('own_wages'))):
    return detail(db,u,offset)
def detail(db,employee,offset):
    entries=list(db.scalars(select(WageEntry).where(WageEntry.user_id==employee.id).order_by(WageEntry.id.desc()).offset(max(0,offset)).limit(50)))
    requests=db.scalars(select(WageRequest).where(WageRequest.user_id==employee.id).order_by(WageRequest.id.desc()).limit(50))
    return {'account':account(db,employee),'entries':[entry_dict(e) for e in entries],
            'total':db.scalar(select(func.count(WageEntry.id)).where(WageEntry.user_id==employee.id)),
            'requests':[request_dict(r) for r in requests]}

@router.get('/api/wages')
def staff(db:Session=Depends(db_session),u=Depends(require('wages'))):
    employees=[e for e in db.scalars(select(User).order_by(User.name)) if e.active or 'engineer' in e.roles or e.commission_percent is not None or db.scalar(select(WageEntry.id).where(WageEntry.user_id==e.id).limit(1)) or db.scalar(select(WageRequest.id).where(WageRequest.user_id==e.id,WageRequest.state.in_(['pending','approved'])).limit(1))]
    return {'accounts':[account(db,e) for e in employees],
        'requests':[request_dict(r) for r in db.scalars(select(WageRequest).where(WageRequest.state.in_(['pending','approved'])).order_by(WageRequest.id))]}

@router.get('/api/wages/staff/{uid}')
def staff_detail(uid:int,offset:int=0,db:Session=Depends(db_session),u=Depends(require('wages'))):
    return detail(db,get(db,User,uid),offset)

class RateIn(Strict):
    percent:int|None=Field(ge=0,le=100)

@router.put('/api/wages/staff/{uid}/rate')
def rate(uid:int,body:RateIn,db:Session=Depends(db_session),u=Depends(require('wages'))):
    e=get(db,User,uid);e=lock_user(db,uid)
    if 'engineer' not in e.roles:raise HTTPException(422,'Ставка назначается инженеру')
    before=e.commission_percent;e.commission_percent=body.percent
    event(db,u,'wage.rate_changed','wage',uid,{'before':before,'after':body.percent});db.commit()
    return account(db,e)

class RequestIn(Strict):
    amount:int=Field(gt=0,le=100000000)
    note:str=Field(default='',max_length=1000)

@router.post('/api/wages/requests',status_code=201)
def request_money(body:RequestIn,db:Session=Depends(db_session),u=Depends(require('own_wages'))):
    lock_user(db,u.id)
    existing=db.scalar(select(WageRequest).where(WageRequest.user_id==u.id,WageRequest.state.in_(['pending','approved'])).limit(1))
    if existing:raise HTTPException(409,'Уже есть запрос на выплату')
    r=WageRequest(user_id=u.id,amount=body.amount,note=body.note)
    db.add(r);db.flush()
    recipients=[e.id for e in db.scalars(select(User).where(User.active==True)) if can(e,'wages')]
    notify_wage(db,u,r,'wage_requested','Новый запрос на выплату / аванс',recipients)
    event(db,u,'wage.requested','wage',u.id,{'request_id':r.id});db.commit();return request_dict(r)

class DecisionIn(RequestIn):
    pass

@router.post('/api/wages/requests/{rid}/approve')
def approve(rid:int,body:DecisionIn,db:Session=Depends(db_session),u=Depends(require('wages'))):
    r=get(db,WageRequest,rid);lock_user(db,r.user_id);db.refresh(r)
    if r.state!='pending':raise HTTPException(409,'Запрос уже рассмотрен')
    if body.amount!=r.amount and not body.note.strip():raise HTTPException(422,'Объясните изменение суммы')
    r.state='approved';r.approved_amount=body.amount;r.approved_by=u.id;r.approved_at=now();r.decision_note=body.note
    notify_wage(db,u,r,'wage_approved','Ваш запрос на выплату согласован',[r.user_id])
    event(db,u,'wage.request_approved','wage',r.user_id,{'request_id':r.id,'amount':body.amount,'self_approval':r.user_id==u.id})
    db.commit();return request_dict(r)

class PayoutIn(RequestIn):
    request_key:UUID
    request_id:int|None=Field(default=None,ge=1)

@router.post('/api/wages/staff/{uid}/payout',status_code=201)
def payout(uid:int,body:PayoutIn,db:Session=Depends(db_session),u=Depends(require('wages'))):
    get(db,User,uid);lock_user(db,uid)
    old=db.scalar(select(WageEntry).where(WageEntry.request_key==str(body.request_key)))
    if old:
        if old.user_id!=uid or old.amount!=-body.amount or old.kind!='payout' or old.wage_request_id!=body.request_id:raise HTTPException(409,'Операция уже выполнена')
        return entry_dict(old)
    req=get(db,WageRequest,body.request_id) if body.request_id else None
    if req:
        db.refresh(req)
        if req.user_id!=uid or req.state!='approved':raise HTTPException(409,'Сначала согласуйте запрос на выплату')
        if body.amount>req.approved_amount-req.paid_amount:raise HTTPException(422,'Сумма превышает согласованный остаток')
    # Real cash disbursement may exceed accrued wages; negative balance is an advance.
    before=balance(db,uid)
    e=WageEntry(user_id=uid,actor_id=u.id,kind='payout',amount=-body.amount,note=body.note,request_key=str(body.request_key),wage_request_id=body.request_id)
    db.add(e);db.flush()
    if req:
        req.paid_amount+=body.amount;req.entry_id=e.id
        if req.paid_amount==req.approved_amount: req.state='paid';req.decided_at=now();req.decided_by=u.id
        notify_wage(db,u,req,'wage_paid' if req.state=='paid' else 'wage_partial','Выплата по вашему запросу проведена' if req.state=='paid' else 'По вашему запросу проведена частичная выплата',[uid])
    event(db,u,'wage.paid','wage',uid,{'entry_id':e.id,'amount':body.amount,'balance_before':before,'balance_after':before-body.amount,'request_id':body.request_id});db.commit();return entry_dict(e)

class CloseRequestIn(Strict):
    note:str=Field(min_length=1,max_length=1000)

@router.post('/api/wages/requests/{rid}/dismiss')
def dismiss(rid:int,body:CloseRequestIn,db:Session=Depends(db_session),u=Depends(require('wages'))):
    r=get(db,WageRequest,rid);lock_user(db,r.user_id);db.refresh(r)
    if r.state not in ('pending','approved'):raise HTTPException(409,'Запрос уже обработан')
    if not body.note.strip():raise HTTPException(422,'Укажите причину закрытия')
    r.state='partial' if r.paid_amount else 'dismissed';r.decided_at=now();r.decided_by=u.id;r.closed_note=body.note
    notify_wage(db,u,r,'wage_dismissed','Остаток запроса закрыт' if r.paid_amount else 'Ваш запрос на выплату закрыт без выплаты',[r.user_id])
    event(db,u,'wage.request_dismissed','wage',r.user_id,{'request_id':rid,'note':body.note});db.commit();return request_dict(r)

class AdjustmentIn(Strict):
    amount:int=Field(ge=-100000000,le=100000000)
    note:str=Field(min_length=1,max_length=1000)
    request_key:UUID

@router.post('/api/wages/staff/{uid}/adjust',status_code=201)
def adjust(uid:int,body:AdjustmentIn,db:Session=Depends(db_session),u=Depends(require('wages'))):
    get(db,User,uid);lock_user(db,uid)
    old=db.scalar(select(WageEntry).where(WageEntry.request_key==str(body.request_key)))
    if old:
        if old.user_id!=uid or old.amount!=body.amount or old.kind!='adjustment':raise HTTPException(409,'Операция уже выполнена')
        return entry_dict(old)
    if body.amount==0:raise HTTPException(422,'Укажите ненулевую корректировку')
    e=WageEntry(user_id=uid,actor_id=u.id,kind='adjustment',amount=body.amount,note=body.note,request_key=str(body.request_key))
    db.add(e);db.flush();event(db,u,'wage.adjusted','wage',uid,{'entry_id':e.id});db.commit();return entry_dict(e)

class OutsourceIn(Version):
    vendor:str=Field(default='',max_length=240)
    note:str=Field(default='',max_length=4000)
    cost:int|None=Field(default=None,ge=0,le=100000000)
    paid:bool=False

@router.patch('/api/orders/{oid}/outsource')
def outsource(oid:int,body:OutsourceIn,db:Session=Depends(db_session),u=Depends(require('orders'))):
    o=get(db,Order,oid);check_version(o,body.version)
    if body.paid and body.cost is None:raise HTTPException(422,'Укажите фактическую стоимость')
    o.outsource_vendor=body.vendor;o.outsource_note=body.note;o.outsource_cost=body.cost
    o.outsource_paid_at=(o.outsource_paid_at or now()) if body.paid else None
    touch(o);event(db,u,'outsource.updated','order',oid,{'vendor':body.vendor,'paid':body.paid});db.commit()
    return fields(o,'id','version','outsource_vendor','outsource_note','outsource_cost','outsource_paid_at')

@router.get('/api/daily-report')
def daily_report(start:date|None=None,end:date|None=None,db:Session=Depends(db_session),u=Depends(require('reports'))):
    tz=ZoneInfo(org(db).timezone);today=date.fromisoformat(business_date(db));end=end or today;start=start or end-timedelta(days=13)
    if not start<=end<=today or (end-start).days>365:raise HTTPException(422,'Выберите период до 366 дней')
    lo=datetime.combine(start,time.min,tzinfo=tz).astimezone(timezone.utc).replace(tzinfo=None)
    hi=datetime.combine(end+timedelta(days=1),time.min,tzinfo=tz).astimezone(timezone.utc).replace(tzinfo=None)
    day=lambda dt:dt.replace(tzinfo=timezone.utc).astimezone(tz).date().isoformat()
    rows={}
    d=start
    while d<=end:
        rows[d.isoformat()]={'date':d.isoformat(),'repair':0,'sales':0,'parts':0,'outsource':0,'accrued':0,'payouts':0,'repair_count':0,'sale_count':0,'missing_parts':0}
        d+=timedelta(days=1)
    def within(col):return (col>=lo,col<hi)
    for o,at,amount,kind in cash_events(db,lo,hi):
        row=rows[day(at)];row['repair']+=amount;row['repair_count']+=int(amount>0)
    for s in db.scalars(select(RetailSale).where(RetailSale.sold_on.between(start,end))):
        row=rows[s.sold_on.isoformat()];row['sales']+=s.quantity*s.unit_price;row['sale_count']+=1
    for p in db.scalars(select(PartRequest).where(PartRequest.payment=='paid',*within(PartRequest.paid_at))):
        row=rows[day(p.paid_at)]
        if p.actual is None:row['missing_parts']+=1
        else:row['parts']+=p.actual
    for o in db.scalars(select(Order).where(*within(Order.outsource_paid_at))):
        rows[day(o.outsource_paid_at)]['outsource']+=o.outsource_cost or 0
    for e in db.scalars(select(WageEntry).where(*within(WageEntry.created_at),WageEntry.kind.in_(['accrual','reversal','payout','salary','bonus']))):
        row=rows[day(e.created_at)]
        if e.kind=='payout':row['payouts']-=e.amount
        else:row['accrued']+=e.amount
    for row in rows.values():row['difference']=row['repair']+row['sales']-row['parts']-row['outsource']-row['payouts']
    unknown=db.scalar(select(func.count(PartRequest.id)).where(PartRequest.payment=='paid',PartRequest.paid_at.is_(None)))
    return {'start':start,'end':end,'rows':list(reversed(list(rows.values()))),'unknown_payment_dates':unknown}

@router.get('/api/daily-report/{day}')
def daily_detail(day:date,db:Session=Depends(db_session),u=Depends(require('reports'))):
    tz=ZoneInfo(org(db).timezone)
    lo=datetime.combine(day,time.min,tzinfo=tz).astimezone(timezone.utc).replace(tzinfo=None)
    hi=datetime.combine(day+timedelta(days=1),time.min,tzinfo=tz).astimezone(timezone.utc).replace(tzinfo=None)
    def within(c):return (c>=lo,c<hi)
    rows=[]
    for o,at,amount,kind in cash_events(db,lo,hi):
        rows.append({'kind':{'receipt':'Оплата ремонта','refund':'Возврат клиенту','correction':'Исправление оплаты'}[kind],'label':o.device,'order_id':o.id,'amount':amount})
    for s in db.scalars(select(RetailSale).where(RetailSale.sold_on==day)):
        rows.append({'kind':'Продажа','label':s.snapshot['product']['title'],'sale_id':s.id,'amount':s.quantity*s.unit_price})
    for p in db.scalars(select(PartRequest).where(PartRequest.payment=='paid',*within(PartRequest.paid_at))):
        rows.append({'kind':'Оплаченная закупка','label':p.title,'order_id':p.order_id,'amount':p.actual})
    for o in db.scalars(select(Order).where(*within(Order.outsource_paid_at))):
        rows.append({'kind':'Оплата аутсорса','label':o.outsource_vendor or o.device,'order_id':o.id,'amount':o.outsource_cost})
    for e,name in db.execute(select(WageEntry,User.name).join(User,User.id==WageEntry.user_id).where(*within(WageEntry.created_at),WageEntry.kind.in_(['accrual','reversal','payout','salary','bonus']))):
        rows.append({'kind':{'accrual':'Начисление','reversal':'Сторно начисления','payout':'Выплата','salary':'Оклад','bonus':'Премия'}[e.kind],'label':name,'order_id':e.order_id,'amount':e.amount})
    return {'items':rows}
