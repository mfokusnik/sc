"""Authenticated shared views and participant-only direct messages."""
import secrets
from datetime import timedelta
from uuid import UUID
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, File, Form, UploadFile
from fastapi.responses import Response
from pydantic import Field, ValidationError
from sqlalchemy import select, or_, and_, update, delete, func
from sqlalchemy.orm import Session
from .db import db_session
from .models import SharedJournal, DirectMessage, DirectMessagePhoto, User, now
from .personal_workspace import JournalFilters
from .personal_notes import Reference, resolve_ref, lock_owner, search_refs
from .security import current, require, sha
from .schemas import Strict
from .domain import get, event
from .discussion import checked_photo, MAX_PHOTOS, MAX_TOTAL
from .chat_detection import detect, visible_matches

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
    reply_to_id:int|None=Field(default=None,gt=0)

def serialize(db,u,m):
    parent=db.get(DirectMessage,m.reply_to_id) if m.reply_to_id else None
    quote=None
    if parent and {parent.sender_id,parent.recipient_id}=={m.sender_id,m.recipient_id}:
        quote={'id':parent.id,'sender_id':parent.sender_id,'excerpt':parent.body[:180] or 'Вложения'}
    return {'id':m.id,'sender_id':m.sender_id,'recipient_id':m.recipient_id,'body':m.body,
            'refs':[resolve_ref(db,u,r['kind'],r['id']) or {'kind':r['kind'],'id':r['id'],'unavailable':True,'label':'Объект недоступен'} for r in m.refs],
            'created_at':m.created_at,'read_at':m.read_at,'accepted_at':m.accepted_at,'reply':quote,
            'photo_ids':list(db.scalars(select(DirectMessagePhoto.id).where(DirectMessagePhoto.message_id==m.id).order_by(DirectMessagePhoto.id))),
            'detected':visible_matches(db,u,m.detected_refs,m.refs)}

def conversation(uid,peer):
    return or_(and_(DirectMessage.sender_id==uid,DirectMessage.recipient_id==peer),
               and_(DirectMessage.sender_id==peer,DirectMessage.recipient_id==uid))

@router.get('/api/messages/people')
def people(db:Session=Depends(db_session),u=Depends(current)):
    unread=dict(db.execute(select(DirectMessage.sender_id,func.count(DirectMessage.id)).where(
        DirectMessage.recipient_id==u.id,DirectMessage.read_at.is_(None)).group_by(DirectMessage.sender_id)).all())
    from sqlalchemy import case
    peer_key=case((DirectMessage.sender_id==u.id,DirectMessage.recipient_id),else_=DirectMessage.sender_id)
    latest=dict(db.execute(select(peer_key,func.max(DirectMessage.id)).where(
        or_(DirectMessage.sender_id==u.id,DirectMessage.recipient_id==u.id)).group_by(peer_key)).all())
    last_rows={m.id:m for m in db.scalars(select(DirectMessage).where(DirectMessage.id.in_(latest.values())))} if latest else {}
    result=[]
    from .models import StaffProfile
    directory=select(User,StaffProfile.position,StaffProfile.avatar_version).outerjoin(StaffProfile,StaffProfile.user_id==User.id).where(User.id!=u.id)
    # Account activation controls authentication, not addressing internal mail.
    for x,position,avatar_version in db.execute(directory):
        last=last_rows.get(latest.get(x.id))
        result.append({'id':x.id,'name':x.name,'active':x.active,'position':position or '', 'avatar_version':avatar_version,'unread':unread.get(x.id,0),
                       'last_id':last.id if last else 0,'last_at':last.created_at if last else None,
                       'preview':(last.body[:120] or 'Вложения') if last else '',
                       'last_mine':bool(last and last.sender_id==u.id)})
    return sorted(result,key=lambda r:(not bool(r['unread']),-r['last_id'],not r['active'],r['name'].casefold(),r['id']))

def text_match(q,term):
    return q.where(func.lower(DirectMessage.body).contains(term.strip().lower(),autoescape=True))

@router.get('/api/messages/search')
def search_messages(q:str='',before:int=0,db:Session=Depends(db_session),u=Depends(current)):
    if not q.strip():return {'items':[],'next_before':None}
    query=text_match(select(DirectMessage).where(or_(DirectMessage.sender_id==u.id,DirectMessage.recipient_id==u.id)),q[:200])
    if before:query=query.where(DirectMessage.id<before)
    rows=list(db.scalars(query.order_by(DirectMessage.id.desc()).limit(51)))
    return {'items':[serialize(db,u,r) for r in rows[:50]],'next_before':rows[49].id if len(rows)>50 else None}

@router.get('/api/messages/{peer}/references')
def message_references(peer:int,q:str='',kind:Literal['all','order','client','part']='all',
                       db:Session=Depends(db_session),u=Depends(current)):
    target=get(db,User,peer)
    if target.id==u.id:raise HTTPException(422,'Выберите другого сотрудника')
    # Reuse the notebook search/ranking and sender permissions; disabled recipients
    # retain their role-based permissions for messages. Never expose forbidden objects.
    groups=[]
    for k in ('order','client','part') if kind=='all' else (kind,):
        rows=search_refs(kind=k,q=q[:100],db=db,u=u)
        items=[{**r,'available':bool(resolve_ref(db,target,k,r['id']))} for r in rows]
        limit=(8 if q.strip() else 5) if kind=='all' else 15
        groups.append({'kind':k,'items':items[:limit],'more':len(items)>limit})
    return groups

