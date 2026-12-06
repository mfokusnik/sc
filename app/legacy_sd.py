"""Known Service Desk HTML export. Never render imported HTML or infer payment."""
from html.parser import HTMLParser
from datetime import datetime,timezone
from collections import Counter,defaultdict
from zoneinfo import ZoneInfo
import hashlib,re,secrets
from fastapi import APIRouter,Depends,UploadFile,File,Form,HTTPException
from pydantic import Field,ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import db_session
from .models import User,Client,Order,OrderLine,LegacyImport,now
from .security import require
from .domain import phone_key,org,event,STATUSES,status_labels
from .legacy_import import digest,norm,money
from .schemas import Strict
router=APIRouter(prefix='/api/import/service-desk')
HEAD=['ID','Дата','Техника','S/N','Неисправность','Комплектация','Внешний вид','Телефоны','Статус','Приёмщик','Мастер','Выполненные работы','Дата','Дата закрытия','Сумма']
DEFAULT={'Закрыта':'issued','Выполнен':'ready','В работе':'repair','Outsource':'outsource','Ожидает запчастей':'waiting_parts','Принят':'received','На согласовании':'approval'}
class TableParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.depth=0;self.row=None;self.cell=None;self.rows=[];self.finished=False;self.ignore=0
    def end_cell(self):
        if self.cell is not None and self.row is not None:self.row.append(''.join(self.cell).strip());self.cell=None
    def end_row(self):
        self.end_cell()
        if self.row:self.rows.append(self.row)
        self.row=None
        if len(self.rows)>20001:raise ValueError('Не более 20 000 заявок')
    def handle_starttag(self,tag,attrs):
        if tag in ('script','style'):self.ignore+=1
        if self.finished:return
        if tag=='table':self.depth+=1
        if self.depth!=1:return
        if tag=='tr':self.end_row();self.row=[]
        elif tag in ('td','th') and self.row is not None:self.end_cell();self.cell=[]
        elif tag=='br' and self.cell is not None:self.cell.append('\n')
    def handle_endtag(self,tag):
        if tag in ('script','style'):self.ignore=max(0,self.ignore-1)
        if self.finished:return
        if self.depth==1:
            if tag in ('td','th'):self.end_cell()
            elif tag=='tr':self.end_row()
            elif tag=='table':self.end_row();self.finished=True
        if tag=='table':self.depth=max(0,self.depth-1)
    def handle_data(self,data):
        if not self.ignore and self.cell is not None:
            self.cell.append(data)
async def read(file):
    raw=await file.read(10*1024*1024+1)
    if len(raw)>10*1024*1024:raise HTTPException(413,'Максимум 10 МБ')
    try:
        p=TableParser();p.feed(raw.decode('utf-8-sig'));p.close();p.end_row()
        if not p.rows or [norm(x) for x in p.rows[0]]!=[norm(x) for x in HEAD]:raise ValueError('Формат таблицы не совпадает с выгрузкой Service Desk')
        if any(len(r)!=15 for r in p.rows[1:]):raise ValueError('Нарушена структура строк')
        return p.rows[1:],hashlib.sha256(raw).hexdigest()
    except (UnicodeError,ValueError) as e:raise HTTPException(422,str(e))
def person_key(name):
    return ' '.join(sorted(norm(name).split()))
def people(rows):
    names=defaultdict(set)
    for r in rows:
        for raw in r[9:11]:
            for name in re.split(r'[,/;]+',raw):
                name=' '.join(name.split())
                if name and norm(name) not in ('не назначено','нет','-') and len(name)<=160:names[person_key(name)].add(name)
    return {k:sorted(v,key=lambda s:(not s[:1].isupper(),s))[0] for k,v in names.items()}
def suggest(raw):
    if not raw.strip() or norm(raw) in ('не назначено','нет','-') or re.search(r'[,/;]',raw):return ''
    return person_key(raw)
def date_value(raw,tz):
    for fmt in ('%Y-%m-%d','%d-%m-%Y','%d.%m.%Y','%d,%m,%Y'):
        try:
            d=datetime.strptime(raw.strip(),fmt)
            if 1990<=d.year<=2100:return d.replace(tzinfo=tz).astimezone(timezone.utc).replace(tzinfo=None)
        except ValueError:pass
    return None
