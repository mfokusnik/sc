"""Staff-only publication settings and customer link issuance."""
import os, re, secrets
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session
from .db import db_session
from .models import CustomerTracking, Order, Client, PriceItem
from .domain import org, get, event, equipment_catalog
from .operations import lock_org
from .public_origin import customer_origin, normalize_origin
from .schemas import Strict
from .security import require

router=APIRouter()
TOKEN=re.compile(r'^[A-Za-z0-9_-]{22}$')

class WebsiteIn(Strict):
    headline:str=Field(default='',max_length=160)
    description:str=Field(default='',max_length=1000)
    hours:str=Field(default='',max_length=300)
    public_url:str=Field(default='',max_length=300)
    tracking:bool=False
    seo_title:str=Field(default='',max_length=160)
    seo_description:str=Field(default='',max_length=320)
    seo_keywords:str=Field(default='',max_length=500)
    seo_city:str=Field(default='',max_length=100)
    seo_index:bool=True
    seo_image:Literal['hero','logo']='hero'
    seo_google_verification:str=Field(default='',max_length=200,pattern=r'^[A-Za-z0-9_-]*$')
    seo_yandex_verification:str=Field(default='',max_length=200,pattern=r'^[A-Za-z0-9_-]*$')
    # "all" is the zero-configuration mode: publish every active, priced item
    # and let the owner hide exceptions. "selected" preserves older allow-lists.
    price_mode:Literal['all','selected']='selected'
    price_ids:list[int]=Field(default_factory=list,max_length=300)
    excluded_price_ids:list[int]=Field(default_factory=list,max_length=300)
    categories:list[str]=Field(default_factory=list,max_length=100)

DEFAULT_HEADLINE='Ремонт техники и обслуживание оргтехники'
DEFAULT_DESCRIPTION=('Диагностируем компьютеры, ноутбуки, смартфоны, принтеры и другую технику. '
                     'Объясняем, что требует ремонта, согласуем стоимость и только после этого приступаем к работе.')

def website_settings(db):
    raw=(org(db).intake_policy or {}).get('_website')
    categories=[r['key'] for r in equipment_catalog(db) if r['active']]
    if not raw:
        return WebsiteIn(
            headline=DEFAULT_HEADLINE,
            description=DEFAULT_DESCRIPTION,
            tracking=False,
            price_mode='all',
            categories=categories,
        )
    raw=dict(raw)
    if raw.get('headline')=='Ремонт техники с понятными условиями':raw['headline']=DEFAULT_HEADLINE
    # Older editor versions stored empty selections even when the owner had
    # never configured publication. Treat that blank state as "publish all".
    if 'price_mode' not in raw:
        configured=any((raw.get('price_ids'),raw.get('categories'),raw.get('headline'),raw.get('description'),raw.get('hours'),raw.get('tracking')))
        raw['price_mode']='selected' if configured else 'all'
        # Preserve an intentionally empty category list, except when selected
        # prices need category groups to remain visible on the public page.
        if not raw.get('categories') and (not configured or raw.get('price_ids')):
            raw['categories']=categories
        if not raw.get('headline'):
            raw['headline']=DEFAULT_HEADLINE
        if not raw.get('description'):
            raw['description']=DEFAULT_DESCRIPTION
        if 'tracking' not in raw:
            raw['tracking']=False
    return WebsiteIn.model_validate(raw)

def seo_metadata(o,cfg,categories):
    brand=o.brand_name or o.name
    city=cfg.seo_city.strip()
    title=cfg.seo_title.strip() or ('Ремонт техники'+(' — '+city if city else '')+' | '+brand)
    text=' '.join((cfg.description or DEFAULT_DESCRIPTION).split())
    description=cfg.seo_description.strip() or (text[:180].rsplit(' ',1)[0]+'…' if len(text)>180 else text)
    keywords=cfg.seo_keywords.strip() or ', '.join(dict.fromkeys(['ремонт техники',brand,*[categories[k] for k in cfg.categories if k in categories],*([city] if city else [])]))[:500]
    return {'title':title,'description':description,'keywords':keywords}

def normalize_tracking_phone(value):
    if not isinstance(value,str) or len(value)>64 or not re.fullmatch(r'[+0-9\s().-]+',value):return None
    digits=re.sub(r'[^0-9]','',value)
    if len(digits)==10:return '7'+digits
    if len(digits)==11 and digits[0] in '78':return '7'+digits[1:]
    return None