@router.get('/api/messages/{peer}')
def messages(peer:int,before:int=0,q:str='',shared:bool=False,focus:int=0,db:Session=Depends(db_session),u=Depends(current)):
    get(db,User,peer)
    query=select(DirectMessage).where(conversation(u.id,peer))
    if focus:
        target=db.scalar(query.where(DirectMessage.id==focus))
        if not target:raise HTTPException(404,'Сообщение не найдено')
        earlier=list(db.scalars(query.where(DirectMessage.id<=focus).order_by(DirectMessage.id.desc()).limit(26)))
        later=list(db.scalars(query.where(DirectMessage.id>focus).order_by(DirectMessage.id).limit(26)))
        return {'items':[serialize(db,u,r) for r in [*reversed(earlier[:25]),*later[:25]]],
                'next_before':earlier[24].id if len(earlier)>25 else None,'has_newer':len(later)>25}
    if before:query=query.where(DirectMessage.id<before)
    if q.strip():query=text_match(query,q[:200])
    if shared:query=query.where(or_(func.json_array_length(DirectMessage.refs)>0,func.json_array_length(DirectMessage.detected_refs)>0,DirectMessage.id.in_(select(DirectMessagePhoto.message_id))))
    rows=list(db.scalars(query.order_by(DirectMessage.id.desc()).limit(51)))
    return {'items':[serialize(db,u,r) for r in reversed(rows[:50])],'next_before':rows[49].id if len(rows)>50 else None}

@router.post('/api/messages/{peer}',status_code=201)
def send(peer:int,body:MessageIn,db:Session=Depends(db_session),u=Depends(current)):
    return store_message(peer,body,[],db,u)

@router.post('/api/messages/{peer}/with-photos',status_code=201)
def send_photos(peer:int,payload:str=Form(...),photos:list[UploadFile]=File(default=[]),db:Session=Depends(db_session),u=Depends(current)):
    try:body=MessageIn.model_validate_json(payload)
    except ValidationError:raise HTTPException(422,'Проверьте сообщение и ссылки')
    if len(photos)>MAX_PHOTOS:raise HTTPException(422,'Не более 5 фотографий за сообщение')
    validated=[];total=0
    for file in photos:
        data,mime=checked_photo(file);total+=len(data)
        if total>MAX_TOTAL:raise HTTPException(413,'Общий размер фотографий больше 30 МБ')
        validated.append((data,mime,sha(data)))
    return store_message(peer,body,validated,db,u)

class DetectIn(Strict):
    body:str=Field(default='',max_length=12000)

@router.post('/api/messages/{peer}/detect')
def detect_message(peer:int,body:DetectIn,db:Session=Depends(db_session),u=Depends(current)):
    target=get(db,User,peer)
    if target.id==u.id:return []
    return visible_matches(db,u,detect(db,u,target,body.body))

@router.get('/api/messages/photo/{aid}')
def message_photo(aid:int,db:Session=Depends(db_session),u=Depends(current)):
    a=db.scalar(select(DirectMessagePhoto).join(DirectMessage,DirectMessage.id==DirectMessagePhoto.message_id).where(DirectMessagePhoto.id==aid,or_(DirectMessage.sender_id==u.id,DirectMessage.recipient_id==u.id)))
    if not a:raise HTTPException(404,'Фото не найдено')
    return Response(a.data,media_type=a.mime,headers={'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff'})

def store_message(peer,body,photos,db,u):
    target=get(db,User,peer)
    if target.id==u.id:raise HTTPException(422,'Нельзя отправить сообщение самому себе')
    lock_owner(db,u)
    if body.reply_to_id and not db.scalar(select(DirectMessage.id).where(conversation(u.id,peer),DirectMessage.id==body.reply_to_id)):
        raise HTTPException(422,'Ответ возможен только на сообщение из этой переписки')
    refs=[];seen=set()
    for ref in body.refs:
        key=(ref.kind,ref.id)
        if key in seen:continue
        if not resolve_ref(db,u,*key) or not resolve_ref(db,target,*key):raise HTTPException(422,'Объект недоступен отправителю или получателю')
        refs.append({'kind':ref.kind,'id':ref.id});seen.add(key)
    text=body.body.strip()
    if not text and not refs and not photos:raise HTTPException(422,'Введите сообщение или добавьте вложение')
    key=str(body.request_key)
    old=db.scalar(select(DirectMessage).where(DirectMessage.sender_id==u.id,DirectMessage.request_key==key))
    if old:
        if (old.recipient_id,old.body,old.refs,old.reply_to_id)!=(peer,text,refs,body.reply_to_id):raise HTTPException(409,'Ключ отправки уже использован')
        digests=list(db.scalars(select(DirectMessagePhoto.digest).where(DirectMessagePhoto.message_id==old.id).order_by(DirectMessagePhoto.id)))
        if digests!=[x[2] for x in photos]:raise HTTPException(409,'Ключ отправки уже использован')
        return serialize(db,u,old)
    m=DirectMessage(sender_id=u.id,recipient_id=peer,body=text,refs=refs,request_key=key,reply_to_id=body.reply_to_id,detected_refs=detect(db,u,target,text))
    db.add(m);db.flush()
    for data,mime,digest in photos:db.add(DirectMessagePhoto(message_id=m.id,data=data,mime=mime,digest=digest))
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

class AcceptIn(Strict):
    accepted:bool=True

@router.put('/api/messages/{peer}/{mid}/accept')
def accept_message(peer:int,mid:int,body:AcceptIn,db:Session=Depends(db_session),u=Depends(current)):
    # Only the recipient may acknowledge; acknowledgment is not repair completion.
    m=db.scalar(select(DirectMessage).where(DirectMessage.id==mid,DirectMessage.sender_id==peer,DirectMessage.recipient_id==u.id))
    if not m:raise HTTPException(404,'Сообщение не найдено')
    m.accepted_at=(m.accepted_at or now()) if body.accepted else None
    if body.accepted and not m.read_at:m.read_at=now()
    db.commit();return serialize(db,u,m)
