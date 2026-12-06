"""Role-aware alternative approval and durable inbox. All writes are transactional."""
from typing import Literal
from datetime import date
from fastapi import APIRouter,Depends,HTTPException
from pydantic import Field
from sqlalchemy import select,func,update
from sqlalchemy.orm import Session
from .db import db_session
from .models import PartAlternative,StaffNotification,PartRequest,Order,User,WageRequest,now
from .schemas import Version,Strict
from .domain import get,check_version,event,touch,business_date
from .security import can,current,require
from .presentation import fields

router=APIRouter()
class ProposalIn(Version):
    title:str=Field(min_length=1,max_length=240)
    estimated:int=Field(ge=0,le=100000000)
    supplier:str=Field(default='',max_length=200)
    note:str=Field(default='',max_length=4000)
class DecisionIn(Version):
    decision:Literal['accepted','rejected','withdrawn']
    note:str=Field(default='',max_length=4000)

def pending(db,pid):
    return db.scalar(select(PartAlternative).where(PartAlternative.part_id==pid,PartAlternative.state=='pending'))

def reviewers(db,o,p):
    # The assigned engineer is the primary recipient. If none, use the
    # requesting engineer; otherwise all active engineers and management.
    for uid in (o.assignee_id,p.created_by):
        user=db.get(User,uid) if uid else None
        if user and user.active and 'engineer' in user.roles:return {user.id}
    return {u.id for u in db.scalars(select(User).where(User.active==True)) if set(u.roles)&{'engineer','director','admin'}}

def may_review(db,u,o,p):
    return can(u,'pricing') or ('engineer' in u.roles and u.id in reviewers(db,o,p))

def notify_staff(db,actor,recipients,o,kind,message,pid=None):
    for uid in set(recipients)-{actor.id}:
        target=db.get(User,uid)
        if target and target.active:
            db.add(StaffNotification(recipient_id=uid,actor_id=actor.id,order_id=o.id,part_id=pid,kind=kind,message=message[:500]))

def buyers(db):
    return {u.id for u in db.scalars(select(User).where(User.active==True)) if 'buyer' in u.roles}

def alternative_dict(db,a,u,o,p):
    return {**fields(a,'id','part_id','original','title','estimated','supplier','note','state','decision_note','created_at','decided_at'),
            'proposed_by_name':get(db,User,a.proposed_by).name,
            'decided_by_name':get(db,User,a.decided_by).name if a.decided_by else None,
            'can_decide':a.state=='pending' and may_review(db,u,o,p) and a.proposed_by!=u.id,
            'can_withdraw':a.state=='pending' and can(u,'buy') and (a.proposed_by==u.id or can(u,'pricing'))}

def accessible(db,pid,u):
    p=get(db,PartRequest,pid)
    if not (can(u,'orders') or can(u,'buy')) or (p.status=='recommended' and not can(u,'orders')):
        raise HTTPException(403,'Недостаточно прав')
    return p,get(db,Order,p.order_id)

@router.get('/api/parts/{pid}/alternatives')
def alternatives(pid:int,db:Session=Depends(db_session),u=Depends(current)):
    p,o=accessible(db,pid,u)
    return [alternative_dict(db,a,u,o,p) for a in db.scalars(select(PartAlternative).where(PartAlternative.part_id==pid).order_by(PartAlternative.id.desc()).limit(50))]

@router.post('/api/parts/{pid}/alternatives',status_code=201)
def propose(pid:int,body:ProposalIn,db:Session=Depends(db_session),u=Depends(require('buy'))):
    p,o=accessible(db,pid,u);check_version(p,body.version)
    if o.status in ('issued','cancelled') or p.status not in ('requested','approved') or p.payment!='unpaid' or p.actual is not None:
        raise HTTPException(422,'Аналог можно предложить до заказа, покупки и оплаты')
    if pending(db,pid):raise HTTPException(409,'Уже есть предложение на согласовании')
    recipients=reviewers(db,o,p)-{u.id}
    if not recipients:raise HTTPException(422,'Назначьте инженера для согласования аналога')
    a=PartAlternative(part_id=pid,proposed_by=u.id,original=fields(p,'title','estimated','supplier','note'),**body.model_dump(exclude={'version'}))
    db.add(a);p.version+=1;touch(o);db.flush()
    event(db,u,'part.alternative_proposed','order',o.id,{'part_id':pid,'alternative_id':a.id,'title':a.title})
    notify_staff(db,u,recipients,o,'alternative_requested','Согласовать аналог: '+a.title,pid)
    db.commit();return alternative_dict(db,a,u,o,p)

