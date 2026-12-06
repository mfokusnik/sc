"""Bounded, read-only suggestions for intake, not a separate device registry."""
from collections import Counter
import re
from typing import Literal
from fastapi import APIRouter,Depends,Query,HTTPException
from sqlalchemy import select,func,case
from pydantic import Field
from sqlalchemy.orm import Session
from .db import db_session
from .domain import CATEGORIES,org,order_number,warranty_until,category_labels,equipment_catalog
from .models import Order,Client,PriceItem,OrderLine
from .schemas import Strict
from .cartridge_models import model_candidate,search_key,exact_tariff_model
from .starter_catalog import model_suggestions,cartridge_suggestions
from .security import require
from .local_assist import category_candidates
from .search_index import device_key,postgres,similar_device
from .category_classifier import configured_prediction
from .device_library import suggestions as library_suggestions

router=APIRouter()
FIELDS=('issue','kit','condition')
COMMON_CONDITION=['Следы эксплуатации','Без видимых повреждений','Царапины','Потёртости','Сколы','Трещины корпуса','Вмятины','Следы вскрытия','Следы предыдущего ремонта','Следы попадания жидкости','Загрязнение','Отсутствуют винты','Новое оборудование','Б/у']
COMMON_REQUEST=['Требуется диагностика','Профилактическое обслуживание','Проверить после предыдущего ремонта']
DEFAULTS={
 'pc':{'issue':['Не включается','Нет изображения','Не загружается система','Самопроизвольно выключается','Сильно шумит','Медленно работает','Перегревается','Синий экран','Не видит накопитель','Не работают USB-разъёмы','Нет интернета','Установка ОС и программ','Модернизация','Замена накопителя','Чистка от пыли'], 'kit':['Системный блок','Кабель питания','Без кабелей','С монитором','С клавиатурой и мышью','С Wi-Fi адаптером']},
 'laptop':{'issue':['Не включается','Не заряжается','Нет изображения','Разбит экран','Перегревается','Не работает клавиатура','Медленно работает','Не загружается система','После попадания жидкости','Не работает тачпад','Повреждены петли','Сломан разъём питания','Не работает Wi-Fi','Быстро разряжается','Синий экран','Чистка от пыли','Замена накопителя'], 'kit':['Ноутбук без зарядного устройства','С блоком питания','С сумкой','С блоком питания и сумкой','С мышью','С док-станцией','Без аккумулятора']},
 'phone':{'issue':['Разбит экран','Не включается','Не заряжается','Быстро разряжается','Нет звука','Не работает сенсор','После попадания жидкости','Не работает камера','Не ловит сеть','Не работает микрофон','Перезагружается','Зависает на заставке','Не работает кнопка','Разбито заднее стекло','Замена аккумулятора','Замена стекла'], 'kit':['Без аксессуаров','С чехлом','С зарядным устройством','С SIM-картой','С защитным стеклом','С кабелем','С коробкой','Без SIM-карты']},
 'tablet':{'issue':['Разбит экран','Не включается','Не заряжается','Не работает сенсор','Быстро разряжается','Нет изображения','Зависает','Нет звука','Не работает Wi-Fi','После попадания жидкости','Не работает камера'], 'kit':['Без аксессуаров','С чехлом','С зарядным устройством','С кабелем','Со стилусом','С клавиатурой','С SIM-картой']},
 'printer':{'issue':['Не печатает','Заминает бумагу','Полосы при печати','Бледная печать','Не захватывает бумагу','Ошибка при включении','Не определяется компьютером','Не сканирует','Не видит картридж','Пачкает бумагу','Печатает пустые листы','Посторонний шум','Просыпается тонер','Не работает двусторонняя печать','Профилактика механизма'], 'kit':['Без кабелей','С кабелем питания','С картриджем','Без картриджа','С USB-кабелем','С лотком бумаги','С блоком питания']},
 'cartridge':{'issue':['Закончился тонер','Бледная печать','Полосы при печати','Просыпается тонер','Заправка','Восстановление картриджа','Не определяется принтером','Печатает с фоном','Повреждён корпус','Проверка качества печати'], 'kit':['Картридж','С упаковкой','Без упаковки','С защитной крышкой']},
 'other':{'issue':['Не включается','Работает нестабильно','Механическое повреждение','Не заряжается','Перегревается','Посторонний шум','Не работает кнопка','После попадания жидкости'], 'kit':['Без аксессуаров','С кабелем питания','С блоком питания','С комплектом кабелей','С пультом','С упаковкой']},
}
DEFAULTS.update({"tv":{"issue":["Не включается","Нет изображения, звук есть","Нет звука","Полосы на экране","Мигает подсветка","Не работает HDMI","Не ловит каналы","Зависает Smart TV"],"kit":["Без аксессуаров","С пультом","С ножками / подставкой","С кабелем питания"]},"navigation":{"issue":["Не включается","Не заряжается","Не находит спутники","Не работает сенсор","Зависает при запуске","Не видит карту памяти","Не записывает видео"],"kit":["Без аксессуаров","С автомобильным адаптером","С держателем","С картой памяти","С кабелем USB"]},"monitor":{"issue":["Не включается","Нет изображения","Мигает изображение","Полосы на экране","Нет подсветки","Не работает HDMI / DisplayPort"],"kit":["Без кабелей","С кабелем питания","С блоком питания","С подставкой","С видеокабелем"]},"console":{"issue":["Не включается","Нет изображения","Перегревается","Шумит","Не читает диски","Не подключается геймпад","Дрифт стиков","Не заряжается"],"kit":["Без аксессуаров","С геймпадом","С кабелем HDMI","С кабелем питания","С док-станцией"]},"audio":{"issue":["Нет звука","Хрипит звук","Не включается","Не заряжается","Не подключается Bluetooth","Не работает один канал"],"kit":["Без аксессуаров","С кабелем питания","С зарядным устройством","С пультом","С кейсом"]},"network":{"issue":["Не включается","Не работает Wi-Fi","Нет связи по LAN","Обрывается соединение","Не загружается","Не сохраняет настройки"],"kit":["Без аксессуаров","С блоком питания","С антеннами","С сетевым кабелем"]},"ups":{"issue":["Не включается","Не держит нагрузку","Не заряжает аккумулятор","Постоянно пищит","Не переключается на батарею","Нет выходного напряжения"],"kit":["Без кабелей","С кабелем питания","С аккумулятором","Без аккумулятора"]}})
for category,fields in DEFAULTS.items():
    fields['issue']=[*fields['issue'],*COMMON_REQUEST]
    fields['condition']=COMMON_CONDITION+({'phone':['Разбито стекло','Повреждён дисплей','Вздутие корпуса'], 'laptop':['Повреждены петли','Повреждена крышка','Отсутствуют клавиши'], 'printer':['Повреждён лоток','Следы тонера'], 'cartridge':['Следы тонера','Повреждён фотобарабан']}.get(category,[]))
