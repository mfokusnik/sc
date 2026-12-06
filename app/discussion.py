"""Internal order discussion. Independent revisions do not conflict with repair forms."""
import io
import logging
import re
import secrets
import traceback
from typing import Literal
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from pydantic import Field, ValidationError, field_validator
from sqlalchemy import select, func, update, delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError
from PIL import Image, UnidentifiedImageError
from .db import db_session
from .models import Attachment, Order, OrderComment, PriceItem, StaffNotification, User, now, PartRequest, DiscussionSubscription, CommentReaction, StaffProfile
from .schemas import Strict, Version
from .security import can, current, sha
from .collaboration import accessible
from fastapi.responses import Response
from .domain import get, check_version, event

class DiscussionRoute(APIRoute):
    def get_route_handler(self):
        handle=super().get_route_handler()
        async def guarded(request):
            try:return await handle(request)
            except (HTTPException,RequestValidationError,IntegrityError,StaleDataError):raise
            except Exception as exc:
                # Trace locations and class only: SQL exceptions can include
                # private message bodies in their string representations.
                code=secrets.token_hex(5)
                frames=' > '.join(f'{frame.name}:{frame.lineno}' for frame in traceback.extract_tb(exc.__traceback__)[-8:])
                logging.getLogger('uvicorn.error').error('SC discussion failure %s %s %s %s',code,self.path,type(exc).__name__,frames)
                raise HTTPException(500,f'Ошибка обсуждения на сервере. Код: {code}') from None
        return guarded

router=APIRouter(route_class=DiscussionRoute)
MAX_PHOTOS=5
MAX_IMAGE=10*1024*1024
MAX_TOTAL=30*1024*1024
class Ref(Strict):
    kind:Literal['staff','service']
    id:int=Field(gt=0)

class CommentText(Strict):
    body:str=Field(default='',max_length=12000)
    refs:list[Ref]=Field(default_factory=list,max_length=20)
    @field_validator('body')
    @classmethod
    def valid_text(cls,value):
        if '\x00' in value or any(0xD800<=ord(c)<=0xDFFF for c in value):
            raise ValueError('Текст содержит недопустимые управляющие символы')
        return value

class CommentIn(CommentText):
    reply_to_id:int|None=Field(default=None,gt=0)
    request_key:str=Field(pattern=r'^[a-zA-Z0-9-]{16,36}$')

class CommentEdit(CommentText):
    version:int=Field(ge=1)

class PinIn(Version):
    pinned:bool

def scope_key(oid,pid):return f'part:{pid}' if pid else f'order:{oid}'

def context(db,u,oid,pid):
    if pid:
        p,o=accessible(db,pid,u)
        if o.id!=oid:raise HTTPException(404,'Закупка не найдена')
        return o,p
    if not can(u,'orders'):raise HTTPException(403,'Недостаточно прав')
    return get(db,Order,oid),None

def allowed_staff(u,p):
    return can(u,'orders') or bool(p and p.status!='recommended' and can(u,'buy'))

def subscribed(db,o,p,u):
    item=db.get(DiscussionSubscription,(u.id,scope_key(o.id,p.id if p else None)))
    if item:return item.enabled
    if u.id in {o.created_by,o.assignee_id,*([p.created_by] if p else [])}:return True
    return db.scalar(select(OrderComment.id).where(OrderComment.order_id==o.id,OrderComment.part_id==(p.id if p else None),OrderComment.author_id==u.id).limit(1)) is not None

def order_comment(db,oid,cid,pid=None):
    row=db.get(OrderComment,cid)
    if not row or row.order_id!=oid or row.part_id!=pid:raise HTTPException(404,'Комментарий не найден')
    return row

def editable(row,u):
    return row.author_id==u.id or can(u,'settings')

def references(db,o,items,previous=(),p=None):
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
            if not staff:raise HTTPException(422,'Сотрудник недоступен для упоминания')
            refs.append({'kind':'staff','id':staff.id,'label':staff.name})
        else:
            price=db.get(PriceItem,item.id)
            if not price or not price.active or price.category!=o.category:raise HTTPException(422,'Услуга недоступна в прайсе этой категории')
            refs.append({'kind':'service','id':price.id,'label':price.title,'price':price.price,'category':price.category,'line_kind':price.line_kind,'model':price.model})
    return refs

