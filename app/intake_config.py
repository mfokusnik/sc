"""Server-validated intake fields, diagnostic terms and physical storage."""
from typing import Literal
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import json
from fastapi import APIRouter,Depends,HTTPException
from pydantic import Field,model_validator
from sqlalchemy import select,func,cast,String
from sqlalchemy.orm import Session
from .db import db_session
from .models import Order,OrderLine,PriceItem,User,Organization,now
from .domain import CATEGORIES,org,get,event,touch,check_version,lines
from .security import require
from .schemas import Strict,Version
from .operations import lock_org
from .intake_suggestions import phrases_for,DEFAULTS

router=APIRouter()
class ExtraField(Strict):
    key:str=Field(pattern=r'^[a-z0-9-]{1,36}$')
    label:str=Field(min_length=1,max_length=100)
    required:bool=False
    options:list[str]=Field(default_factory=list,max_length=30)
    kind:Literal['auto','text','textarea','number','boolean','date','datetime','select','multi']='auto'
    stage:Literal['intake','work','both']='both'
    active:bool=True
    default_value:str=Field(default='',max_length=1000)
    print_on_documents:bool=False
    searchable:bool=True
    show_in_journal:bool=False
    @model_validator(mode='after')
    def valid(self):
        if any(not x or len(x)>100 for x in self.options) or len(set(self.options))!=len(self.options):
            raise ValueError('Варианты должны быть уникальными и непустыми')
        if self.kind in ('select','multi') and not self.options:
            raise ValueError('Укажите варианты выбора')
        if self.default_value:
            normalize_extra(self.model_dump(),self.default_value)
        return self
class CategoryPolicy(Strict):
    diagnosis_price_id:int|None=Field(default=None,ge=1)
    diagnosis_conditional:bool=True
    fields:list[ExtraField]=Field(default_factory=list,max_length=40)
    quick_phrases:dict[Literal['issue','kit','condition'],list[str]]=Field(default_factory=dict,max_length=3)
    @model_validator(mode='after')
    def quick_valid(self):
        for items in self.quick_phrases.values():
            if len(items)>20 or any(not x.strip() or len(x)>120 for x in items) or len({x.casefold().strip() for x in items})!=len(items):
                raise ValueError('До 20 неповторяющихся фраз по 120 символов')
        return self
    @model_validator(mode='after')
    def unique(self):
        if len({f.key for f in self.fields})!=len(self.fields):raise ValueError('Повтор поля')
        return self
class Location(Strict):
    key:str=Field(pattern=r'^[a-z0-9-]{1,36}$')
    label:str=Field(min_length=1,max_length=120)
    active:bool=True
class PrintingPolicy(Strict):
    titles:dict[Literal['intake','estimate','completion'],str]=Field(default_factory=dict,max_length=3)
    label_width_mm:int=Field(default=58,ge=40,le=105)
    label_height_mm:int=Field(default=40,ge=25,le=100)
    show_serial:bool=True
    show_kit:bool=True
    show_condition:bool=True
    @model_validator(mode='after')
    def validate_titles(self):
        if any(not v or len(v)>100 for v in self.titles.values()):raise ValueError('Название документа должно содержать от 1 до 100 символов')
        return self
class IntakePolicy(Strict):
    categories:dict[str,CategoryPolicy]=Field(default_factory=dict,max_length=7)
    locations:list[Location]=Field(default_factory=list,max_length=150)
    printing:PrintingPolicy|None=None
def public_policy(db):
    o=org(db);result={}
    for k in CATEGORIES:
        rule=o.intake_policy.get(k,{})
        p=db.get(PriceItem,rule.get('diagnosis_price_id')) if rule.get('diagnosis_price_id') else None
        if p and (not p.active or p.category!=k or p.line_kind!='labor'):p=None
        result[k]={'fields':rule.get('fields',[]),'quick_phrases':phrases_for(k,rule),'diagnosis_fee':p.price if p else o.diagnosis_fee,
                   'diagnosis_conditional':rule.get('diagnosis_conditional',True),
                   'diagnosis_price_id':p.id if p else None,'diagnosis_title':p.title if p else ''}
    return result
def location_label(db,key):
    if not key:return ''
    return next((r['label'] for r in org(db).storage_locations if r['key']==key),key)
def validate_location(db,key):
    if key and not any(r['key']==key and r['active'] for r in org(db).storage_locations):
        raise HTTPException(422,'Место хранения недоступно')