def phrases_for(category,policy):
    custom=policy.get('quick_phrases') or {}
    defaults=DEFAULTS.get(category,DEFAULTS['other'])
    return {key:list(custom[key] if key in custom else defaults.get(key,COMMON_CONDITION)) for key in FIELDS}

def normalized(s):
    return ' '.join((s or '').strip().casefold().split())

def safe_model(s):
    # The model field is historical free text. Do not surface obvious personal
    # identifiers or credentials in shared suggestions; never read client notes.
    return (2<=len(s)<=160 and not re.search(r'[\r\n\t@]|\d{7,}|(?:\+?[78][\s().-]*)?(?:\d[\s().-]*){10,}|(?:парол|password|pin\s*[:=]|телефон\s*[:=]|imei\s*[:=]|s/n\s*[:=]|серийный номер)',s,re.I))

def cartridge_models(db,q):
    # Merge spellings and trailing delimiters from already-imported orders on read.
    # The original order descriptions remain untouched.
    counts=Counter()
    grouped=db.execute(select(Order.device,func.count(Order.id)).where(Order.category=='cartridge',func.length(Order.device).between(2,160)).group_by(Order.device).order_by(func.count(Order.id).desc(),Order.device).limit(5000))
    for raw,count in grouped:
        if safe_model(raw):
            value=model_candidate(raw)
            if value:counts[value]+=count
    aliases=set()
    for model,names in db.execute(select(PriceItem.model,PriceItem.aliases).where(PriceItem.category=='cartridge',PriceItem.active==True).limit(500)):
        if safe_model(model):
            value=model_candidate(model)
            if value:
                counts.setdefault(value,0)
                if q and exact_tariff_model(q,model,names):aliases.add(value)
    query=search_key(q)
    matches=[(v,n) for v,n in counts.items() if v in aliases or all(word in search_key(v) for word in query.split())]
    matches.sort(key=lambda item:(not search_key(item[0]).startswith(query),-item[1],item[0].casefold()))
    result=[{'value':v,'uses':n} for v,n in matches[:8]]
    # If an exact code has no historical or priced match, show a reference only.
    if len(result)<8 and (q or not result):
        configured=org(db).intake_policy.get('cartridge',{}).get('model_examples')
        seen={search_key(row['value']) for row in result}
        result.extend(row for row in cartridge_suggestions(q,configured) if search_key(row['value']) not in seen)
    return result[:8]