def send_notifications(db,o,u,row,previous=(),parent=None,p=None,new=False):
    already={x['id'] for x in previous if x['kind']=='staff'}
    recipients={x['id']:'comment_mention' for x in row.refs if x['kind']=='staff' and x['id'] not in already}
    if parent and not parent.deleted_at:recipients.setdefault(parent.author_id,'comment_reply')
    if new:
        key=scope_key(o.id,row.part_id)
        subs={x.user_id:x.enabled for x in db.scalars(select(DiscussionSubscription).where(DiscussionSubscription.scope==key))}
        authors=set(db.scalars(select(OrderComment.author_id).where(OrderComment.order_id==o.id,OrderComment.part_id==row.part_id).distinct()))
        for uid in {o.created_by,o.assignee_id,*([p.created_by] if p else []),*subs,*authors} - {None}:
            if subs.get(uid,True):recipients.setdefault(uid,'comment_new')
    for uid,kind in recipients.items():
        target=db.get(User,uid)
        if uid!=u.id and target and target.active and allowed_staff(target,p):
            message={'comment_mention':'Вас упомянули в обсуждении заявки','comment_reply':'Ответ на ваш комментарий','comment_new':'Новое сообщение в обсуждении'}[kind]
            db.add(StaffNotification(recipient_id=uid,actor_id=u.id,order_id=o.id,part_id=row.part_id,comment_id=row.id,kind=kind,message=message))

def serialize(db,rows,u):
    if not rows:return []
    parent_ids={r.reply_to_id for r in rows if r.reply_to_id}
    parents={p.id:p for p in db.scalars(select(OrderComment).where(OrderComment.id.in_(parent_ids)))} if parent_ids else {}
    authors={r.author_id for r in rows}|{r.author_id for r in parents.values()}
    people={x.id:{'id':x.id,'name':x.name,'avatar_version':p.avatar_version if p else None,'position':p.position if p else ''} for x,p in db.execute(select(User,StaffProfile).outerjoin(StaffProfile,StaffProfile.user_id==User.id).where(User.id.in_(authors)))}
    names={uid:x['name'] for uid,x in people.items()}
    reactions={}
    reaction_rows=list(db.scalars(select(CommentReaction).where(CommentReaction.comment_id.in_([r.id for r in rows]))))
    missing={r.user_id for r in reaction_rows}-set(names)
    if missing:names.update({x.id:x.name for x in db.scalars(select(User).where(User.id.in_(missing)))})
    for reaction in reaction_rows:
        values=reactions.setdefault(reaction.comment_id,{})
        item=values.setdefault(reaction.reaction,{'kind':reaction.reaction,'count':0,'mine':False,'staff':[]})
        item['count']+=1;item['mine']=item['mine'] or reaction.user_id==u.id;item['staff'].append(names.get(reaction.user_id,'Сотрудник'))
    result=[]
    for r in rows:
        parent=parents.get(r.reply_to_id)
        reply=None
        if parent:
            reply={'id':parent.id,'author':names.get(parent.author_id,'Сотрудник'),'excerpt':'Комментарий удалён' if parent.deleted_at else (parent.body[:180] or 'Фотография / ссылка')}
        result.append({'id':r.id,'author_id':r.author_id,'author':names.get(r.author_id,'Сотрудник'),'person':people.get(r.author_id,{'id':r.author_id,'name':'Сотрудник'}),
            'body':r.body if not r.deleted_at else '', 'refs':r.refs if not r.deleted_at else [],
            'photo_ids':r.photo_ids if not r.deleted_at else [],'reply':reply,'created_at':r.created_at,
            'edited_at':r.edited_at,'deleted_at':r.deleted_at,'pinned':r.pinned and not r.deleted_at,
            'version':r.version,'reactions':list(reactions.get(r.id,{}).values()) if not r.deleted_at else [],'can_edit':editable(r,u) and not r.deleted_at})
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
def reference_search(oid:int,kind:Literal['staff','service'],q:str='',part_id:int|None=None,db:Session=Depends(db_session),u=Depends(current)):
    o,p=context(db,u,oid,part_id);term=q[:200].replace('\x00','').strip().casefold().replace('ё','е')
    def matches(s):return all(t in s.casefold().replace('ё','е') for t in term.split())
    if kind=='staff':
        return [{'kind':'staff','id':x.id,'label':x.name,'active':x.active,'can_open':allowed_staff(x,p),'avatar_version':profile.avatar_version if profile else None,'position':profile.position if profile else ''} for x,profile in db.execute(select(User,StaffProfile).outerjoin(StaffProfile,StaffProfile.user_id==User.id).order_by(User.name,User.id)) if matches(' '.join((x.name,x.login,profile.position if profile else '')))][:12]
    if p or not can(u,'orders'):return []
    found=[]
    for x in db.scalars(select(PriceItem).where(PriceItem.active==True,PriceItem.category==o.category).order_by(PriceItem.title,PriceItem.id)):
        if matches(' '.join(str(v) for v in [x.title,x.model,*(x.aliases or [])] if v is not None)):
            found.append({'kind':'service','id':x.id,'label':x.title,'price':x.price,'model':x.model,'line_kind':x.line_kind})
            if len(found)==12:break
    return found

