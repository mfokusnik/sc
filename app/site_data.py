"""Public projections; PostgreSQL views are the only read access to SC orders."""
from sqlalchemy import MetaData,Table,Column,Integer,String,DateTime,JSON,LargeBinary,BigInteger,select
from .models import Organization,PriceItem,Order,Client,CustomerTracking
from .website_config import WebsiteIn, DEFAULT_HEADLINE, DEFAULT_DESCRIPTION
from .equipment_catalog import catalog_rows

metadata=MetaData()
org_view=Table('sc_site_organization',metadata,Column('id',Integer),Column('name',String),Column('brand_name',String),Column('brand_icon',LargeBinary),Column('accent',String),Column('inn',String),Column('ogrn',String),Column('address',String),Column('phone',String),Column('intake_policy',JSON))
price_view=Table('sc_site_prices',metadata,Column('id',Integer),Column('category',String),Column('title',String),Column('model',String),Column('price',BigInteger),Column('line_kind',String))
order_view=Table('sc_site_orders',metadata,Column('id',Integer),Column('series',String),Column('sequence',Integer),Column('device',String),Column('status',String),Column('client_id',Integer),Column('created_at',DateTime),Column('updated_at',DateTime),Column('phone',String),Column('token',String))

def organization(db):
    if db.bind.dialect.name=='postgresql':
        return db.execute(select(org_view).where(org_view.c.id==1)).first()
    return db.execute(select(Organization.id,Organization.name,Organization.brand_name,Organization.brand_icon,Organization.accent,Organization.inn,Organization.ogrn,Organization.address,Organization.phone,Organization.intake_policy).where(Organization.id==1)).first()

def settings(db):
    o=organization(db)
    raw=(o.intake_policy or {}).get('_website') or {}
    if not raw:
        return WebsiteIn(
            headline=DEFAULT_HEADLINE,
            description=DEFAULT_DESCRIPTION,
            tracking=False,
            price_mode='all',
            categories=[r['key'] for r in catalog_rows(o.intake_policy or {}) if r['active']],
        )
    raw=dict(raw)
    if raw.get('headline')=='Ремонт техники с понятными условиями':raw['headline']=DEFAULT_HEADLINE
    # Older editor versions stored empty selections even when publication had
    # never been configured. Make those installations useful without a setup chore.
    if 'price_mode' not in raw:
        raw=dict(raw)
        configured=any((raw.get('price_ids'),raw.get('categories'),raw.get('headline'),raw.get('description'),raw.get('hours'),raw.get('tracking')))
        raw['price_mode']='selected' if configured else 'all'
        # Preserve an intentionally empty category list, except when selected
        # prices need category groups to remain visible on the public page.
        if not raw.get('categories') and (not configured or raw.get('price_ids')):
            raw['categories']=[r['key'] for r in catalog_rows(o.intake_policy or {}) if r['active']]
        if not raw.get('headline'):
            raw['headline']=DEFAULT_HEADLINE
        if not raw.get('description'):
            raw['description']=DEFAULT_DESCRIPTION
        if 'tracking' not in raw:
            raw['tracking']=False
    return WebsiteIn.model_validate(raw)

def categories(o):
    return {r['key']:r['label'] for r in catalog_rows(o.intake_policy or {}) if r['active']}

def prices(db,cfg,category_keys):
    keys=list(category_keys)
    if not keys:return []
    if db.bind.dialect.name=='postgresql':
        p=price_view.c
        return list(db.execute(select(price_view).where(p.category.in_(keys)).order_by(p.category,p.title,p.id)))
    query=select(PriceItem.id,PriceItem.category,PriceItem.title,PriceItem.model,PriceItem.price,PriceItem.line_kind).where(
        PriceItem.active==True,PriceItem.price>0,PriceItem.category.in_(keys)
    )
    if cfg.price_mode=='all':
        if cfg.excluded_price_ids:
            query=query.where(~PriceItem.id.in_(cfg.excluded_price_ids))
    else:
        if not cfg.price_ids:return []
        query=query.where(PriceItem.id.in_(cfg.price_ids))
    return list(db.execute(query.order_by(PriceItem.category,PriceItem.title,PriceItem.id)))

def tracked_orders(db):
    if db.bind.dialect.name=='postgresql':return order_view
    return select(Order.id,Order.series,Order.sequence,Order.device,Order.status,Order.client_id,Order.created_at,Order.updated_at,Client.phone,CustomerTracking.token).join(CustomerTracking,CustomerTracking.order_id==Order.id).join(Client,Client.id==Order.client_id).subquery()
