"""Fast intake and internal retail catalogue. No payment processing."""
from typing import Literal
from uuid import uuid4, UUID
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from pydantic import Field, field_validator
from .schemas import Strict
from .db import db_session
from .models import Client, Order, OrderLine, PriceItem, CatalogProduct, Document
from .security import require, can
from .public_origin import public_origin
from .domain import get, phone_key, event, check_version, create_document
from .presentation import fields, client_dict
from .documents import render
from .print_layouts import selected_layout
from .client_lookup import resolve_intake_client
from .operations import assign_number
from .domain import order_number
from .assignment import validate_assignee
from .cartridge_models import clean_model
from .intake_config import public_policy, extra_details, extra_projection, select_equipment_type, policy_for_type

router=APIRouter()

class RefillExtra(Strict):
    price_item_id:int|None=Field(default=None,ge=1)
    title:str=Field(min_length=1,max_length=200)
    qty:int=Field(default=1,ge=1,le=20)
    price:int=Field(ge=0,le=100000000)
    line_kind:Literal['labor','part','outsource','unclassified']='part'

class RefillRow(Strict):
    model:str=Field(min_length=1,max_length=240)
    equipment_type:str=Field(default='',max_length=36)
    quantity:int=Field(default=1,ge=1,le=20)
    service_id:int|None=Field(default=None,ge=1)
    price:int|None=Field(default=None,ge=0,le=100000000)
    price_override:bool=False
    extras:list[RefillExtra]=Field(default_factory=list,max_length=20)
    note:str=Field(default='',max_length=1000)
    extra_fields:dict[str,str]=Field(default_factory=dict,max_length=40)

    @field_validator('extra_fields')
    @classmethod
    def extra_size(cls,v):
        if any(len(k)>36 or len(x)>1000 for k,x in v.items()):raise ValueError('Слишком длинное дополнительное поле')
        return v

    @field_validator('model')
    @classmethod
    def normalize_model(cls,v):
        value=clean_model(v)
        if not value:raise ValueError('Укажите модель картриджа')
        return value

class RefillBatch(Strict):
    client_id:int|None=Field(default=None,ge=1)
    assignee_id:int|None=Field(default=None,ge=1)
    name:str=Field(default='',max_length=200)
    phone:str=Field(default='',max_length=50)
    rows:list[RefillRow]=Field(min_length=1,max_length=20)

@router.post('/api/cartridge-intake',status_code=201)
def cartridge_intake(body:RefillBatch,db:Session=Depends(db_session),u=Depends(require('intake'))):
    if sum(r.quantity for r in body.rows)>20:
        raise HTTPException(422,'Не более 20 картриджей за один приём')
    assignee=validate_assignee(db,body.assignee_id)
    from .collaboration import notify_staff
    # Resolve every tariff before writing anything; reject a stale quote.
    prepared=[]
    policy=public_policy(db)['cartridge']
    for row in body.rows:
        tariff=get(db,PriceItem,row.service_id) if row.service_id else None
        if tariff and (not tariff.active or tariff.category!='cartridge'):
            raise HTTPException(422,'Выберите действующую услугу заправки')
        if tariff and row.price!=tariff.price and not row.price_override:
            raise HTTPException(409,'Цена услуги изменилась. Выберите услугу заново.')
        extras=[]
        for extra in row.extras:
            item=get(db,PriceItem,extra.price_item_id) if extra.price_item_id else None
            if item and (not item.active or item.category!='cartridge'):
                raise HTTPException(422,'Дополнительная позиция недоступна')
            extras.append((extra,item))
        equipment=select_equipment_type(policy,row.equipment_type)
        prepared.append((row,tariff,extra_details(policy_for_type(policy,row.equipment_type),row.extra_fields),equipment,extras))
    c=resolve_intake_client(db,body.client_id,body.name,body.phone)
    batch=str(uuid4()); result=[]
    for row,tariff,details,equipment,extras in prepared:
        for _ in range(row.quantity):
            title=tariff.title if tariff else ('Обслуживание фотобарабана' if row.equipment_type=='drum' else 'Обслуживание расходника' if row.equipment_type in ('ink','other') else 'Заправка')
            o=Order(client_id=c.id,created_by=u.id,assignee_id=body.assignee_id,category='cartridge',device=row.model,
                    issue=title+(' · '+row.note if row.note else ''),
                    attributes={'intake_kind':'refill','cartridge_batch':batch,**extra_projection(policy,details),**({'_equipment_type':{'key':equipment['key'],'label':equipment['label']}} if equipment else {})},
                    intake_details=details,
                    diagnosis_fee=0,diagnosis_conditional=False)
            assign_number(db,o);db.add(o);db.flush()
            if row.price is not None:
                db.add(OrderLine(order_id=o.id,price_item_id=tariff.id if tariff else None,
                    title=title,qty=1,unit_price=row.price,unit_cost=tariff.cost if tariff else 0,line_kind=tariff.line_kind if tariff else ('labor' if title=='Заправка' else 'unclassified')))
                db.flush()
            for extra,item in extras:
                db.add(OrderLine(order_id=o.id,price_item_id=item.id if item else None,
                    title=item.title if item else extra.title,qty=extra.qty,unit_price=extra.price,
                    unit_cost=item.cost if item else 0,line_kind=item.line_kind if item else extra.line_kind))
            db.flush()
            event(db,u,'order.created','order',o.id,{'intake_kind':'refill','batch':batch})
            if assignee:
                event(db,u,'order.updated','order',o.id,{'assignee_id':[None,assignee.id]})
                notify_staff(db,u,{assignee.id},o,'order_assigned','Назначена заправка: '+o.device)
            if tariff and row.price is not None and row.price!=tariff.price:
                event(db,u,'line.price_override','order',o.id,{'title':title,'catalog_price':tariff.price,'unit_price':row.price})
            for extra,item in extras:
                event(db,u,'line.added','order',o.id,{'title':item.title if item else extra.title,'qty':extra.qty,'unit_price':extra.price})
            doc=create_document(db,o,'intake',u)
            result.append({'id':o.id,'number':order_number(o),'device':o.device,'assignee_id':o.assignee_id,'assignee_name':assignee.name if assignee else None,'service':title,'price':None if row.price is None else row.price+sum(x.qty*x.price for x,_ in extras),'known_price':(row.price or 0)+sum(x.qty*x.price for x,_ in extras),'document_id':doc.id})
    db.commit()
    return {'batch_id':batch,'client':client_dict(c),'orders':result}