@router.get('/api/orders/{oid}/discussion')
def discussion(oid:int,before:int=0,focus:int=0,limit:int=50,part_id:int|None=None,q:str='',db:Session=Depends(db_session),u=Depends(current)):
    o,p=context(db,u,oid,part_id)
    limit=max(1,min(limit,100))
    query=select(OrderComment).where(OrderComment.order_id==oid,OrderComment.part_id==part_id)
    q=q.replace('\x00','')
    if q.strip():query=query.where(OrderComment.deleted_at.is_(None),OrderComment.body.ilike('%'+q.strip()[:200].replace('\\','\\\\').replace('%','\\%').replace('_','\\_')+'%',escape='\\'))
    if before:query=query.where(OrderComment.id<before)
    rows=list(db.scalars(query.order_by(OrderComment.id.desc()).limit(limit+1)))
    more=len(rows)>limit;rows=rows[:limit]
    cursor=rows[-1].id if more else None
    pinned=[] if before else list(db.scalars(select(OrderComment).where(OrderComment.order_id==oid,OrderComment.part_id==part_id,OrderComment.pinned==True,OrderComment.deleted_at.is_(None)).order_by(OrderComment.id.desc()).limit(50)))
    if focus and not before and not q.strip() and not any(x.id==focus for x in rows):
        item=db.get(OrderComment,focus)
        if item and item.order_id==oid and item.part_id==part_id:rows.append(item)
    return {'items':serialize(db,sorted(rows,key=lambda r:r.id,reverse=True),u),'pinned':serialize(db,pinned,u),'next_before':cursor,'subscribed':subscribed(db,o,p,u),'unread':db.scalar(select(func.count()).select_from(StaffNotification).where(StaffNotification.recipient_id==u.id,StaffNotification.order_id==oid,StaffNotification.part_id==part_id,StaffNotification.comment_id.is_not(None),StaffNotification.read_at.is_(None))) or 0}

@router.post('/api/orders/{oid}/discussion',status_code=201)
def add_comment(oid:int,payload:str=Form(...),photos:list[UploadFile]=File(default=[]),part_id:int|None=None,db:Session=Depends(db_session),u=Depends(current)):
    o,p=context(db,u,oid,part_id)
    try:body=CommentIn.model_validate_json(payload)
    except ValidationError:raise HTTPException(422,'Проверьте текст и ссылки комментария')
    return create_comment(db,u,o,p,oid,part_id,body,photos)

@router.post('/api/orders/{oid}/discussion/text',status_code=201)
def add_text_comment(oid:int,body:CommentIn,part_id:int|None=None,db:Session=Depends(db_session),u=Depends(current)):
    o,p=context(db,u,oid,part_id)
    return create_comment(db,u,o,p,oid,part_id,body,[])

