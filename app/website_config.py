"""Staff-only publication settings and customer link issuance."""
import os, re, secrets
from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session
from .db import db_session
from .models import CustomerTracking, Order, Client, PriceItem
from .domain import org, get, event, equipment_catalog
from .operations import lock_org
from .public_origin import normalize_origin
from .schemas import Strict
from .security import require

router=APIRouter()
TOKEN=re.compile(r'^[A-Za-z0-9_-]{22}$')

class WebsiteIn(Strict):
    headline:str=Field(default='',max_length=160)
    description:str=Field(default='',max_length=1000)
    hours:str=Field(default='',max_length=300)
    tracking:bool=False
    price_ids:list[int]=Field(default_factory=list,max_length=300)
    categories:list[str]=Field(default_factory=list,max_length=100)

def website_settings(db):
    return WebsiteIn.model_validate(org(db).intake_policy.get('_website',{}))

def site_origin():
    value=normalize_origin(os.getenv('SC_SITE_ORIGIN','').strip())
    return value if value and (value.startswith('https://') or re.fullmatch(r'http://(?:localhost|127\.0\.0\.1)(?::[0-9]+)?',value)) else None

def normalize_tracking_phone(value):
    if not isinstance(value,str) or len(value)>64 or not re.fullmatch(r'[+0-9\s().-]+',value):return None
    digits=re.sub(r'[^0-9]','',value)
    if len(digits)==10:return '7'+digits
    if len(digits)==11 and digits[0] in '78':return '7'+digits[1:]
    return None

def tracking_url(db,order_id,*,commit=True):
    cfg=website_settings(db); origin=site_origin()
    if not cfg.tracking or not origin:return None
    order=db.get(Order,order_id)
    client=db.get(Client,order.client_id) if order else None
    if not client or not normalize_tracking_phone(client.phone):return None
    row=db.get(CustomerTracking,order_id)
    if row is None:
        insert=pg_insert if db.bind.dialect.name=='postgresql' else sqlite_insert
        db.execute(insert(CustomerTracking).values(order_id=order_id,token=secrets.token_urlsafe(16),attempts=0).on_conflict_do_nothing(index_elements=['order_id']))
        row=db.get(CustomerTracking,order_id,populate_existing=True)
    url=origin+'/t/'+row.token
    if commit:db.commit()
    return url

def receipt_tracking(db,doc,layout,*,commit=True):
    if doc.kind!='intake' or layout and not layout.show_customer_tracking:return None
    return tracking_url(db,doc.order_id,commit=commit)

@router.get('/api/website-settings')
def read_settings(db:Session=Depends(db_session),u=Depends(require('settings'))):
    choices=[{'id':p.id,'title':p.title,'model':p.model,'price':p.price,'category':p.category} for p in db.scalars(select(PriceItem).where(PriceItem.active==True).order_by(PriceItem.category,PriceItem.title,PriceItem.id))]
    from .access import mail_config, mail_ready
    return {'settings':website_settings(db).model_dump(),'origin':site_origin(),'mail_configured':mail_ready(mail_config(db)),'prices':choices,'categories':[r for r in equipment_catalog(db) if r['active']]}

@router.put('/api/website-settings')
def save_settings(body:WebsiteIn,db:Session=Depends(db_session),u=Depends(require('settings'))):
    if body.tracking and not site_origin():raise HTTPException(422,'Сначала настройте SC_SITE_ORIGIN')
    if len(set(body.price_ids))!=len(body.price_ids) or len(set(body.categories))!=len(body.categories):raise HTTPException(422,'Уберите повторяющиеся позиции')
    o=lock_org(db)
    if set(body.categories)-{r['key'] for r in equipment_catalog(db) if r['active']}:raise HTTPException(422,'Выберите действующие категории')
    active=set(db.scalars(select(PriceItem.id).where(PriceItem.active==True,PriceItem.id.in_(body.price_ids))))
    if active!=set(body.price_ids):raise HTTPException(422,'Выберите действующие позиции прайса')
    o.intake_policy={**o.intake_policy,'_website':body.model_dump()}
    event(db,u,'website.settings','organization',o.id,{'tracking':body.tracking,'price_count':len(body.price_ids)})
    db.commit()
    return read_settings(db,u)

@router.post('/api/orders/{oid}/customer-link')
def customer_link(oid:int,db:Session=Depends(db_session),u=Depends(require('orders'))):
    get(db,Order,oid)
    url=tracking_url(db,oid)
    if not url:raise HTTPException(422,'Проверка ремонта выключена, адрес сайта не настроен или телефон клиента некорректен')
    return {'url':url}

@router.post('/api/orders/{oid}/customer-link/rotate')
def rotate_link(oid:int,db:Session=Depends(db_session),u=Depends(require('settings'))):
    get(db,Order,oid)
    if not tracking_url(db,oid,commit=False):raise HTTPException(422,'Проверка ремонта недоступна')
    row=db.get(CustomerTracking,oid)
    row.token=secrets.token_urlsafe(16);row.attempts=0;row.window_started=None
    event(db,u,'website.link_rotated','order',oid)
    db.commit()
    return {'url':site_origin()+'/t/'+row.token}
