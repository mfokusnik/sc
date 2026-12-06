"""Local, bounded Excel import. Dry run and atomic commit use the same validation."""
import hashlib, json, re
from datetime import date, datetime, time, timezone
from decimal import Decimal, InvalidOperation
from io import BytesIO
from zipfile import ZipFile, BadZipFile
from zoneinfo import ZoneInfo
from typing import Literal
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from openpyxl import load_workbook
from sqlalchemy import select
from sqlalchemy.orm import Session
from pydantic import Field, ValidationError
from .db import db_session
from .domain import CATEGORIES, STATUSES, phone_key, event, org, category_labels
from .models import Client, Order, OrderLine, LegacyImport, now
from .schemas import Strict
from .security import require

router=APIRouter(prefix='/api/import')
MAX_FILE=10*1024*1024
MAX_ROWS=20000
MAX_COLS=100
MAX_UNPACKED=80*1024*1024
FIELDS={
 'clients':{'external_id':'Старый ID клиента','name':'Имя клиента','phone':'Телефон'},
 'orders':{'external_id':'Старый номер заявки','name':'Имя клиента','phone':'Телефон','device':'Оборудование / модель','category':'Категория','issue':'Неисправность','status':'Статус','created_at':'Дата приёма','issued_on':'Дата выдачи','amount':'Стоимость ремонта, ₽','paid_at':'Дата оплаты','serial':'Серийный номер / IMEI','diagnosis':'Диагностика / выполненные работы','note':'Комментарий','warranty':'Гарантия, месяцев'}
}
REQUIRED={'clients':{'name','phone'},'orders':{'external_id','name','phone','device','status','created_at'}}
ALIASES={
 'external_id':['id','номер','номер заявки','номер заказа','старый номер','код','id клиента','id заказа','order id'],
 'name':['клиент','фио','имя','имя клиента','заказчик','customer','customer name'],
 'phone':['телефон','номер телефона','мобильный','phone','tel','контакт'],
 'device':['устройство','оборудование','модель','аппарат','техника','device','model'],
 'category':['категория','тип','тип устройства','category'],'issue':['неисправность','проблема','дефект','issue','жалоба'],
 'status':['статус','состояние','status'],'created_at':['дата приёма','дата приема','дата создания','дата','created','created_at'],
 'issued_on':['дата выдачи','выдан','issued_on'],'amount':['сумма','стоимость','итого','цена','total','amount'],
 'paid_at':['дата оплаты','paid_at'],'serial':['серийный номер','imei','serial','s/n'],
 'diagnosis':['диагностика','работы','результат','diagnosis'],'note':['комментарий','примечание','note'],'warranty':['гарантия','гарантия мес','warranty']}
def norm(x): return ' '.join(str(x).strip().casefold().replace('ё','е').split())
def digest(x): return hashlib.sha256(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),default=str).encode()).hexdigest()
def cell_text(x):
    if x is None:return ''
    if isinstance(x,datetime):return x.isoformat(sep=' ')
    if isinstance(x,date):return x.isoformat()
    if isinstance(x,float) and x.is_integer():return str(int(x))
    return str(x).strip()
def text(x,n,required=False):
    v=cell_text(x)
    if len(v)>n:raise ValueError('Значение слишком длинное')
    if required and not v:raise ValueError('Обязательное значение пустое')
    return v
async def workbook(file):
    if not (file.filename or '').lower().endswith('.xlsx'):
        raise HTTPException(422,'Выберите файл Excel .xlsx')
    raw=await file.read(MAX_FILE+1)
    if not raw or len(raw)>MAX_FILE:raise HTTPException(413,'Файл должен быть не больше 10 МБ')
    try:
        with ZipFile(BytesIO(raw)) as z:
            info=z.infolist()
            if len(info)>1000 or sum(i.file_size for i in info)>MAX_UNPACKED or any(i.flag_bits&1 for i in info):
                raise ValueError()
        book=load_workbook(BytesIO(raw),read_only=True,data_only=False,keep_links=False)
        return book,hashlib.sha256(raw).hexdigest()
    except Exception:
        raise HTTPException(422,'Не удалось безопасно прочитать книгу Excel')