def tracking_url(db,order_id,*,origin='',commit=True):
    cfg=website_settings(db)
    if not cfg.tracking or not origin:return None
    order=db.get(Order,order_id)
    client=db.get(Client,order.client_id) if order else None
    if not client or not normalize_tracking_phone(client.phone):return None
    row=db.get(CustomerTracking,order_id)
    if row is None:
        insert=pg_insert if db.bind.dialect.name=='postgresql' else sqlite_insert
        db.execute(insert(CustomerTracking).values(order_id=order_id,token=secrets.token_urlsafe(16),attempts=0).on_conflict_do_nothing(index_elements=['order_id']))
        row=db.get(CustomerTracking,order_id,populate_existing=True)
    url=origin.rstrip('/')+'/t/'+row.token
    if commit:db.commit()
    return url

def receipt_tracking(db,doc,layout,*,origin='',commit=True):
    if doc.kind!='intake' or layout and not layout.show_customer_tracking:return None
    return tracking_url(db,doc.order_id,origin=origin,commit=commit)

@router.get('/api/website-settings')
def read_settings(request:Request,db:Session=Depends(db_session),u=Depends(require('settings'))):
    choices=[{'id':p.id,'title':p.title,'model':p.model,'price':p.price,'category':p.category} for p in db.scalars(select(PriceItem).where(PriceItem.active==True,PriceItem.price>0).order_by(PriceItem.category,PriceItem.title,PriceItem.id))]
    from .access import mail_config, mail_ready
    cfg=website_settings(db);o=org(db)
    seo=seo_metadata(o,cfg,{r['key']:r['label'] for r in equipment_catalog(db) if r['active']})
    return {'seo_effective':seo,'managed_proxy':bool(os.getenv('SC_PROXY_ADMIN')),'settings':website_settings(db).model_dump(),'origin':customer_origin(request,website_settings(db).public_url),'mail_configured':mail_ready(mail_config(db)),'prices':choices,'categories':[r for r in equipment_catalog(db) if r['active']]}

@router.put('/api/website-settings')
def save_settings(body:WebsiteIn,request:Request,db:Session=Depends(db_session),u=Depends(require('settings'))):
    o=lock_org(db)
    if os.getenv('SC_PROXY_ADMIN'):
        # The active proxy owns the external address, not an older editor form.
        body.public_url=website_settings(db).public_url
    if body.public_url:
        normalized=normalize_origin(body.public_url.strip())
        if not normalized:raise HTTPException(422,'Введите адрес сайта с http:// или https://, без пути и параметров')
        body.public_url=normalized
    if (len(set(body.price_ids))!=len(body.price_ids)
        or len(set(body.excluded_price_ids))!=len(body.excluded_price_ids)
        or len(set(body.categories))!=len(body.categories)):
        raise HTTPException(422,'Уберите повторяющиеся позиции')
    if set(body.categories)-{r['key'] for r in equipment_catalog(db) if r['active']}:
        raise HTTPException(422,'Выберите действующие категории')
    requested=body.excluded_price_ids if body.price_mode=='all' else body.price_ids
    active=set(db.scalars(select(PriceItem.id).where(
        PriceItem.active==True,PriceItem.price>0,PriceItem.id.in_(requested)
    )))
    if active!=set(requested):
        raise HTTPException(422,'Выберите действующие позиции прайса')
    all_rows=list(db.execute(select(PriceItem.id,PriceItem.category).where(PriceItem.active==True,PriceItem.price>0)))
    selected_ids=set(body.price_ids)
    excluded_ids=set(body.excluded_price_ids)
    if body.price_mode=='all':
        published_count=sum(1 for row in all_rows if row.category in body.categories and row.id not in excluded_ids)
    else:
        published_count=sum(1 for row in all_rows if row.category in body.categories and row.id in selected_ids)
    o.intake_policy={**o.intake_policy,'_website':body.model_dump()}
    event(db,u,'website.settings','organization',o.id,{'tracking':body.tracking,'price_count':published_count,'price_mode':body.price_mode})
    db.commit()
    return read_settings(request,db,u)

@router.post('/api/orders/{oid}/customer-link')
def customer_link(oid:int,request:Request,db:Session=Depends(db_session),u=Depends(require('orders'))):
    get(db,Order,oid)
    url=tracking_url(db,oid,origin=customer_origin(request,website_settings(db).public_url))
    if not url:raise HTTPException(422,'Проверьте публикацию сайта, настройку проверки ремонта и номер телефона клиента')
    return {'url':url}

@router.post('/api/orders/{oid}/customer-link/rotate')
def rotate_link(oid:int,request:Request,db:Session=Depends(db_session),u=Depends(require('settings'))):
    get(db,Order,oid)
    if not tracking_url(db,oid,origin=customer_origin(request,website_settings(db).public_url),commit=False):raise HTTPException(422,'Проверка ремонта недоступна')
    row=db.get(CustomerTracking,oid)
    row.token=secrets.token_urlsafe(16);row.attempts=0;row.window_started=None
    event(db,u,'website.link_rotated','order',oid)
    db.commit()
    return {'url':customer_origin(request,website_settings(db).public_url)+'/t/'+row.token}
