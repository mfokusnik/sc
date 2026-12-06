"""Bounded intake lookups: exact indexed phone matching before broader search."""
import re
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import db_session
from .models import Client, Order
from .domain import phone_key, get
from .presentation import client_dict
from .security import require

router=APIRouter()

def phone_variants(phone):
    if not re.fullmatch(r'[+\d\s().-]+',phone.strip()):return []
    k=phone_key(phone)
    if not 10<=len(k)<=20:return []
    keys={k}
    if len(k)==10:keys.add('7'+k)
    if len(k)==11 and k.startswith('7'):keys.add(k[1:])
    return sorted(keys)

@router.get('/api/clients/phone-match')
def match_phone(q:str='',name:str='',db:Session=Depends(db_session),u=Depends(require('orders'))):
    keys=phone_variants(q[:60])
    if not keys:return {'items':[],'multiple':False,'complete':False}
    query=select(Client).where(Client.phone_key.in_(keys))
    multiple=db.scalar(select(query.with_only_columns(Client.id).offset(1).limit(1).exists()))
    if name.strip():
        query=query.where(func.lower(Client.name).contains(name.strip()[:100].lower(),autoescape=True))
    rows=list(db.scalars(query.order_by(Client.id.desc()).limit(9)))
    items=[client_dict(c) for c in rows[:8]]
    if multiple and items:
        ids=[item['id'] for item in items]
        ranked=select(Order.client_id,Order.device,func.row_number().over(partition_by=Order.client_id,order_by=(Order.created_at.desc(),Order.id.desc())).label('position')).where(Order.client_id.in_(ids)).subquery()
        latest=dict(db.execute(select(ranked.c.client_id,ranked.c.device).where(ranked.c.position==1)).all())
        for item in items:
            item['last_device']=latest.get(item['id'])
    return {'items':items,'multiple':bool(multiple),'more':len(rows)>8,'complete':True}

@router.get('/api/clients/name-match')
def match_name(q:str='',db:Session=Depends(db_session),u=Depends(require('orders'))):
    q=q.strip()[:100]
    if len(q)<3:return []
    return [client_dict(c) for c in db.scalars(select(Client).where(func.lower(Client.name).contains(q.lower(),autoescape=True)).order_by(Client.id.desc()).limit(8))]

def resolve_intake_client(db,client_id,name,phone):
    if client_id:return get(db,Client,client_id)
    key=phone_key(phone)
    if not 5<=len(key)<=20:raise HTTPException(422,'Укажите телефон клиента')
    keys=phone_variants(phone) or [key]
    matches=list(db.scalars(select(Client).where(Client.phone_key.in_(keys)).order_by(Client.id).limit(100)))
    if not name.strip():
        if len(matches)==1:return matches[0]
        raise HTTPException(422,'Выберите клиента или укажите имя')
    # Explicitly different people may share a phone. Reuse only an unambiguous same-name contact.
    name_key=' '.join(name.casefold().split())
    exact=[c for c in matches if ' '.join(c.name.casefold().split())==name_key]
    if len(exact)==1:return exact[0]
    if len(matches)==1 and matches[0].name=='Клиент без имени':
        matches[0].name=name;db.flush();return matches[0]
    if len(exact)>1 or len(matches)==100:raise HTTPException(409,'Выберите конкретного клиента из базы')
    c=Client(name=name,phone=phone,phone_key=key);db.add(c);db.flush()
    return c
