"""Authenticated shared views and participant-only direct messages."""
import secrets
from datetime import timedelta
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy import select, or_, and_, update, delete, func
from sqlalchemy.orm import Session
from .db import db_session
from .models import SharedJournal, DirectMessage, User, now
from .personal_workspace import JournalFilters
from .personal_notes import Reference, resolve_ref, lock_owner
from .security import current, require
from .schemas import Strict
from .domain import get, event

router=APIRouter()

class SharedFilters(JournalFilters):
    q:str=Field(default='',max_length=100)

@router.post('/api/shared-journals',status_code=201)
def share(body:SharedFilters,db:Session=Depends(db_session),u=Depends(require('orders'))):
    lock_owner(db,u)
    db.execute(delete(SharedJournal).where(SharedJournal.expires_at<=now()))
    if db.scalar(select(func.count()).select_from(SharedJournal).where(SharedJournal.owner_id==u.id))>=200:
        raise HTTPException(422,'Не более 200 действующих ссылок')
    token=secrets.token_urlsafe(32)
    row=SharedJournal(token=token,owner_id=u.id,filters=body.model_dump(),expires_at=now()+timedelta(days=30))
    db.add(row);db.commit();return {'token':token,'expires_at':row.expires_at}

@router.get('/api/shared-journals/{token}')
def shared(token:str,db:Session=Depends(db_session),u=Depends(require('orders'))):
    row=db.get(SharedJournal,token)
    if not row or row.expires_at<=now():raise HTTPException(404,'Ссылка устарела или не существует')
    return row.filters

@router.delete('/api/shared-journals/{token}')
def revoke(token:str,db:Session=Depends(db_session),u=Depends(require('orders'))):
    row=db.get(SharedJournal,token)
    if not row or row.owner_id!=u.id:raise HTTPException(404,'Ссылка не найдена')
    db.delete(row);db.commit();return {'ok':True}

class MessageIn(Strict):
    body:str=Field(default='',max_length=12000)
    refs:list[Reference]=Field(default_factory=list,max_length=20)
    request_key:UUID

def serialize(db,u,m):
    return {'id':m.id,'sender_id':m.sender_id,'recipient_id':m.recipient_id,'body':m.body,
            'refs':[resolve_ref(db,u,r['kind'],r['id']) or {'kind':r['kind'],'id':r['id'],'unavailable':True,'label':'Объект недоступен'} for r in m.refs],
            'created_at':m.created_at,'read_at':m.read_at}

def conversation(uid,peer):
    return or_(and_(DirectMessage.sender_id==uid,DirectMessage.recipient_id==peer),
               and_(DirectMessage.sender_id==peer,DirectMessage.recipient_id==uid))

@router.get('/api/messages/people')
def people(db:Session=Depends(db_session),u=Depends(current)):
    unread=dict(db.execute(select(DirectMessage.sender_id,func.count(DirectMessage.id)).where(
        DirectMessage.recipient_id==u.id,DirectMessage.read_at.is_(None)).group_by(DirectMessage.sender_id)).all())
    peers=set(db.scalars(select(DirectMessage.sender_id).where(DirectMessage.recipient_id==u.id).distinct()))
    peers.update(db.scalars(select(DirectMessage.recipient_id).where(DirectMessage.sender_id==u.id).distinct()))
    return [{'id':x.id,'name':x.name,'active':x.active,'unread':unread.get(x.id,0)} for x in
            db.scalars(select(User).where(User.id!=u.id,or_(User.active==True,User.id.in_(peers))).order_by(User.name,User.id))]

@router.get('/api/messages/{peer}')
def messages(peer:int,before:int=0,db:Session=Depends(db_session),u=Depends(current)):
    get(db,User,peer)
    q=select(DirectMessage).where(conversation(u.id,peer))
    if before:q=q.where(DirectMessage.id<before)
    rows=list(db.scalars(q.order_by(DirectMessage.id.desc()).limit(51)))
    return {'items':[serialize(db,u,r) for r in reversed(rows[:50])],'next_before':rows[49].id if len(rows)>50 else None}

@router.post('/api/messages/{peer}',status_code=201)
def send(peer:int,body:MessageIn,db:Session=Depends(db_session),u=Depends(current)):
    target=get(db,User,peer)
    if target.id==u.id or not target.active:raise HTTPException(422,'Сотрудник недоступен')
    lock_owner(db,u)
    refs=[];seen=set()
    for ref in body.refs:
        key=(ref.kind,ref.id)
        if key in seen:continue
        if not resolve_ref(db,u,*key) or not resolve_ref(db,target,*key):raise HTTPException(422,'Объект недоступен отправителю или получателю')
        refs.append({'kind':ref.kind,'id':ref.id});seen.add(key)
    text=body.body.strip()
    if not text and not refs:raise HTTPException(422,'Введите сообщение или добавьте ссылку')
    key=str(body.request_key)
    old=db.scalar(select(DirectMessage).where(DirectMessage.sender_id==u.id,DirectMessage.request_key==key))
    if old:
        if (old.recipient_id,old.body,old.refs)!=(peer,text,refs):raise HTTPException(409,'Ключ отправки уже использован')
        return serialize(db,u,old)
    m=DirectMessage(sender_id=u.id,recipient_id=peer,body=text,refs=refs,request_key=key)
    db.add(m);db.flush()
    # Do not copy the private text or reference labels into the audit log.
    event(db,u,'message.sent','message',m.id);db.commit()
    return serialize(db,u,m)

class ReadIn(Strict):
    through:int=Field(gt=0)

@router.post('/api/messages/{peer}/read')
def mark_read(peer:int,body:ReadIn,db:Session=Depends(db_session),u=Depends(current)):
    db.execute(update(DirectMessage).where(DirectMessage.sender_id==peer,
        DirectMessage.recipient_id==u.id,DirectMessage.id<=body.through,DirectMessage.read_at.is_(None)).values(read_at=now()))
    db.commit();return {'ok':True}