def create_comment(db,u,o,p,oid,part_id,body,photos):
    def existing():return db.scalar(select(OrderComment).where(OrderComment.order_id==oid,OrderComment.author_id==u.id,OrderComment.request_key==body.request_key))
    prior=existing()
    if prior:
        if prior.part_id!=part_id:raise HTTPException(409,'Этот ключ отправки уже использован в другом обсуждении')
        return serialize(db,[prior],u)[0]
    if len(photos)>MAX_PHOTOS:raise HTTPException(422,'Не более 5 фотографий за один комментарий')
    parent=order_comment(db,oid,body.reply_to_id,part_id) if body.reply_to_id else None
    if p and any(x.kind=='service' for x in body.refs):raise HTTPException(422,'Ссылки на услуги доступны в обсуждении ремонта')
    refs=references(db,o,body.refs,p=p)
    if not body.body.strip() and not photos and not refs:raise HTTPException(422,'Введите комментарий или приложите фото')
    validated=[];total=0
    for file in photos:
        data,mime=checked_photo(file);total+=len(data)
        if total>MAX_TOTAL:raise HTTPException(413,'Общий размер фотографий больше 30 МБ')
        validated.append((data,mime))
    row=OrderComment(order_id=oid,part_id=part_id,author_id=u.id,reply_to_id=parent.id if parent else None,body=body.body.strip(),refs=refs,request_key=body.request_key)
    db.add(row)
    try:
        db.flush()
        ids=[]
        for data,mime in validated:
            photo=Attachment(order_id=oid,kind='comment',digest=sha(data),mime=mime,data=data,created_by=u.id)
            db.add(photo);db.flush();ids.append(photo.id)
        row.photo_ids=ids
        event(db,u,'comment.added','order',oid,{'comment_id':row.id,'actor_name':u.name,'reply_to_id':row.reply_to_id,'photo_ids':ids})
        send_notifications(db,o,u,row,parent=parent,p=p,new=True)
        db.commit()
    except IntegrityError:
        db.rollback()
        prior=existing()
        if prior:
            if prior.part_id!=part_id:raise HTTPException(409,'Этот ключ отправки уже использован в другом обсуждении')
            return serialize(db,[prior],u)[0]
        raise
    return serialize(db,[row],u)[0]

@router.patch('/api/orders/{oid}/discussion/{cid}')
def edit_comment(oid:int,cid:int,body:CommentEdit,part_id:int|None=None,db:Session=Depends(db_session),u=Depends(current)):
    o,p=context(db,u,oid,part_id);row=order_comment(db,oid,cid,part_id)
    if not editable(row,u):raise HTTPException(403,'Можно редактировать свой комментарий')
    if row.deleted_at:raise HTTPException(422,'Комментарий удалён')
    check_version(row,body.version)
    if p and any(x.kind=='service' for x in body.refs):raise HTTPException(422,'Ссылки на услуги доступны в обсуждении ремонта')
    refs=references(db,o,body.refs,row.refs,p=p)
    if not body.body.strip() and not row.photo_ids and not refs:raise HTTPException(422,'Введите комментарий или приложите фото')
    old={'body':row.body,'refs':row.refs}
    if row.body!=body.body.strip() or row.refs!=refs:
        row.body=body.body.strip();row.refs=refs;row.edited_at=now()
        event(db,u,'comment.edited','order',oid,{'comment_id':row.id,'actor_name':u.name,'before':old,'after':{'body':row.body,'refs':refs}})
        send_notifications(db,o,u,row,previous=old['refs'],p=p)
        db.commit()
    return serialize(db,[row],u)[0]

@router.patch('/api/orders/{oid}/discussion/{cid}/pin')
def pin_comment(oid:int,cid:int,body:PinIn,part_id:int|None=None,db:Session=Depends(db_session),u=Depends(current)):
    context(db,u,oid,part_id);row=order_comment(db,oid,cid,part_id)
    if row.deleted_at:raise HTTPException(422,'Комментарий удалён')
    check_version(row,body.version)
    if row.pinned!=body.pinned:
        row.pinned=body.pinned;event(db,u,'comment.pinned' if row.pinned else 'comment.unpinned','order',oid,{'comment_id':row.id,'actor_name':u.name});db.commit()
    return serialize(db,[row],u)[0]