def phone_values(raw):
    # Do not concatenate two distinct numbers into a false phone key.
    result=[]
    for part in re.split(r'[/,;\n]+',raw):
        m=re.search(r'(?:\+?[78][\s().-]*)?\d(?:[\d\s().-]*\d)?',part)
        if m:
            s=m.group().strip();k=phone_key(s)
            if len(k)==10:k='7'+k
            if 5<=len(k)<=11 and k not in [x[0] for x in result]:result.append((k,s))
    return result
def category(device):
    d=norm(device)
    for prefix,k in [('ноутбук','laptop'),('нетбук','laptop'),('телефон','phone'),('смартфон','phone'),('планшет','tablet'),('мфу','printer'),('принтер','printer'),('картридж','cartridge'),('телевизор','tv'),('навигатор','navigation'),('видеорегистратор','navigation'),('монитор','monitor'),('игровая приставка','console'),('геймпад','console'),('наушники','audio'),('саундбар','audio'),('роутер','network'),('маршрутизатор','network'),('ибп','ups'),('бесперебойник','ups'),('сб ','pc'),('системный блок','pc'),('компьютер','pc'),('пк ','pc')]:
        if d.startswith(prefix):return k
    return 'other'
class Config(Strict):
    source:str=Field(min_length=1,max_length=100)
    statuses:dict[str,str]=Field(max_length=100)
    staff:dict[str,str]=Field(default_factory=dict,max_length=300)
    accounts:dict[str,str]=Field(default_factory=dict,max_length=300)
    closed_as_paid:bool=False
    token:str|None=None

def describe(db,rows):
    names=people(rows);existing=list(db.scalars(select(User).order_by(User.name)))
    options=[{'value':'','label':'Не назначать'}]+[{'value':k,'label':n} for k,n in names.items()]
    matches={}
    for k,n in names.items():
        ids=[u.id for u in existing if person_key(u.name)==k and 'engineer' in u.roles]
        matches[k]=str(ids[0]) if len(ids)==1 else 'new'
    raw_counts=Counter(v for r in rows for v in r[9:11] if v)
    return {'count':len(rows),'statuses':dict(Counter(r[8] for r in rows)),'defaults':DEFAULT,'status_options':status_labels(db),
        'staff_values':[{'raw':v,'count':n,'suggested':suggest(v)} for v,n in sorted(raw_counts.items())],
        'people':options,'accounts':matches,'existing':[{'value':str(u.id),'label':u.name+' · '+u.login} for u in existing if 'engineer' in u.roles]}
@router.post('/inspect')
async def inspect_sd(file:UploadFile=File(...),db:Session=Depends(db_session),u=Depends(require('settings'))):
    rows,_=await read(file);return describe(db,rows)