def normalize_extra(field,value):
    """Canonical string storage keeps existing JSON rows and older installations compatible."""
    v=value.strip()
    kind=field.get('kind','auto')
    if kind=='auto':kind='select' if field.get('options') else 'text'
    if not v:return ''
    try:
        if kind=='number':
            number=Decimal(v.replace(',','.'))
            if not number.is_finite() or len(v)>50:raise ValueError()
        elif kind=='boolean':
            if v not in ('Да','Нет'):raise ValueError()
        elif kind=='date':v=date.fromisoformat(v).isoformat()
        elif kind=='datetime':v=datetime.fromisoformat(v).isoformat(timespec='minutes')
        elif kind=='select':
            if v not in field.get('options',[]):raise ValueError()
        elif kind=='multi':
            items=json.loads(v)
            if not isinstance(items,list) or not all(isinstance(x,str) and x in field.get('options',[]) for x in items):raise ValueError()
            v=json.dumps(list(dict.fromkeys(items)),ensure_ascii=False,separators=(',',':')) if items else ''
    except (ValueError,InvalidOperation,TypeError):
        raise ValueError('Некорректное значение: '+field['label'])
    if len(v)>1000:raise ValueError('Слишком длинное значение: '+field['label'])
    return v

def detail_display(row):
    if row.get('kind')=='multi':
        try:return ', '.join(json.loads(row['value']))
        except (ValueError,TypeError):pass
    return row.get('value','')

def extra_details(policy,values,previous=None):
    fields={f['key']:f for f in policy.get('fields',[]) if f.get('active',True)}
    if previous is None:
        fields={k:f for k,f in fields.items() if f.get('stage','both')!='work'}
    if set(values)-set(fields):raise HTTPException(422,'Настройки полей изменились. Обновите форму.')
    saved={f['key']:dict(f) for f in previous or []}
    for key,f in fields.items():
        if previous is not None and key not in values:continue
        raw=values.get(key,f.get('default_value',''))
        try:v=normalize_extra(f,raw)
        except ValueError as exc:raise HTTPException(422,str(exc)) from exc
        if previous is None and f.get('required') and not v:raise HTTPException(422,'Заполните поле: '+f['label'])
        if v:
            saved[key]={'key':key,'label':f['label'],'value':v,'kind':f.get('kind','auto')}
        else:saved.pop(key,None)
    return list(saved.values())

def extra_projection(policy,details):
    enabled={f['key'] for f in policy.get('fields',[]) if f.get('active',True) and f.get('searchable',True)}
    values={row['key']:detail_display(row) for row in details if row['key'] in enabled}
    return {'custom_values':values,'custom_search':' '.join(values.values())}

class ExtraPatch(Version):
    values:dict[str,str]=Field(max_length=40)
    @model_validator(mode='after')
    def bounds(self):
        if any(len(k)>36 or len(v)>1000 for k,v in self.values.items()):raise ValueError('Слишком длинное дополнительное поле')
        return self

@router.patch('/api/orders/{oid}/extra-fields')
def patch_extra(oid:int,body:ExtraPatch,db:Session=Depends(db_session),u=Depends(require('orders'))):
    o=get(db,Order,oid);check_version(o,body.version)
    policy=public_policy(db)[o.category]
    previous=o.intake_details or []
    revised=extra_details(policy,body.values,previous)
    if revised!=previous:
        o.intake_details=revised
        o.attributes={**o.attributes,**extra_projection(policy,revised)}
        touch(o);event(db,u,'order.extra_updated','order',oid,{'before':previous,'after':revised});db.commit()
    from .presentation import order_dict
    return order_dict(db,o,u,True)

@router.get('/api/intake-settings')
def settings_get(db:Session=Depends(db_session),u=Depends(require('forms'))):
    o=org(db)
    return {'categories':{k:v for k,v in o.intake_policy.items() if k in CATEGORIES},'printing':o.intake_policy.get('_printing',PrintingPolicy().model_dump()),'locations':o.storage_locations,'phrase_defaults':{k:phrases_for(k,{}) for k in CATEGORIES}}
