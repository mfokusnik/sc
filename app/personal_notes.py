"""Private notebook and bookmarks. No user-supplied owner, no notification side effects."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy import select, func, or_, update
from sqlalchemy.orm import Session
from .db import db_session
from .models import PersonalBookmark, PersonalNote, Order, Client, User, PriceItem, PartRequest, now
from .domain import get, order_number, check_version
from .schemas import Strict
from .security import current, can, require
from .collaboration import accessible

router=APIRouter(prefix='/api/personal')
Kind=Literal['order','client','staff','service','part']

class Reference(Strict):
    kind:Kind
    id:int=Field(gt=0)

class NoteIn(Strict):
    title:str=Field(default='',max_length=200)
    body:str=Field(default='',max_length=24000)
    refs:list[Reference]=Field(default_factory=list,max_length=40)
    pinned:bool=False
    done:bool=False

class NoteEdit(NoteIn):
    version:int=Field(ge=1)

def lock_owner(db,u):
    db.execute(update(User).where(User.id==u.id).values(id=User.id))

def order_ref(o):
    return {'kind':'order','id':o.id,'label':f'#{order_number(o)} · {o.device}','status':o.status,'category':o.category,'archived':o.archived}

def client_ref(c):return {'kind':'client','id':c.id,'label':c.name}
def staff_ref(u):return {'kind':'staff','id':u.id,'label':u.name,'active':u.active}
def service_ref(p):return {'kind':'service','id':p.id,'label':p.title,'model':p.model,'price':p.price,'active':p.active}
def part_ref(p):return {'kind':'part','id':p.id,'label':p.title,'order_id':p.order_id,'status':p.status}

def resolve_ref(db,u,kind,id):
    if kind in ('order','client','service') and not can(u,'orders'):return None
    if kind=='part':
        if not (can(u,'orders') or can(u,'buy')):return None
        p=db.get(PartRequest,id)
        if not p or p.status=='recommended' and not can(u,'orders'):return None
        return part_ref(p)
    model,render={'order':(Order,order_ref),'client':(Client,client_ref),'staff':(User,staff_ref),'service':(PriceItem,service_ref)}[kind]
    obj=db.get(model,id)
    return render(obj) if obj else None

def validate_refs(db,u,refs,old=()):
    previous={(r['kind'],r['id']) for r in old}
    result=[];seen=set()
    for ref in refs:
        key=(ref.kind,ref.id)
        if key in seen:continue
        if key not in previous and not resolve_ref(db,u,*key):
            raise HTTPException(422,'Объект недоступен для ссылки')
        result.append({'kind':ref.kind,'id':ref.id});seen.add(key)
    return result

def note_dict(db,u,n):
    refs=[resolve_ref(db,u,r['kind'],r['id']) or {**r,'label':'Объект недоступен','unavailable':True} for r in n.refs]
    return {'id':n.id,'title':n.title,'body':n.body,'refs':refs,'pinned':n.pinned,'done':n.done,'created_at':n.created_at,'updated_at':n.updated_at,'version':n.version}

def own_note(db,u,nid):
    row=db.get(PersonalNote,nid)
    if not row or row.user_id!=u.id:raise HTTPException(404,'Заметка не найдена')
    return row

@router.get('/bookmarks')
def bookmarks(db:Session=Depends(db_session),u=Depends(current)):
    if not can(u,'orders'):return []
    rows=db.execute(select(PersonalBookmark,Order).join(Order,Order.id==PersonalBookmark.order_id).where(PersonalBookmark.user_id==u.id).order_by(PersonalBookmark.created_at.desc(),PersonalBookmark.order_id.desc()))
    return [{**order_ref(o),'created_at':b.created_at} for b,o in rows]

@router.put('/bookmarks/{oid}')
def add_bookmark(oid:int,db:Session=Depends(db_session),u=Depends(require('orders'))):
    o=get(db,Order,oid);lock_owner(db,u)
    if not db.get(PersonalBookmark,(u.id,oid)):
        if db.scalar(select(func.count()).select_from(PersonalBookmark).where(PersonalBookmark.user_id==u.id))>=200:
            raise HTTPException(422,'Не более 200 закладок. Уберите ненужные.')
        db.add(PersonalBookmark(user_id=u.id,order_id=oid))
    db.commit();return order_ref(o)

@router.delete('/bookmarks/{oid}')
def remove_bookmark(oid:int,db:Session=Depends(db_session),u=Depends(current)):
    lock_owner(db,u);row=db.get(PersonalBookmark,(u.id,oid))
    if row:db.delete(row)
    db.commit();return {'ok':True}

@router.get('/references')
def search_refs(kind:Kind,q:str='',db:Session=Depends(db_session),u=Depends(current)):
    q=q.strip()[:100]
    if kind in ('order','client','service') and not can(u,'orders'):return []
    if kind=='part' and not (can(u,'orders') or can(u,'buy')):return []
    if kind=='order':
        from .main import order_search_filters,order_search_rank
        rows=db.scalars(select(Order).join(Client).where(*order_search_filters(q)).order_by(*order_search_rank(q),Order.id.desc()).limit(15))
        return [order_ref(o) for o in rows]
    def match(col):return func.lower(col).contains(q.lower(),autoescape=True)
    if kind=='client':
        return [client_ref(c) for c in db.scalars(select(Client).where(or_(match(Client.name),match(Client.phone),match(Client.phone_key))).order_by(Client.id.desc()).limit(15))]
    if kind=='staff':
        return [staff_ref(x) for x in db.scalars(select(User).where(or_(match(User.name),match(User.login))).order_by(User.active.desc(),User.name,User.id).limit(15))]
    if kind=='service':
        return [service_ref(p) for p in db.scalars(select(PriceItem).where(PriceItem.active==True,or_(match(PriceItem.title),match(PriceItem.model))).order_by(PriceItem.title,PriceItem.id).limit(15))]
    query=select(PartRequest).where(match(PartRequest.title))
    if not can(u,'orders'):query=query.where(PartRequest.status!='recommended')
    return [part_ref(p) for p in db.scalars(query.order_by(PartRequest.id.desc()).limit(15))]

@router.get('/notes')
def notes(db:Session=Depends(db_session),u=Depends(current)):
    return [note_dict(db,u,n) for n in db.scalars(select(PersonalNote).where(PersonalNote.user_id==u.id).order_by(PersonalNote.pinned.desc(),PersonalNote.done,PersonalNote.updated_at.desc(),PersonalNote.id.desc()).limit(500))]

def note_values(db,u,body,old=()):
    values=body.model_dump(exclude={'version','refs'})
    values['title']=body.title.strip();values['body']=body.body.strip()
    values['refs']=validate_refs(db,u,body.refs,old)
    if not (values['title'] or values['body'] or values['refs']):raise HTTPException(422,'Введите текст заметки или добавьте ссылку')
    return values

@router.post('/notes',status_code=201)
def create_note(body:NoteIn,db:Session=Depends(db_session),u=Depends(current)):
    lock_owner(db,u)
    if db.scalar(select(func.count()).select_from(PersonalNote).where(PersonalNote.user_id==u.id))>=500:
        raise HTTPException(422,'Не более 500 заметок. Удалите ненужные.')
    n=PersonalNote(user_id=u.id,**note_values(db,u,body));db.add(n);db.commit()
    return note_dict(db,u,n)

@router.put('/notes/{nid}')
def edit_note(nid:int,body:NoteEdit,db:Session=Depends(db_session),u=Depends(current)):
    n=own_note(db,u,nid);check_version(n,body.version)
    values=note_values(db,u,body,n.refs)
    for k,v in values.items():setattr(n,k,v)
    n.updated_at=now();db.commit()
    return note_dict(db,u,n)

@router.delete('/notes/{nid}')
def delete_note(nid:int,version:int,db:Session=Depends(db_session),u=Depends(current)):
    n=own_note(db,u,nid);check_version(n,version);db.delete(n);db.commit()
    return {'ok':True}