@router.delete('/api/orders/{oid}/discussion/{cid}')
def delete_comment(oid:int,cid:int,version:int,part_id:int|None=None,db:Session=Depends(db_session),u=Depends(current)):
    context(db,u,oid,part_id);row=order_comment(db,oid,cid,part_id)
    if not editable(row,u):raise HTTPException(403,'Можно удалить свой комментарий')
    check_version(row,version)
    if not row.deleted_at:
        row.deleted_at=now();row.pinned=False
        event(db,u,'comment.deleted','order',oid,{'comment_id':row.id,'actor_name':u.name,'before':{'body':row.body,'refs':row.refs,'photo_ids':row.photo_ids}})
        db.commit()
    return serialize(db,[row],u)[0]

class SubscribeIn(Strict):
    enabled:bool
class ReactionIn(Strict):
    kind:Literal['like','seen','done']
    enabled:bool
class ReadIn(Strict):
    through:int=Field(ge=0)

@router.put('/api/orders/{oid}/discussion/subscription')
def subscribe(oid:int,body:SubscribeIn,part_id:int|None=None,db:Session=Depends(db_session),u=Depends(current)):
    context(db,u,oid,part_id)
    key=scope_key(oid,part_id)
    row=db.get(DiscussionSubscription,(u.id,key))
    if row:row.enabled=body.enabled
    else:db.add(DiscussionSubscription(user_id=u.id,scope=key,enabled=body.enabled))
    try:db.commit()
    except IntegrityError:
        db.rollback()
        db.execute(update(DiscussionSubscription).where(DiscussionSubscription.user_id==u.id,DiscussionSubscription.scope==key).values(enabled=body.enabled));db.commit()
    return {'subscribed':body.enabled}

@router.post('/api/orders/{oid}/discussion/read')
def mark_read(oid:int,body:ReadIn,part_id:int|None=None,db:Session=Depends(db_session),u=Depends(current)):
    context(db,u,oid,part_id)
    db.execute(update(StaffNotification).where(StaffNotification.recipient_id==u.id,StaffNotification.order_id==oid,StaffNotification.part_id==part_id,StaffNotification.comment_id<=body.through,StaffNotification.read_at.is_(None)).values(read_at=now()))
    db.commit();return {'ok':True}

@router.put('/api/orders/{oid}/discussion/{cid}/reaction')
def react(oid:int,cid:int,body:ReactionIn,part_id:int|None=None,db:Session=Depends(db_session),u=Depends(current)):
    context(db,u,oid,part_id);row=order_comment(db,oid,cid,part_id)
    if row.deleted_at:raise HTTPException(422,'Комментарий удалён')
    key=(cid,u.id,body.kind);item=db.get(CommentReaction,key)
    if body.enabled and not item:
        db.add(CommentReaction(comment_id=cid,user_id=u.id,reaction=body.kind))
        try:db.flush()
        except IntegrityError:db.rollback();return serialize(db,[row],u)[0]
    elif not body.enabled and item:db.delete(item)
    else:return serialize(db,[row],u)[0]
    event(db,u,'comment.reaction','order',oid,{'comment_id':cid,'reaction':body.kind,'enabled':body.enabled,'actor_name':u.name})
    db.commit();return serialize(db,[row],u)[0]

@router.get('/api/orders/{oid}/discussion/{cid}/photo/{aid}')
def photo(oid:int,cid:int,aid:int,part_id:int|None=None,db:Session=Depends(db_session),u=Depends(current)):
    context(db,u,oid,part_id);row=order_comment(db,oid,cid,part_id)
    if row.deleted_at or aid not in row.photo_ids:raise HTTPException(404,'Фотография не найдена')
    a=get(db,Attachment,aid)
    if a.order_id!=oid or a.kind!='comment':raise HTTPException(404,'Фотография не найдена')
    return Response(a.data,media_type=a.mime,headers={'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff'})