@router.put('/api/intake-settings')
def settings_put(body:IntakePolicy,db:Session=Depends(db_session),u=Depends(require('forms'))):
    if set(body.categories)-set(CATEGORIES):raise HTTPException(422,'Неизвестная категория')
    if len({x.key for x in body.locations})!=len(body.locations) or len({x.label.casefold() for x in body.locations})!=len(body.locations):
        raise HTTPException(422,'Места хранения должны быть уникальными')
    o=lock_org(db)
    # Retain stable location identity; deactivate rather than erase existing references.
    if set(x['key'] for x in o.storage_locations)-{x.key for x in body.locations}:
        raise HTTPException(422,'Отключите старое место вместо удаления')
    for k,r in body.categories.items():
        if r.diagnosis_price_id:
            p=get(db,PriceItem,r.diagnosis_price_id)
            if not p.active or p.category!=k or p.line_kind!='labor':raise HTTPException(422,'Выберите активную работу той же категории')
    before=o.intake_policy
    revised={k:v.model_dump() for k,v in body.categories.items()}
    # Rebuild the search projection only for categories with changed search visibility.
    def searchable_keys(policy):
        return {f['key'] for f in policy.get('fields',[]) if f.get('active',True) and f.get('searchable',True)}
    for category in CATEGORIES:
        old=before.get(category,{})
        new=revised.get(category,{})
        if not searchable_keys(old) and not searchable_keys(new):continue
        for order in db.scalars(select(Order).where(Order.category==category,func.length(cast(Order.intake_details,String))>2).execution_options(yield_per=200)):
            projection=extra_projection(new,order.intake_details or [])
            if any(order.attributes.get(k)!=v for k,v in projection.items()):
                order.attributes={**order.attributes,**projection}
    revised['_printing']=body.printing.model_dump() if body.printing is not None else before.get('_printing',PrintingPolicy().model_dump())
    o.intake_policy=revised
    o.storage_locations=[x.model_dump() for x in body.locations]
    event(db,u,'intake.settings','organization',1,{'before':before,'after':revised});db.commit()
    return {'ok':True}
class MoveIn(Version):
    storage_key:str=Field(default='',max_length=36)
@router.patch('/api/orders/{oid}/storage')
def move(oid:int,body:MoveIn,db:Session=Depends(db_session),u=Depends(require('orders'))):
    o=get(db,Order,oid);check_version(o,body.version)
    if o.storage_key!=body.storage_key:
        validate_location(db,body.storage_key)
        if o.status=='issued' and body.storage_key:raise HTTPException(422,'Техника уже выдана')
        previous=location_label(db,o.storage_key);o.storage_key=body.storage_key
        touch(o);event(db,u,'storage.moved','order',oid,{'from':previous,'to':location_label(db,o.storage_key)})
        db.commit()
    return {'ok':True}
@router.get('/api/storage')
def storage(db:Session=Depends(db_session),u=Depends(require('orders'))):
    counts=dict(db.execute(select(Order.storage_key,func.count(Order.id)).where(Order.storage_key!='').group_by(Order.storage_key)).all())
    return [{'key':x['key'],'label':x['label'],'active':x['active'],'count':counts.get(x['key'],0)} for x in org(db).storage_locations]
@router.post('/api/orders/{oid}/diagnosis-line',status_code=201)
def diagnosis_line(oid:int,body:Version,db:Session=Depends(db_session),u=Depends(require('orders'))):
    o=get(db,Order,oid);check_version(o,body.version)
    if o.status in ('issued','cancelled') or o.paid_at:raise HTTPException(422,'Смета закрыта')
    if o.diagnosis_fee<=0:raise HTTPException(422,'Диагностика бесплатна')
    if any(x.is_diagnosis or (o.diagnosis_price_id and x.price_item_id==o.diagnosis_price_id) for x in lines(db,oid)):
        raise HTTPException(409,'Диагностика уже в смете')
    p=db.get(PriceItem,o.diagnosis_price_id) if o.diagnosis_price_id else None
    db.add(OrderLine(order_id=oid,price_item_id=p.id if p else None,title=o.diagnosis_title or 'Диагностика',
        qty=1,unit_price=o.diagnosis_fee,unit_cost=p.cost if p else 0,line_kind='labor',is_diagnosis=True))
    touch(o);event(db,u,'diagnosis.charged','order',oid,{'amount':o.diagnosis_fee});db.commit()
    from .presentation import order_dict
    return order_dict(db,o,u,True)

def release_storage(db,u,o):
    if o.storage_key:
        event(db,u,'storage.released','order',o.id,{'from':location_label(db,o.storage_key)})
        o.storage_key=''