@router.get('/api/intake/models')
def models(category:str,q:str=Query(default='',max_length=240),db:Session=Depends(db_session),u=Depends(require('intake'))):
    if category not in category_labels(db):raise HTTPException(422,'Неизвестная категория')
    if category=='cartridge':return library_suggestions(db,category,q,cartridge_models(db,q))
    q=' '.join(q.strip().lower().split())
    if len(q)==1:return []
    key=device_key()
    filters=[Order.category==category,func.length(func.trim(Order.device)).between(2,160)]
    # Each term must match, so "lenovo t480" can find "Ноутбук Lenovo ThinkPad T480".
    if q:
        filters.extend(key.contains(word,autoescape=True) for word in q.split())
    prefix=case((key.startswith(q,autoescape=True),0),else_=1) if q else 0
    ranked=select(func.max(Order.id).label('latest'),func.count(Order.id).label('uses')).where(*filters).group_by(key)
    ranked=ranked.order_by(prefix,func.count(Order.id).desc(),func.max(Order.id).desc()) if q else ranked.order_by(func.count(Order.id).desc(),func.max(Order.id).desc())
    ranked=ranked.limit(40).subquery()
    # Reproduce ranking explicitly after joining representative spelling.
    order=[case((func.lower(func.trim(Order.device)).startswith(q,autoescape=True),0),else_=1)] if q else []
    rows=db.execute(select(Order.device,ranked.c.uses).join(ranked,Order.id==ranked.c.latest).order_by(*order,ranked.c.uses.desc(),ranked.c.latest.desc())).all()
    results=[];seen=set()
    for text,count in rows:
        text=text.strip();k=normalized(text)
        if k in seen or not safe_model(text):continue
        seen.add(k);results.append({'value':text,'uses':count})
        if len(results)==8:break
    if not results and postgres(db) and len(q)>=5 and re.search(r'[a-zа-яё]',q,re.I) and re.fullmatch(r'[\w .()+/-]+',q):
        # Fuzzy fallback only. Do not confuse numeric model variants.
        similar,quality=similar_device(q)
        rows=db.execute(select(Order.device,func.count(Order.id).label('uses'),quality.label('quality'))
            .where(Order.category==category,similar,quality>=0.45,func.length(Order.device).between(2,160))
            .group_by(Order.device).order_by(quality.desc(),func.count(Order.id).desc(),Order.device).limit(40)).all()
        for value,count,_ in rows:
            k=normalized(value)
            if k in seen or not safe_model(value):continue
            if re.findall(r'\d+',q)!=re.findall(r'\d+',value):continue
            seen.add(k);results.append({'value':value,'uses':count})
            if len(results)==8:break
    return library_suggestions(db,category,q,results or model_suggestions(category,q,org(db).intake_policy.get(category,{}).get('model_examples')))

@router.get('/api/intake/phrases')
def phrases(category:str,device:str=Query(default='',max_length=240),db:Session=Depends(db_session),u=Depends(require('intake'))):
    if category not in category_labels(db):raise HTTPException(422,'Неизвестная категория')
    values=phrases_for(category,org(db).intake_policy.get(category,{}))
    # Rank only known/administrator-approved phrases. No arbitrary historical
    # symptom, password, personal note, or condition text leaves this endpoint.
    if not device.strip():return values
    counts={k:Counter() for k in FIELDS}
    rows=db.execute(select(Order.issue,Order.kit,Order.condition).where(Order.category==category,func.lower(func.trim(Order.device))==device.strip().lower()).order_by(Order.id.desc()).limit(250)).all()
    for row in rows:
        for k,text in zip(FIELDS,row):
            for part in (text or '').split(';'):
                counts[k][normalized(part)]+=1
    return {k:sorted(v,key=lambda x:-counts[k][normalized(x)]) for k,v in values.items()}

