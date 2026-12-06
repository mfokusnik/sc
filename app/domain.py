import re, json
from calendar import monthrange
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo
from sqlalchemy import select, func
from fastapi import HTTPException
from .models import *
from .security import sha

CATEGORIES={'pc':'Компьютер','laptop':'Ноутбук','phone':'Телефон','tablet':'Планшет','printer':'Принтер','cartridge':'Картридж','tv':'Телевизор','navigation':'Навигатор','monitor':'Монитор','console':'Игровая приставка','audio':'Аудиотехника','network':'Сетевое оборудование','ups':'ИБП','other':'Другое'}
STATUSES={'received':'Принято','diagnostics':'Диагностика','approval':'Согласование','repair':'В ремонте','waiting_parts':'Ждёт запчасти','outsource':'Аутсорс','ready':'Готово','issued':'Выдано','cancelled':'Отказ'}
TRANSITIONS={'received':['diagnostics','cancelled'],'diagnostics':['approval','repair','waiting_parts','ready','cancelled'],'approval':['repair','waiting_parts','ready','cancelled'],'repair':['waiting_parts','approval','ready','cancelled'],'waiting_parts':['repair','diagnostics','cancelled'],'ready':['issued','repair'],'issued':[],'cancelled':[],'outsource':[]}
def order_transitions(order):
    # Operational status is a correctable fact; financial and warranty rules are separate.
    return [status for status in STATUSES if status!=order.status]

PART_STATUSES={'recommended':'Рекомендовано','requested':'Запрошено','approved':'Согласовано','ordered':'Заказано','purchased':'Куплено','delivered':'Доставлено','cancelled':'Отменено'}
PART_TRANSITIONS={'recommended':['requested','cancelled'],'requested':['approved','cancelled'],'approved':['ordered','purchased','cancelled'],'ordered':['purchased','cancelled'],'purchased':['delivered'],'delivered':[],'cancelled':[]}
DOC_KINDS={'intake':'Квитанция о приёме','estimate':'Смета ремонта','completion':'Акт выполненных работ'}

def phone_key(s):
    digits=re.sub(r'\D','',s)
    if len(digits)==11 and digits.startswith('8'): digits='7'+digits[1:]
    return digits

def get(db,cls,id):
    item=db.get(cls,id)
    if item is None: raise HTTPException(404,'Запись не найдена')
    return item

def event(db,user,kind,entity,id,detail=None): db.add(AuditEvent(user_id=user.id,kind=kind,entity=entity,entity_id=id,detail=detail or {}))
def check_version(obj,version):
    if obj.version!=version: raise HTTPException(409,'Запись уже изменена другим сотрудником. Обновите данные.')
def touch(order): order.updated_at=now(); order.version+=1

def org(db): return get(db,Organization,1)

def equipment_catalog(db):
    from .equipment_catalog import catalog_rows
    return catalog_rows(org(db).intake_policy)

def category_labels(db):
    return {r['key']:r['label'] for r in equipment_catalog(db)}

def validate_category(db,key,active=False):
    row=next((r for r in equipment_catalog(db) if r['key']==key),None)
    if not row or active and not row['active']:raise HTTPException(422,'Категория оборудования недоступна')
    return row
def status_labels(db):
    custom=org(db).status_labels or {}
    return {k:custom.get(k,v) for k,v in STATUSES.items()}
def business_date(db): return datetime.now(timezone.utc).astimezone(ZoneInfo(org(db).timezone)).date().isoformat()
def order_number(o):return f'{o.series}-{o.sequence:06d}' if o.series and o.sequence else f'{o.id:06d}'
def lines(db,oid): return list(db.scalars(select(OrderLine).where(OrderLine.order_id==oid).order_by(OrderLine.id)))
def total_for(items): return sum(x.qty*x.unit_price-x.discount for x in items)
def applicable(rule,category,total,date):
    return rule.active and (not rule.category or rule.category==category) and (not rule.starts or rule.starts<=date) and (not rule.ends or rule.ends>=date) and total>=rule.min_total

def warranty_until(issued_on, months):
    if not issued_on or months is None: return None
    year, month0 = divmod(issued_on.year * 12 + issued_on.month - 1 + months, 12)
    month = month0 + 1
    return date(year, month, min(issued_on.day, monthrange(year, month)[1])).isoformat()

def public_snapshot(db,order,kind,revision,actor):
    c=get(db,Client,order.client_id); o=org(db)
    refill=order.attributes.get('intake_kind')=='refill'
    items=[] if kind=='intake' and not refill else [{'title':x.title,'qty':x.qty,'unit_price':x.unit_price,'discount':x.discount,'total':x.qty*x.unit_price-x.discount,'warranty_months':x.warranty_months,'warranty_until':warranty_until(order.issued_on,x.warranty_months)} for x in lines(db,order.id)]
    from .intake_config import detail_display
    equipment=order.attributes.get('_equipment_type') or {}
    printable={f['key']:f for f in o.intake_policy.get(order.category,{}).get('fields',[]) if f.get('active',True) and f.get('print_on_documents',False) and (not f.get('equipment_types') or equipment.get('key') in f['equipment_types'])}
    saved={x['key']:x for x in (order.intake_details or [])}
    extras=[{'label':f['label'],'value':detail_display(saved[key])} for key,f in printable.items() if key in saved]
    from .order_payments import summary
    all_lines=lines(db,order.id)
    payment=summary(db,order,total_for(all_lines),bool(all_lines))
    return {'payment':payment,'print_options':o.intake_policy.get('_printing',{}),'extra_fields':extras,'schema':1,'intake_kind':'refill' if refill else 'repair','order_id':order.id,'order_number':order_number(order),'kind':kind,'revision':revision,'issued_at':now().isoformat()+'Z','local_date':business_date(db),'employee':actor.name,'organization':{k:getattr(o,k) for k in ('name','inn','ogrn','address','phone','terms')},'client':{'name':c.name,'phone':c.phone},'category':equipment.get('label') or category_labels(db).get(order.category,order.category),'device':order.device,'serial_number':order.attributes.get('serial_number',''),'issue':order.issue,'kit':order.kit,'condition':order.condition,'diagnosis_fee':order.diagnosis_fee,'diagnosis_conditional':order.diagnosis_conditional,'diagnosis':order.diagnosis if kind!='intake' else '', 'lines':items,'total':sum(x['total'] for x in items),'paid':(order.paid_at is not None or order.attributes.get('legacy_payment_state')=='paid') if kind=='completion' else None,'paid_total':order.paid_total if kind=='completion' else None,'issued_on':order.issued_on.isoformat() if order.issued_on else None,'return_order_id':order.return_order_id}

def create_document(db,order,kind,actor):
    last=db.scalar(select(func.max(Document.revision)).where(Document.order_id==order.id,Document.kind==kind)) or 0
    snap=public_snapshot(db,order,kind,last+1,actor)
    digest=sha(json.dumps(snap,ensure_ascii=False,sort_keys=True,separators=(',',':')))
    doc=Document(order_id=order.id,kind=kind,revision=last+1,snapshot=snap,digest=digest,created_by=actor.id)
    db.add(doc); db.flush(); event(db,actor,'document.created','document',doc.id,{'order_id':order.id,'kind':kind,'revision':doc.revision}); return doc
