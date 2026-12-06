"""Reusable positions in the repair card, scoped to the order's category.

Do not expose client records, old comments, supplier links, retail prices as
purchase costs, or internal cost fields. Suggestions never mutate an order.
"""
from typing import Literal
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func, or_
from sqlalchemy.orm import Session
from .db import db_session
from .domain import get
from .models import Order, OrderLine, PartRequest, PriceItem
from .security import require
from .starter_catalog import item_templates

router=APIRouter(prefix='/api/orders')

def history_ids(model, order, words, *conditions, group_kind=False):
    query=select(func.max(model.id)).select_from(model).join(Order,Order.id==model.order_id).where(
        Order.category==order.category,Order.id!=order.id,Order.status!='cancelled',
        func.trim(model.title)!='',*conditions)
    for word in words:
        query=query.where(or_(func.lower(model.title).contains(word,autoescape=True),
                             func.lower(Order.device).contains(word,autoescape=True)))
    groups=[func.lower(func.trim(model.title))]
    if group_kind:groups.append(model.line_kind)
    return query.group_by(*groups).order_by(func.max(model.id).desc()).limit(12)

@router.get('/{oid}/item-suggestions')
def item_suggestions(oid:int,kind:Literal['line','part'],q:str=Query(default='',max_length=160),
                     db:Session=Depends(db_session),u=Depends(require('orders'))):
    order=get(db,Order,oid)
    words=q.strip().lower().split()[:10]
    if kind=='line':
        ids=history_ids(OrderLine,order,words,OrderLine.is_diagnosis==False,
                        OrderLine.rule_id.is_(None),group_kind=True)
        rows=db.execute(select(OrderLine,Order.device).join(Order,Order.id==OrderLine.order_id)
                        .where(OrderLine.id.in_(ids)).order_by(OrderLine.id.desc()))
        history=[
            {'id':line.id,'source':'line_history','title':line.title,'model':device,
             'line_kind':line.line_kind,'price':line.unit_price}
            for line,device in rows]
        known=[p.title for p in db.scalars(select(PriceItem).where(PriceItem.category==order.category,PriceItem.active==True))]
        return {'catalog':[],'history':history,'templates':item_templates(order.category,kind,q,[*known,*(r['title'] for r in history)])}
    catalog=[]
    for p in db.scalars(select(PriceItem).where(PriceItem.category==order.category,
                              PriceItem.active==True,PriceItem.line_kind=='part')
                              .order_by(PriceItem.title,PriceItem.id)):
        hay=' '.join([p.title,p.model,*p.aliases]).lower()
        if all(word in hay for word in words):
            catalog.append({'id':p.id,'source':'catalog_part','title':p.title,'model':p.model})
            if len(catalog)>=12:break
    ids=history_ids(PartRequest,order,words,PartRequest.status!='cancelled')
    rows=db.execute(select(PartRequest,Order.device).join(Order,Order.id==PartRequest.order_id)
                    .where(PartRequest.id.in_(ids)).order_by(PartRequest.id.desc()))
    history=[{'id':part.id,'source':'part_history','title':part.title,'model':device,
              'qty':part.qty,'price':part.actual if part.actual is not None else part.estimated,
              'actual':part.actual is not None}
             for part,device in rows]
    # Historical material lines can also supply a name, but their sale price
    # must not be treated as the purchasing estimate.
    material_ids=history_ids(OrderLine,order,words,OrderLine.line_kind=='part',
                             OrderLine.rule_id.is_(None),OrderLine.is_diagnosis==False)
    materials=db.execute(select(OrderLine,Order.device).join(Order,Order.id==OrderLine.order_id)
                         .where(OrderLine.id.in_(material_ids)).order_by(OrderLine.id.desc()))
    seen={p['title'].strip().casefold() for p in history}
    for line,device in materials:
        key=line.title.strip().casefold()
        if key not in seen:
            history.append({'id':line.id,'source':'material_history','title':line.title,'model':device})
            seen.add(key)
    return {'catalog':catalog,'history':history[:16],'templates':item_templates(order.category,kind,q,[r['title'] for r in catalog+history])}
