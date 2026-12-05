"""Internal order discussion. Independent revisions do not conflict with repair forms."""
import io
import re
from typing import Literal
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import Field, ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from PIL import Image, UnidentifiedImageError
from .db import db_session
from .models import Attachment, Order, OrderComment, PriceItem, StaffNotification, User, now
from .schemas import Strict, Version
from .security import can, require, sha
from .domain import get, check_version, event

router=APIRouter()
MAX_PHOTOS=5
MAX_IMAGE=10*1024*1024
MAX_TOTAL=30*1024*1024
class Ref(Strict):
    kind:Literal['staff','service']
    id:int=Field(gt=0)

class CommentIn(Strict):
    body:str=Field(default='',max_length=12000)
    refs:list[Ref]=Field(default_factory=list,max_length=20)
    reply_to_id:int|None=Field(default=None,gt=0)
    request_key:str=Field(pattern=r'^[a-zA-Z0-9-]{16,36}$')

class CommentEdit(Version):
    body:str=Field(default='',max_length=12000)
    refs:list[Ref]=Field(default_factory=list,max_length=20)

class PinIn(Version):
    pinned:bool

def order_comment(db,oid,cid):
    row=db.get(OrderComment,cid)
    if not row or row.order_id!=oid:raise HTTPException(404,'Комментарий не найден')
    return row

def editable(row,u):
    return row.author_id==u.id or can(u,'settings')

def references(db,o,items,previous=()):
    old={(x['kind'],x['id']):x for x in previous}
    refs=[]
    seen=set()
    for item in items:
        key=(item.kind,item.id)
        if key in seen:continue
        seen.add(key)
        if key in old:
            refs.append(old[key]);continue
        if item.kind=='staff':
            staff=db.get(User,item.id)
            if not staff or not staff.active or not can(staff,'orders'):raise HTTPException(422,'Сотрудник недоступен для упоминания')
            refs.append({'kind':'staff','id':staff.id,'label':staff.name})
        else:
            price=db.get(PriceItem,item.id)
            if not price or not price.active or price.category!=o.category:raise HTTPException(422,'Услуга недоступна в прайсе этой категории')
            refs.append({'kind':'service','id':price.id,'label':price.title,'price':price.price,'category':price.category,'line_kind':price.line_kind,'model':price.model})
    return refs

def send_notifications(db,o,u,row,previous=(),parent=None):
    already={x['id'] for x in previous if x['kind']=='staff'}
    recipients={x['id']:'comment_mention' for x in row.refs if x['kind']=='staff' and x['id'] not in already}
    if parent and not parent.deleted_at:recipients.setdefault(parent.author_id,'comment_reply')
    for uid,kind in recipients.items():
        target=db.get(User,uid)
        if uid!=u.id and target and target.active and can(target,'orders'):
            message='Вас упомянули в обсуждении заявки' if kind=='comment_mention' else 'Ответ на ваш комментарий'
            db.add(StaffNotification(recipient_id=uid,actor_id=u.id,order_id=o.id,comment_id=row.id,kind=kind,message=message))

def serialize(db,rows,u):
    if not rows:return []
    parent_ids={r.reply_to_id for r in rows if r.reply_to_id}
    parents={p.id:p for p in db.scalars(select(OrderComment).where(OrderComment.id.in_(parent_ids)))} if parent_ids else {}
    authors={r.author_id for r in rows}|{r.author_id for r in parents.values()}
    names={x.id:x.name for x in db.scalars(select(User).where(User.id.in_(authors)))}
    result=[]
    for r in rows:
        parent=parents.get(r.reply_to_id)
        reply=None
        if parent:
            reply={'id':parent.id,'author':names.get(parent.author_id,'Сотрудник'),'excerpt':'Комментарий удалён' if parent.deleted_at else (parent.body[:180] or 'Фотография / ссылка')}
        result.append({'id':r.id,'author_id':r.author_id,'author':names.get(r.author_id,'Сотрудник'),
            'body':r.body if not r.deleted_at else '', 'refs':r.refs if not r.deleted_at else [],
            'photo_ids':r.photo_ids if not r.deleted_at else [],'reply':reply,'created_at':r.created_at,
            'edited_at':r.edited_at,'deleted_at':r.deleted_at,'pinned':r.pinned and not r.deleted_at,
            'version':r.version,'can_edit':editable(r,u) and not r.deleted_at})
    return result