@router.get('/print/cartridges/{batch_id}',response_class=HTMLResponse)
def print_batch(batch_id:UUID,request:Request,db:Session=Depends(db_session),u=Depends(require('orders'))):
    docs=list(db.scalars(select(Document).join(Order,Order.id==Document.order_id)
        .where(Order.attributes['cartridge_batch'].as_string()==str(batch_id),
               Document.kind=='intake',Document.revision==1).order_by(Order.id)))
    if not docs: raise HTTPException(404,'Приём не найден')
    origin=public_origin(request)
    layout=selected_layout(db,request.query_params.get('template'),'intake')
    from .website_config import receipt_tracking
    pages=[render(d,origin,layout=layout,customer_url=receipt_tracking(db,d,layout,commit=False)) for d in docs]
    db.commit()
    # Each original receipt remains an immutable snapshot. Print them in one browser tab.
    head=pages[0].split('</head>',1)[0]
    head+='<style>@media print{.paper:not(:last-child){break-after:page}}</style></head>'
    bodies=['<main class="paper">'+p.split('<main class="paper">',1)[1].split('</main>',1)[0]+'</main>' for p in pages]
    auto='<script>window.addEventListener("load",()=>window.print());</script>' if request.query_params.get('auto')=='1' else ''
    return HTMLResponse(head+'<body><header class="screenbar"><b>Квитанции о приёме</b><button onclick="window.print()">Печать</button></header>'+''.join(bodies)+auto+'</body></html>')

class ProductIn(Strict):
    title:str=Field(min_length=1,max_length=240)
    category:str=Field(default='',max_length=100)
    sku:str=Field(default='',max_length=100)
    condition:Literal['new','used']='new'
    description:str=Field(default='',max_length=3000)
    location:str=Field(default='',max_length=100)
    price:int=Field(ge=0,le=100000000)
    quantity:int=Field(default=1,ge=0,le=100000)
    active:bool=True

class ProductPatch(ProductIn):
    version:int=Field(ge=1)

def product_dict(p):
    return fields(p,'id','title','category','sku','condition','description','location','price','quantity','active','version')

def product_data(body):
    data=body.model_dump(exclude={'version'})
    data['search_key']=' '.join(data[k] for k in ('title','category','sku','description')).casefold()
    return data

@router.get('/api/showcase')
def showcase(q:str='',condition:Literal['','new','used']='',availability:Literal['available','all','out','archived']='available',
             offset:int=0,limit:int=50,db:Session=Depends(db_session),u=Depends(require('orders'))):
    if availability=='archived' and not can(u,'pricing'): raise HTTPException(403,'Недостаточно прав')
    filters=[CatalogProduct.active==(availability!='archived')]
    if availability=='available': filters.append(CatalogProduct.quantity>0)
    if availability=='out': filters.append(CatalogProduct.quantity==0)
    if condition: filters.append(CatalogProduct.condition==condition)
    for term in q.strip().casefold()[:200].split(): filters.append(CatalogProduct.search_key.contains(term,autoescape=True))
    rows=db.scalars(select(CatalogProduct).where(*filters).order_by(CatalogProduct.title,CatalogProduct.id)
                    .offset(max(0,offset)).limit(min(100,max(1,limit))))
    return {'items':[product_dict(p) for p in rows],'total':db.scalar(select(func.count(CatalogProduct.id)).where(*filters))}

@router.post('/api/showcase',status_code=201)
def product_create(body:ProductIn,db:Session=Depends(db_session),u=Depends(require('pricing'))):
    p=CatalogProduct(**product_data(body));db.add(p);db.flush()
    event(db,u,'product.created','product',p.id,{'price':p.price,'quantity':p.quantity})
    db.commit();return product_dict(p)

@router.put('/api/showcase/{pid}')
def product_update(pid:int,body:ProductPatch,db:Session=Depends(db_session),u=Depends(require('pricing'))):
    p=get(db,CatalogProduct,pid);check_version(p,body.version)
    old={'price':p.price,'quantity':p.quantity,'active':p.active}
    for k,v in product_data(body).items():setattr(p,k,v)
    p.version+=1
    event(db,u,'product.updated','product',p.id,{'before':old,'after':{'price':p.price,'quantity':p.quantity,'active':p.active}})
    db.commit();return product_dict(p)