def read_sheet(book,sheet,header_row):
    if sheet not in book.sheetnames:raise HTTPException(422,'Выберите лист')
    ws=book[sheet]
    if ws.max_column is None or ws.max_row is None or ws.max_column>MAX_COLS or ws.max_row-header_row>MAX_ROWS:
        raise HTTPException(422,'Не более 100 колонок и 20 000 строк данных на лист')
    if not 1<=header_row<=min(ws.max_row,50):raise HTTPException(422,'Некорректная строка заголовков')
    it=ws.iter_rows(min_row=header_row,max_col=ws.max_column)
    head=next(it,())
    headers=[{'key':str(i),'label':cell_text(c.value)[:150] or 'Колонка '+str(i+1)} for i,c in enumerate(head)]
    rows=[]
    for n,row in enumerate(it,header_row+1):
        if not any(c.value is not None and cell_text(c.value) for c in row):continue
        rows.append((n,tuple(c.value for c in row),{i for i,c in enumerate(row) if c.data_type in ('f','e')}))
    return headers,rows
@router.post('/inspect')
async def inspect(file:UploadFile=File(...),sheet:str=Form(''),header_row:int=Form(1),kind:Literal['clients','orders']=Form('orders'),db:Session=Depends(db_session),u=Depends(require('settings'))):
    book,_=await workbook(file)
    try:
        selected=sheet or book.sheetnames[0]
        headers,rows=read_sheet(book,selected,header_row)
        suggestions={}
        for field,label in FIELDS[kind].items():
            aliases={norm(v) for v in [field,label,*ALIASES.get(field,[])]}
            hits=[h['key'] for h in headers if norm(h['label']) in aliases]
            if len(hits)==1 and hits[0] not in suggestions.values():suggestions[field]=hits[0]
        values={}
        for h in headers:
            col=int(h['key']); unique=set()
            for _,row,_ in rows:
                v=cell_text(row[col])
                if v:unique.add(v[:150])
                if len(unique)>40:break
            values[h['key']]=sorted(unique) if len(unique)<=40 else None
        return {'sheets':book.sheetnames,'sheet':selected,'headers':headers,'fields':FIELDS[kind],
                'required':sorted(REQUIRED[kind]),'suggestions':suggestions,'count':len(rows),
                'sample':[[cell_text(x)[:150] for x in row] for _,row,_ in rows[:5]],
                'values':values,'categories':category_labels(db),'statuses':STATUSES}
    finally:book.close()

class ImportConfig(Strict):
    kind:Literal['clients','orders']
    source:str=Field(min_length=1,max_length=100)
    sheet:str=Field(min_length=1,max_length=100)
    header_row:int=Field(default=1,ge=1,le=50)
    mapping:dict[str,str]=Field(max_length=30)
    statuses:dict[str,str]=Field(default_factory=dict,max_length=40)
    categories:dict[str,str]=Field(default_factory=dict,max_length=40)
    token:str|None=None

def parse_date(x,tz,only_date=False):
    if x is None or cell_text(x)=='':return None
    if isinstance(x,datetime):d=x
    elif isinstance(x,date):d=datetime.combine(x,time.min)
    else:
        s=cell_text(x)
        try:d=datetime.fromisoformat(s)
        except ValueError:
            d=None
            for fmt in ('%d.%m.%Y %H:%M:%S','%d.%m.%Y %H:%M','%d.%m.%Y'):
                try:d=datetime.strptime(s,fmt);break
                except ValueError:pass
            if d is None:raise ValueError('Дата: используйте ДД.ММ.ГГГГ или ГГГГ-ММ-ДД')
    if not 1990<=d.year<=2100:raise ValueError('Дата вне допустимого диапазона')
    if d.tzinfo is None:d=d.replace(tzinfo=tz)
    return d.astimezone(tz).date() if only_date else d.astimezone(timezone.utc).replace(tzinfo=None)

