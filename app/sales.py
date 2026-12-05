"""Recorded retail sale, not a fiscal register. Immutable customer document."""
from datetime import date
from html import escape
from uuid import UUID
from fastapi import APIRouter,Depends,HTTPException
from fastapi.responses import HTMLResponse
from pydantic import Field
from sqlalchemy import select,func,or_
from sqlalchemy.orm import Session
from .db import db_session
from .models import RetailSale,CatalogProduct,Client
from .schemas import Version
from .domain import get,check_version,event,org,business_date,warranty_until,phone_key
from .security import require
from .presentation import fields
from .client_lookup import resolve_intake_client

router=APIRouter()
class SaleIn(Version):
    request_key:UUID
    client_id:int|None=None
    name:str=Field(default='',max_length=200)
    phone:str=Field(default='',max_length=50)
    quantity:int=Field(ge=1,le=1000)
    unit_price:int=Field(ge=0,le=100000000)
    serial:str=Field(default='',max_length=160)
    warranty_months:int|None=Field(default=None,ge=1,le=1200)

def sale_dict(s):
    return {**fields(s,'id','product_id','client_id','created_at','sold_on','quantity','unit_price','serial','warranty_months'),
        'number':f'П-{s.id:06d}','total':s.quantity*s.unit_price,'snapshot':s.snapshot,
        'warranty_until':warranty_until(s.sold_on,s.warranty_months)}

@router.post('/api/showcase/{pid}/sales',status_code=201)
def sell(pid:int,body:SaleIn,db:Session=Depends(db_session),u=Depends(require('orders'))):
    existing=db.scalar(select(RetailSale).where(RetailSale.request_key==str(body.request_key)))
    if existing:
        if existing.product_id!=pid or existing.created_by!=u.id:raise HTTPException(409,'Повторный ключ операции')
        return sale_dict(existing)
    p=get(db,CatalogProduct,pid);check_version(p,body.version)
    if not p.active or p.quantity<body.quantity:raise HTTPException(409,'Товар недоступен в указанном количестве')
    if body.serial.strip() and body.quantity!=1:raise HTTPException(422,'Товар с серийным номером оформляйте по одному экземпляру')
    c=resolve_intake_client(db,body.client_id,body.name,body.phone)
    sold=date.fromisoformat(business_date(db))
    s=RetailSale(product_id=p.id,client_id=c.id,created_by=u.id,sold_on=sold,serial=body.serial.strip(),quantity=body.quantity,
        unit_price=body.unit_price,warranty_months=body.warranty_months,request_key=str(body.request_key),
        snapshot={'organization':fields(org(db),'name','inn','ogrn','address','phone'),'client':fields(c,'name','phone'),
        'product':fields(p,'title','condition','sku','description'),'employee':u.name,'paid':True})
    p.quantity-=body.quantity;p.version+=1;db.add(s);db.flush()
    event(db,u,'retail.sold','product',pid,{'sale_id':s.id,'quantity':s.quantity,'total':s.quantity*s.unit_price})
    db.commit();return sale_dict(s)

@router.get('/api/sales')
def sales(q:str='',client_id:int|None=None,offset:int=0,limit:int=50,db:Session=Depends(db_session),u=Depends(require('orders'))):
    filters=[]
    if client_id:filters.append(RetailSale.client_id==client_id)
    term=q.strip()[:160]
    if term:
        like=term.lower()
        conditions=[func.lower(RetailSale.serial).contains(like,autoescape=True),
            func.lower(RetailSale.snapshot['product']['title'].as_string()).contains(like,autoescape=True),
            func.lower(Client.name).contains(like,autoescape=True)]
        if (digits:=phone_key(term)):conditions.append(Client.phone_key.contains(digits,autoescape=True))
        n=term.upper().removeprefix('П-').removeprefix('P-')
        if n.isdigit() and len(n)<=9:conditions.append(RetailSale.id==int(n))
        filters.append(or_(*conditions))
    query=select(RetailSale).join(Client,Client.id==RetailSale.client_id).where(*filters)
    count=db.scalar(select(func.count()).select_from(query.subquery()))
    rows=db.scalars(query.order_by(RetailSale.id.desc()).offset(max(0,offset)).limit(min(100,max(1,limit))))
    return {'items':[sale_dict(s) for s in rows],'total':count}

@router.get('/api/sales/{sid}')
def sale_get(sid:int,db:Session=Depends(db_session),u=Depends(require('orders'))):
    return sale_dict(get(db,RetailSale,sid))

@router.get('/print/sale/{sid}',response_class=HTMLResponse)
def print_sale(sid:int,auto:int=0,db:Session=Depends(db_session),u=Depends(require('orders'))):
    s=sale_dict(get(db,RetailSale,sid));snap=s['snapshot'];o=snap['organization'];p=snap['product'];c=snap['client']
    e=lambda x:escape(str(x if x is not None else ''))
    rub=lambda n:f'{n/100:,.2f}'.replace(',',' ').replace('.',',')+' ₽'
    warranty=(f'{s["warranty_months"]} мес., до {s["warranty_until"]}' if s['warranty_months'] is not None else 'Срок дополнительной гарантии не указан')
    script='<script>window.addEventListener("load",()=>window.print())</script>' if auto else ''
    return HTMLResponse(f'''<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Документ продажи {e(s['number'])}</title><style>
    *{{box-sizing:border-box}}body{{font:14px/1.5 Arial,sans-serif;background:#eef0f2;color:#20242a;margin:0}}main{{max-width:760px;background:white;padding:40px;margin:24px auto}}h1{{font-size:22px;margin:0}}h2{{font-size:20px;border-bottom:1px solid #aaa;padding-bottom:10px}}table{{width:100%;border-collapse:collapse}}td,th{{padding:9px 6px;border-bottom:1px solid #ccc;text-align:left;overflow-wrap:anywhere}}.total{{text-align:right;font-size:20px;font-weight:bold}}header{{padding:12px;text-align:right}}button{{font:inherit;padding:9px 16px}}p{{overflow-wrap:anywhere}}@media(max-width:600px){{main{{margin:0;padding:18px}}}}@media print{{body{{background:white}}main{{margin:0;padding:0}}header{{display:none}}}}</style></head><body><header><button onclick="window.print()">Печать</button></header><main>
    <h1>{e(o['name'])}</h1><p>{e(o['address'])} · {e(o['phone'])}<br>ИНН {e(o['inn'])} · ОГРН {e(o['ogrn'])}</p>
    <h2>Документ продажи № {e(s['number'])}</h2><p>Дата: {e(s['sold_on'].strftime('%d.%m.%Y'))}<br>Покупатель: {e(c['name'])}</p>
    <table><thead><tr><th>Товар</th><th>Кол.</th><th>Цена</th><th>Сумма</th></tr></thead><tbody><tr><td>{e(p['title'])} · {'новый' if p['condition']=='new' else 'б/у'}<br>{e(p['sku'])}<br>{e(s['serial'])}</td><td>{s['quantity']}</td><td>{rub(s['unit_price'])}</td><td>{rub(s['total'])}</td></tr></tbody></table>
    <p class="total">Оплачено: {rub(s['total'])}</p><h2>Гарантия</h2><p>{e(warranty)}.</p><p>Указанный срок не ограничивает права покупателя, предусмотренные законом.</p>
    <p>Сотрудник: {e(snap['employee'])} __________________</p><p>Документ подтверждает запись о продаже в сервисе, не является фискальным кассовым чеком.</p></main>{script}</body></html>''')