def checked_photo(file):
    data=file.file.read(MAX_IMAGE+1)
    if len(data)>MAX_IMAGE:raise HTTPException(413,'Фотография больше 10 МБ')
    try:
        with Image.open(io.BytesIO(data)) as im:
            if im.format not in ('JPEG','PNG','WEBP') or im.width*im.height>25_000_000:raise ValueError()
            mime=Image.MIME[im.format];im.verify()
        with Image.open(io.BytesIO(data)) as im:im.load()
    except (UnidentifiedImageError,OSError,ValueError,Image.DecompressionBombError,SyntaxError):
        raise HTTPException(422,'Нужна корректная фотография JPEG, PNG или WebP')
    return data,mime

@router.get('/api/orders/{oid}/discussion/references')
def reference_search(oid:int,kind:Literal['staff','service'],q:str='',db:Session=Depends(db_session),u=Depends(require('orders'))):
    o=get(db,Order,oid);term=q[:200].strip().casefold().replace('ё','е')
    def matches(s):return all(t in s.casefold().replace('ё','е') for t in term.split())
    if kind=='staff':
        return [{'kind':'staff','id':x.id,'label':x.name} for x in db.scalars(select(User).where(User.active==True).order_by(User.name,User.id)) if can(x,'orders') and matches(x.name+' '+x.login)][:12]
    found=[]
    for x in db.scalars(select(PriceItem).where(PriceItem.active==True,PriceItem.category==o.category).order_by(PriceItem.title,PriceItem.id)):
        if matches(' '.join([x.title,x.model,*x.aliases])):
            found.append({'kind':'service','id':x.id,'label':x.title,'price':x.price,'model':x.model,'line_kind':x.line_kind})
            if len(found)==12:break
    return found

@router.get('/api/orders/{oid}/discussion')
def discussion(oid:int,before:int=0,focus:int=0,limit:int=50,db:Session=Depends(db_session),u=Depends(require('orders'))):
    get(db,Order,oid)
    limit=max(1,min(limit,100))
    query=select(OrderComment).where(OrderComment.order_id==oid)
    if before:query=query.where(OrderComment.id<before)
    rows=list(db.scalars(query.order_by(OrderComment.id.desc()).limit(limit+1)))
    more=len(rows)>limit;rows=rows[:limit]
    cursor=rows[-1].id if more else None
    pinned=[] if before else list(db.scalars(select(OrderComment).where(OrderComment.order_id==oid,OrderComment.pinned==True,OrderComment.deleted_at.is_(None)).order_by(OrderComment.id.desc()).limit(50)))
    if focus and not before and not any(x.id==focus for x in rows):
        item=db.get(OrderComment,focus)
        if item and item.order_id==oid:rows.append(item)
    return {'items':serialize(db,sorted(rows,key=lambda r:r.id,reverse=True),u),'pinned':serialize(db,pinned,u),'next_before':cursor}