@router.post('/run')
async def run_sd(file:UploadFile=File(...),config:str=Form(...),commit:bool=Form(False),db:Session=Depends(db_session),u=Depends(require('settings'))):
    try:cfg=Config.model_validate_json(config)
    except ValidationError:raise HTTPException(422,'Некорректные настройки')
    rows,hash_=await read(file);names=people(rows);tz=ZoneInfo(org(db).timezone);source=norm(cfg.source)
    if any(cfg.statuses.get(r[8]) not in STATUSES for r in rows):raise HTTPException(422,'Сопоставьте все статусы')
    if any(v and v not in names for v in cfg.staff.values()):raise HTTPException(422,'Неизвестное имя сотрудника')
    existing={x.id:x for x in db.scalars(select(User))}
    used={cfg.staff.get(v,suggest(v)) for r in rows for v in r[9:11]} & set(names)
    accounts={}
    for k in used:
        selected=cfg.accounts.get(k,'new')
        if selected=='new':accounts[k]=None
        elif selected.isdigit() and int(selected) in existing and 'engineer' in existing[int(selected)].roles:accounts[k]=int(selected)
        elif selected=='skip':accounts[k]=False
        else:raise HTTPException(422,'Выберите существующего инженера или новую учётную запись')
    old={x.external_id:x for x in db.scalars(select(LegacyImport).where(LegacyImport.source==source,LegacyImport.kind=='orders'))}
    warnings=Counter();new=[];errors=[];seen=set();skipped=0
    for r in rows:
        ext=r[0].strip();fp=digest(r)
        if not ext or len(ext)>200 or ext in seen:errors.append('Повтор или отсутствие ID');continue
        seen.add(ext)
        if ext in old:
            if old[ext].fingerprint==fp:skipped+=1
            else:errors.append('Изменена ранее импортированная заявка '+ext)
            continue
        created=date_value(r[1],tz);closed=date_value(r[13],tz);status=cfg.statuses[r[8]]
        if not created:warnings['unknown_intake_date']+=1
        if status=='issued' and not closed:warnings['unknown_close_date']+=1
        if created and closed and closed<created:closed=None;warnings['invalid_close_date']+=1
        if not phone_values(r[7]):warnings['unknown_phone']+=1
        if not r[2]:warnings['unknown_device']+=1
        try:amount=money(r[14])
        except ValueError:amount=None;warnings['unknown_amount']+=1
        if cfg.closed_as_paid and status=='issued' and closed and amount and amount>0:warnings['assumed_payment']+=1
        if re.search(r'[,/;]',r[10]):warnings['multiple_masters']+=1
        new.append((r,fp,created,closed,amount,status))
    token=digest([hash_,cfg.model_dump(exclude={'token'}),str(tz),sorted(accounts.items()),[(r[0],fp) for r,fp,*_ in new],skipped,errors])
    result={'ready':len(new),'skipped':skipped,'error_count':len(errors),'errors':errors[:100],'warnings':dict(warnings),'new_accounts':sum(v is None for v in accounts.values()),'token':token}
    if not commit:return result
    if errors or cfg.token!=token:raise HTTPException(409,'Повторите проверку и устраните ошибки')
    if not new:return {**result,'imported':0}
    logins={u.login for u in existing.values()}
    for k,uid in list(accounts.items()):
        if uid is not None:continue
        login='engineer-'+hashlib.sha256(k.encode()).hexdigest()[:10];base=login;i=2
        while login in logins:login=base+'-'+str(i);i+=1
        employee=User(login=login,name=names[k],roles=['engineer'],active=False,password_hash='!')
        db.add(employee);db.flush();accounts[k]=employee.id;logins.add(login)
    def actor(raw):return accounts.get(cfg.staff.get(raw,suggest(raw))) or None
    keys={x[0] for r,*_ in new for x in phone_values(r[7])[:1]}
    contacts=defaultdict(list)
    for chunk in [list(keys)[i:i+500] for i in range(0,len(keys),500)]:
        for c in db.scalars(select(Client).where(Client.phone_key.in_(chunk))):contacts[c.phone_key].append(c)
    for r,fp,created,closed,amount,status in new:
        phones=phone_values(r[7]);key,display=phones[0] if phones else ('','')
        # A missing client name is not a real identity. Reuse only a single
        # unambiguous phone contact; preserve all original phone strings.
        matches=contacts.get(key,[]) if key else []
        c=matches[0] if len(matches)==1 else next((x for x in matches if x.name=='Клиент без имени'),None)
        if c is None:
            c=Client(name='Клиент без имени',phone=display,phone_key=key);db.add(c);db.flush()
            if key:contacts[key].append(c)
        attrs={'legacy_source':source,'legacy_number':r[0],'legacy_missing_intake':not bool(created),'legacy_unknown_reception':not bool(actor(r[9])),'legacy_raw':dict(zip(['id','intake_date','device','serial','issue','kit','condition','phones','status','reception','master','works','work_date','close_date','amount'],r)),'legacy_phones':' '.join(k for k,s in phones),'serial_number':r[3][:160],'legacy_no_accrual':status in ('issued','cancelled')}
        paid=closed if cfg.closed_as_paid and status=='issued' and closed and amount and amount>0 else None
        if paid:attrs['legacy_payment_assumed']=True
        o=Order(client_id=c.id,created_by=actor(r[9]) or u.id,assignee_id=actor(r[10]),category=category(r[2]),device=r[2][:240] or 'Оборудование не указано',issue=r[4][:4000],kit=r[5][:2000],condition=r[6][:2000],diagnosis=r[11][:8000],attributes=attrs,status=status,created_at=created or datetime(1990,1,1),updated_at=now(),issued_on=closed.replace(tzinfo=timezone.utc).astimezone(tz).date() if closed and status=='issued' else None,diagnosis_fee=0,diagnosis_conditional=False,paid_at=paid,paid_total=amount if paid else None)
        db.add(o);db.flush()
        if amount is not None:db.add(OrderLine(order_id=o.id,title='Стоимость по старой базе',qty=1,unit_price=amount,unit_cost=0,line_kind='unclassified'))
        db.add(LegacyImport(source=source,kind='orders',external_id=r[0],fingerprint=fp,entity_id=o.id,imported_by=u.id))
    event(db,u,'legacy.import_batch','organization',1,{'source':source,'count':len(new),'profile':'service-desk'})
    db.commit();return {**result,'imported':len(new)}