@router.get('/api/intake/client-devices/{cid}')
def client_devices(cid:int,db:Session=Depends(db_session),u=Depends(require('intake'))):
    if not db.get(Client,cid):raise HTTPException(404,'Клиент не найден')
    result=[];seen=set()
    rows=db.scalars(select(Order).where(Order.client_id==cid).order_by(Order.id.desc()).limit(60))
    for o in rows:
        serial=str(o.attributes.get('serial_number') or '').strip()[:160]
        key=(o.category,normalized(o.device),normalized(serial))
        if key in seen:continue
        seen.add(key);result.append({'category':o.category,'device':o.device,'serial_number':serial})
        if len(result)==6:break
    return result


class DeviceHistoryIn(Strict):
    category: str
    serial_number: str = Field(max_length=160)
    exclude: int | None = Field(default=None, ge=1)

def usable_serial(value):
    serial=value.strip().lower()
    # Never guess identity from short, blank, or common placeholder identifiers.
    chars=[c for c in serial if c.isalnum()]
    return (len(chars)>=5 and len(set(chars))>=3 and
            not any(c in serial for c in '\r\n\t') and
            serial not in {'unknown','неизвестно','не указан','нет номера','без номера','отсутствует','12345','123456','123456789','1234567890','default','not available','to be filled by o.e.m.'})

@router.post('/api/intake/device-history')
def device_history(body:DeviceHistoryIn,db:Session=Depends(db_session),u=Depends(require('orders'))):
    if body.category not in category_labels(db):raise HTTPException(422,'Неизвестная категория')
    if not usable_serial(body.serial_number):return {'items':[],'limited':False,'usable':False}
    serial=body.serial_number.strip().lower()
    # Deliberately exact, preserving punctuation; identical serials may still
    # belong to different manufacturers. No automatic linking or owner lookup.
    filters=[Order.category==body.category,func.lower(func.trim(Order.attributes['serial_number'].as_string()))==serial]
    if body.exclude is not None:filters.append(Order.id!=body.exclude)
    rows=db.execute(select(Order.id,Order.series,Order.sequence,Order.device,Order.status,Order.archived,Order.created_at,Order.issued_on,Order.attributes['legacy_missing_intake'].as_boolean().label('missing_intake')).where(*filters).order_by(Order.id.desc()).limit(21)).all()
    items=[]
    for row in rows[:20]:
        # Prior owner, phone, complaint, diagnosis, attachments and notes are
        # intentionally omitted from this cross-client lookup.
        lines=db.execute(select(OrderLine.title,OrderLine.warranty_months).where(OrderLine.order_id==row.id).order_by(OrderLine.id).limit(12)).all()
        items.append({'id':row.id,'number':order_number(row),'device':row.device if safe_model(row.device) else '',
                      'status':row.status,'archived':row.archived,'created_at':None if row.missing_intake else row.created_at,
                      'issued_on':row.issued_on,'works':[{'title':title,'warranty_until':warranty_until(row.issued_on,months) if row.status=='issued' else None}
                                                        for title,months in lines if safe_model(title)]})
    return {'items':items,'limited':len(rows)>20,'usable':True}


@router.get('/api/intake/category-hint')
def category_hint(device:str=Query(default='',max_length=240),db:Session=Depends(db_session),u=Depends(require('intake'))):
    empty={'category':None,'source':None,'examples':0}
    device=device.strip()
    if not safe_model(device):return empty
    active={r['key'] for r in equipment_catalog(db) if r['active']}
    hints=[k for k in category_candidates(device) if k in active]
    if len(hints)>1:return empty
    if len(hints)==1:return {'category':hints[0],'source':'rule','examples':0}
    # A generic manufacturer is not a model. Infer from repeated exact
    # historical descriptions only when all matching categories agree.
    if not (any(c.isdigit() for c in device) and any(c.isalpha() for c in device)):
        return empty
    rows=db.execute(select(Order.category,func.count(Order.id))
        .where(func.lower(func.trim(Order.device))==device.lower())
        .group_by(Order.category)).all()
    if len(rows)==1 and rows[0][0] in active and rows[0][0]!='other' and rows[0][1]>=2:
        return {'category':rows[0][0],'source':'history','examples':rows[0][1]}
    if rows:return empty  # Never override ambiguous or insufficient exact history.
    prediction=configured_prediction(device)
    if prediction in active and prediction!='other':
        return {'category':prediction,'source':'classifier','examples':0}
    return empty