@router.post('/api/parts/{pid}/alternatives/{aid}/decision')
def decide(pid:int,aid:int,body:DecisionIn,db:Session=Depends(db_session),u=Depends(current)):
    p,o=accessible(db,pid,u);check_version(p,body.version);a=get(db,PartAlternative,aid)
    if a.part_id!=pid:raise HTTPException(404,'Предложение не найдено')
    if a.state!='pending':raise HTTPException(409,'Решение уже принято')
    if body.decision=='withdrawn':
        if not can(u,'buy') or (a.proposed_by!=u.id and not can(u,'pricing')):raise HTTPException(403,'Недостаточно прав')
    elif not may_review(db,u,o,p) or a.proposed_by==u.id:raise HTTPException(403,'Решение принимает ответственный инженер или руководитель')
    if o.status in ('issued','cancelled'):raise HTTPException(422,'Ремонт закрыт')
    if body.decision=='accepted':
        if p.status not in ('requested','approved') or p.payment!='unpaid' or p.actual is not None:raise HTTPException(409,'Закупка изменилась')
        p.title=a.title;p.estimated=a.estimated;p.supplier=a.supplier
        if a.note:p.note=a.note
    a.state=body.decision;a.decision_note=body.note;a.decided_by=u.id;a.decided_at=now()
    p.version+=1;touch(o)
    event(db,u,'part.alternative_'+a.state,'order',o.id,{'part_id':pid,'alternative_id':aid,'title':a.title,'note':body.note})
    targets=reviewers(db,o,p) if a.state=='withdrawn' else ({a.proposed_by}|buyers(db))
    message={'accepted':'Аналог согласован: ','rejected':'Аналог отклонён: ','withdrawn':'Предложение отозвано: '}[a.state]+a.title
    notify_staff(db,u,targets,o,'alternative_'+a.state,message,pid)
    db.commit();return alternative_dict(db,a,u,o,p)

def inbox_state(db,uid):
    n,last=db.execute(select(func.count(StaffNotification.id),func.max(StaffNotification.id)).where(StaffNotification.recipient_id==uid,StaffNotification.read_at.is_(None))).one()
    return int(n),int(last or 0)

@router.get('/api/notifications')
def inbox(limit:int=50,offset:int=0,db:Session=Depends(db_session),u=Depends(current)):
    unread,_=inbox_state(db,u.id)
    rows=db.scalars(select(StaffNotification).where(StaffNotification.recipient_id==u.id).order_by(StaffNotification.id.desc()).offset(max(0,offset)).limit(max(1,min(limit,100))))
    return {'unread':unread,'items':[fields(n,'id','order_id','part_id','comment_id','wage_request_id','kind','message','created_at','read_at') for n in rows]}

@router.post('/api/notifications/read')
def mark_all(db:Session=Depends(db_session),u=Depends(current)):
    db.execute(update(StaffNotification).where(StaffNotification.recipient_id==u.id,StaffNotification.read_at.is_(None)).values(read_at=now()));db.commit()
    return {'ok':True}

@router.post('/api/notifications/{nid}/read')
def mark_one(nid:int,db:Session=Depends(db_session),u=Depends(current)):
    n=db.get(StaffNotification,nid)
    if not n or n.recipient_id!=u.id:raise HTTPException(404,'Уведомление не найдено')
    if not n.read_at:n.read_at=now();db.commit()
    return {'ok':True}

def resolve_superseded(db,u,o,p,note):
    a=pending(db,p.id)
    if not a:return
    a.state='superseded';a.decided_by=u.id;a.decided_at=now();a.decision_note=note
    event(db,u,'part.alternative_superseded','order',o.id,{'part_id':p.id,'alternative_id':a.id,'title':a.title})
    notify_staff(db,u,reviewers(db,o,p)|{a.proposed_by},o,'alternative_superseded','Предложение закрыто: '+a.title,p.id)

@router.get('/api/attention')
def attention(db:Session=Depends(db_session),u=Depends(current)):
    # Actual pending work, not just unread historical notifications.
    result={'callbacks':[],'alternatives':[],'wage_requests':[]}
    if can(u,'wages'):
        for req,name in db.execute(select(WageRequest,User.name).join(User,User.id==WageRequest.user_id).where(WageRequest.state.in_(['pending','approved'])).order_by(WageRequest.id).limit(50)):
            result['wage_requests'].append({'wage_request_id':req.id,'kind':'wage_requested','employee':name,'state':req.state})
    if not can(u,'orders'):return result
    query=select(Order).where(Order.archived==False,Order.status.not_in(('issued','cancelled')),Order.callback_on<=date.fromisoformat(business_date(db)))
    if not can(u,'reports'):query=query.where(Order.created_by==u.id)
    for o in db.scalars(query.order_by(Order.callback_on,Order.id).limit(50)):
        result['callbacks'].append({'order_id':o.id,'device':o.device,'due':o.callback_on.isoformat()})
    rows=db.execute(select(PartAlternative,PartRequest,Order).join(PartRequest,PartAlternative.part_id==PartRequest.id).join(Order,PartRequest.order_id==Order.id).where(PartAlternative.state=='pending',Order.archived==False,Order.status.not_in(('issued','cancelled'))).order_by(PartAlternative.id))
    for alternative,part,order in rows:
        if alternative.proposed_by!=u.id and may_review(db,u,order,part):
            result['alternatives'].append({'order_id':order.id,'part_id':part.id,'title':alternative.title,'device':order.device})
            if len(result['alternatives'])==50:break
    return result