@router.post('/api/orders/{oid}/discussion',status_code=201)
def add_comment(oid:int,payload:str=Form(...),photos:list[UploadFile]=File(default=[]),db:Session=Depends(db_session),u=Depends(require('orders'))):
    o=get(db,Order,oid)
    try:body=CommentIn.model_validate_json(payload)
    except ValidationError:raise HTTPException(422,'Проверьте текст и ссылки комментария')
    def existing():return db.scalar(select(OrderComment).where(OrderComment.order_id==oid,OrderComment.author_id==u.id,OrderComment.request_key==body.request_key))
    prior=existing()
    if prior:return serialize(db,[prior],u)[0]
    if len(photos)>MAX_PHOTOS:raise HTTPException(422,'Не более 5 фотографий за один комментарий')
    parent=order_comment(db,oid,body.reply_to_id) if body.reply_to_id else None
    refs=references(db,o,body.refs)
    if not body.body.strip() and not photos and not refs:raise HTTPException(422,'Введите комментарий или приложите фото')
    validated=[];total=0
    for file in photos:
        data,mime=checked_photo(file);total+=len(data)
        if total>MAX_TOTAL:raise HTTPException(413,'Общий размер фотографий больше 30 МБ')
        validated.append((data,mime))
    row=OrderComment(order_id=oid,author_id=u.id,reply_to_id=parent.id if parent else None,body=body.body.strip(),refs=refs,request_key=body.request_key)
    db.add(row)
    try:
        db.flush()
        ids=[]
        for data,mime in validated:
            photo=Attachment(order_id=oid,kind='comment',digest=sha(data),mime=mime,data=data,created_by=u.id)
            db.add(photo);db.flush();ids.append(photo.id)
        row.photo_ids=ids
        event(db,u,'comment.added','order',oid,{'comment_id':row.id,'actor_name':u.name,'reply_to_id':row.reply_to_id,'photo_ids':ids})
        send_notifications(db,o,u,row,parent=parent)
        db.commit()
    except IntegrityError:
        db.rollback()
        prior=existing()
        if prior:return serialize(db,[prior],u)[0]
        raise
    return serialize(db,[row],u)[0]

@router.patch('/api/orders/{oid}/discussion/{cid}')
def edit_comment(oid:int,cid:int,body:CommentEdit,db:Session=Depends(db_session),u=Depends(require('orders'))):
    o=get(db,Order,oid);row=order_comment(db,oid,cid)
    if not editable(row,u):raise HTTPException(403,'Можно редактировать свой комментарий')
    if row.deleted_at:raise HTTPException(422,'Комментарий удалён')
    check_version(row,body.version)
    refs=references(db,o,body.refs,row.refs)
    if not body.body.strip() and not row.photo_ids and not refs:raise HTTPException(422,'Введите комментарий или приложите фото')
    old={'body':row.body,'refs':row.refs}
    if row.body!=body.body.strip() or row.refs!=refs:
        row.body=body.body.strip();row.refs=refs;row.edited_at=now()
        event(db,u,'comment.edited','order',oid,{'comment_id':row.id,'actor_name':u.name,'before':old,'after':{'body':row.body,'refs':refs}})
        send_notifications(db,o,u,row,previous=old['refs'])
        db.commit()
    return serialize(db,[row],u)[0]

@router.patch('/api/orders/{oid}/discussion/{cid}/pin')
def pin_comment(oid:int,cid:int,body:PinIn,db:Session=Depends(db_session),u=Depends(require('orders'))):
    row=order_comment(db,oid,cid)
    if row.deleted_at:raise HTTPException(422,'Комментарий удалён')
    check_version(row,body.version)
    if row.pinned!=body.pinned:
        row.pinned=body.pinned;event(db,u,'comment.pinned' if row.pinned else 'comment.unpinned','order',oid,{'comment_id':row.id,'actor_name':u.name});db.commit()
    return serialize(db,[row],u)[0]

@router.delete('/api/orders/{oid}/discussion/{cid}')
def delete_comment(oid:int,cid:int,version:int,db:Session=Depends(db_session),u=Depends(require('orders'))):
    row=order_comment(db,oid,cid)
    if not editable(row,u):raise HTTPException(403,'Можно удалить свой комментарий')
    check_version(row,version)
    if not row.deleted_at:
        row.deleted_at=now();row.pinned=False
        event(db,u,'comment.deleted','order',oid,{'comment_id':row.id,'actor_name':u.name,'before':{'body':row.body,'refs':row.refs,'photo_ids':row.photo_ids}})
        db.commit()
    return serialize(db,[row],u)[0]