def money(x):
    if cell_text(x)=='':return None
    try:
        d=Decimal(cell_text(x).replace(' ','').replace('\xa0','').replace(',','.'))*100
        if not d.is_finite() or d!=d.to_integral_value() or not 0<=d<=100000000:raise ValueError()
        return int(d)
    except (InvalidOperation,ValueError):raise ValueError('Некорректная сумма в рублях')
def code(value,custom,labels,default=None):
    s=cell_text(value)
    if not s and default:return default
    mapped=custom.get(s)
    if mapped in labels:return mapped
    for k,v in labels.items():
        if norm(s) in (norm(k),norm(v)):return k
    raise ValueError('Не сопоставлено значение: '+s[:100])
def parse_row(row,bad,cfg,tz,categories=None):
    def val(k):
        if k not in cfg.mapping:return None
        i=int(cfg.mapping[k])
        if i in bad:raise ValueError(FIELDS[cfg.kind][k]+': формула или ошибка Excel; вставьте значения')
        return row[i]
    name=text(val('name'),200,True); phone=text(val('phone'),50,True)
    key=phone_key(phone)
    if not 5<=len(key)<=20:raise ValueError('Некорректный телефон')
    external=text(val('external_id'),200,cfg.kind=='orders')
    if not external:external='contact:'+digest([norm(name),key])
    result={'external_id':external,'name':name,'phone':phone,'phone_key':key}
    if cfg.kind=='clients':return result
    created=parse_date(val('created_at'),tz)
    if created is None:raise ValueError('Укажите дату приёма')
    issued=parse_date(val('issued_on'),tz,True)
    paid=parse_date(val('paid_at'),tz)
    amount=money(val('amount'))
    status=code(val('status'),cfg.statuses,STATUSES)
    if issued and status!='issued':raise ValueError('Дата выдачи требует статуса «Выдано»')
    if issued and issued<created.replace(tzinfo=timezone.utc).astimezone(tz).date():raise ValueError('Дата выдачи раньше приёма')
    if paid and (paid<created or amount is None or amount<=0 or status=='cancelled'):raise ValueError('Дата оплаты требует положительной суммы, неотменённой заявки и даты не раньше приёма')
    warranty=text(val('warranty'),10)
    if warranty:
        if not warranty.isdigit() or not 1<=int(warranty)<=1200 or amount is None:raise ValueError('Гарантия: целые месяцы от 1 до 1200, с указанной стоимостью')
    result.update(device=text(val('device'),240,True),category=code(val('category'),cfg.categories,categories or CATEGORIES,'other'),
                  issue=text(val('issue'),4000),status=status,created_at=created,issued_on=issued,amount=amount,paid_at=paid,
                  serial=text(val('serial'),160),diagnosis=text(val('diagnosis'),8000),note=text(val('note'),8000),
                  warranty=int(warranty) if warranty else None)
    return result
