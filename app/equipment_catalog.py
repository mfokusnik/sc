"""Organization-owned equipment category identities, including archived rows."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy.orm import Session
from .db import db_session
from .domain import CATEGORIES, org, event
from .operations import lock_org
from .security import require
from .schemas import Strict

router=APIRouter(prefix='/api/equipment-catalog')
ICONS=('device','desktop','laptop','phone','tablet','printer','package','tv','navigation','monitor','console','audio','network','ups','camera','watch','tools','power','other')
DEFAULT_ICONS={'pc':'desktop','laptop':'laptop','phone':'phone','tablet':'tablet','printer':'printer','cartridge':'package','tv':'tv','navigation':'navigation','monitor':'monitor','console':'console','audio':'audio','network':'network','ups':'ups','other':'other'}

def catalog_rows(policy):
    saved=policy.get('_equipment_catalog')
    defaults=[{'key':k,'label':v,'icon':DEFAULT_ICONS[k],'active':True} for k,v in CATEGORIES.items()]
    if saved is None:return defaults
    known={r['key'] for r in saved}
    return [*saved,*[r for r in defaults if r['key'] not in known]]

class CategoryIn(Strict):
    key:str=Field(pattern=r'^[a-z][a-z0-9-]{0,35}$')
    label:str=Field(min_length=1,max_length=100)
    icon:str=Field(default='device',max_length=30)
    active:bool=True

class CatalogIn(Strict):
    categories:list[CategoryIn]=Field(min_length=1,max_length=100)

@router.get('')
def read(db:Session=Depends(db_session),u=Depends(require('settings'))):
    return {'categories':catalog_rows(org(db).intake_policy),'icons':list(ICONS)}

@router.put('')
def save(body:CatalogIn,db:Session=Depends(db_session),u=Depends(require('settings'))):
    o=lock_org(db)
    old=catalog_rows(o.intake_policy)
    rows=[r.model_dump() for r in body.categories]
    for r in rows:r['label']=r['label'].strip()
    ids={r['key'] for r in rows}
    if len(ids)!=len(rows) or any(not r['label'] or r['icon'] not in ICONS or r['key'] in ('repair','all','auto') for r in rows):
        raise HTTPException(422,'Проверьте названия, идентификаторы и иконки')
    if len({r['label'].casefold() for r in rows if r['active']})!=sum(r['active'] for r in rows):
        raise HTTPException(422,'Названия активных категорий должны быть уникальными')
    rows.extend({**r,'active':False} for r in old if r['key'] not in ids)
    if len(rows)>100:raise HTTPException(422,'До 100 категорий с учётом архива')
    if not any(r['key']!='cartridge' and r['active'] for r in rows):raise HTTPException(422,'Оставьте хотя бы одну категорию ремонта')
    if not any(r['key']=='cartridge' and r['active'] for r in rows):raise HTTPException(422,'Категория картриджей обязательна')
    o.intake_policy={**o.intake_policy,'_equipment_catalog':rows}
    event(db,u,'equipment.catalog_updated','organization',1,{'before':old,'after':rows})
    db.commit()
    return {'categories':rows,'icons':list(ICONS)}