def plan(db,cfg,headers,rows,file_hash):
    if set(cfg.mapping)-set(FIELDS[cfg.kind]) or not REQUIRED[cfg.kind]<=set(cfg.mapping):
        raise HTTPException(422,'Сопоставьте все обязательные поля')
    valid={h['key'] for h in headers}
    if not set(cfg.mapping.values())<=valid or len(set(cfg.mapping.values()))!=len(cfg.mapping):
        raise HTTPException(422,'Каждая выбранная колонка должна использоваться только один раз')
    source=norm(cfg.source)
    if not source:raise HTTPException(422,'Укажите источник данных')
    tz=ZoneInfo(org(db).timezone)
    old={x.external_id:x for x in db.scalars(select(LegacyImport).where(LegacyImport.source==source,LegacyImport.kind==cfg.kind))}
    contacts={}
    # Only candidate phone keys, not a wholesale copy of the client base.
    parsed=[];errors=[]
    def error(n,message):errors.append({'row':n,'message':message})
    for n,row,bad in rows:
        try:parsed.append((n,parse_row(row,bad,cfg,tz,category_labels(db))))
        except ValueError as e:error(n,str(e))
    keys={v['phone_key'] for _,v in parsed}
    for key_chunk in [list(keys)[i:i+500] for i in range(0,len(keys),500)]:
        for c in db.scalars(select(Client).where(Client.phone_key.in_(key_chunk))):
            contacts.setdefault((c.phone_key,norm(c.name)),[]).append(c.id)
    seen=set();new=[];skipped=0;sample=[];reused=0
    for n,v in parsed:
        ext=v['external_id'];fp=digest(v)
        if ext in seen:error(n,'Повтор старого номера в файле');continue
        seen.add(ext)
        if ext in old:
            if old[ext].fingerprint==fp:skipped+=1
            else:error(n,'Этот номер уже импортирован с другими данными; существующая запись не заменяется')
            continue
        matches=contacts.get((v['phone_key'],norm(v['name'])),[])
        if len(matches)>1:error(n,'Несколько совпадающих клиентов в базе; устраните неоднозначность');continue
        cid=matches[0] if matches else None
        if cid:reused+=1
        new.append((n,v,fp,cid))
        if len(sample)<10:sample.append({'row':n,'name':v['name'],'phone':v['phone'],'external_id':ext,'device':v.get('device',''),'status':v.get('status',''),'amount':v.get('amount'),'client_match':bool(cid)})
    token=digest([file_hash,cfg.model_dump(exclude={'token'}),org(db).timezone,[(n,fp,cid) for n,v,fp,cid in new],skipped,errors])
    return source,new,{'token':token,'rows':len(rows),'ready':len(new),'skipped':skipped,'reused':reused,'error_count':len(errors),'errors':errors[:100],'sample':sample}
@router.post('/run')
async def run(file:UploadFile=File(...),config:str=Form(...),commit:bool=Form(False),db:Session=Depends(db_session),u=Depends(require('settings'))):
    try:cfg=ImportConfig.model_validate_json(config)
    except ValidationError:raise HTTPException(422,'Некорректные настройки импорта')
    book,file_hash=await workbook(file)
    try:headers,rows=read_sheet(book,cfg.sheet,cfg.header_row)
    finally:book.close()
    source,new,result=plan(db,cfg,headers,rows,file_hash)
    if not commit:return result
    if result['error_count']:raise HTTPException(422,'Исправьте ошибки перед импортом')
    if cfg.token!=result['token']:raise HTTPException(409,'Данные изменились. Выполните проверку повторно.')
    created=0;clients={}
    for n,v,fp,cid in new:
        key=(v['phone_key'],norm(v['name']))
        c=clients.get(key) or (db.get(Client,cid) if cid else None)
        if not c:
            c=Client(name=v['name'],phone=v['phone'],phone_key=v['phone_key']);db.add(c);db.flush()
        clients[key]=c
        entity=c
        if cfg.kind=='orders':
            o=Order(client_id=c.id,created_by=u.id,category=v['category'],device=v['device'],issue=v['issue'],
                status=v['status'],diagnosis=v['diagnosis'],internal_note=v['note'],diagnosis_fee=0,diagnosis_conditional=False,
                created_at=v['created_at'],updated_at=now(),issued_on=v['issued_on'],paid_at=v['paid_at'],
                paid_total=v['amount'] if v['paid_at'] else None,
                attributes={'serial_number':v['serial'],'legacy_number':v['external_id'],'legacy_source':source})
            db.add(o);db.flush()
            if v['amount'] is not None:
                db.add(OrderLine(order_id=o.id,title='Ремонт из прежней базы',qty=1,unit_price=v['amount'],unit_cost=0,warranty_months=v['warranty']))
            event(db,u,'legacy.imported','order',o.id,{'source':source,'external_id':v['external_id']})
            entity=o
        db.add(LegacyImport(source=source,kind=cfg.kind,external_id=v['external_id'],fingerprint=fp,entity_id=entity.id,imported_by=u.id))
        created+=1
    event(db,u,'legacy.import_batch','organization',1,{'kind':cfg.kind,'source':source,'count':created,'skipped':result['skipped']})
    db.commit()
    return {**result,'imported':created}
