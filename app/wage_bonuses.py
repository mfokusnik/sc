"""Manager-confirmed monthly awards on the existing employee ledger."""
import calendar
import json
from datetime import date,datetime,time,timedelta,timezone
from typing import Literal
from uuid import UUID,uuid5
from zoneinfo import ZoneInfo
from fastapi import APIRouter,Depends,HTTPException
from pydantic import Field,model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import db_session
from .models import User,Order,OrderLine,RetailSale,WageEntry
from .schemas import Strict
from .domain import org,event,business_date,sha
from .operations import lock_org
from .security import require
from .wages import lock_user,entry_dict

router=APIRouter(prefix='/api/wage-bonuses')
NS=UUID('df1385ae-9334-4aa8-95b7-3a7f5e2e4966')
MONEY={'service_revenue','retail_revenue'}
class BonusRule(Strict):
    key:str=Field(pattern=r'^[a-z0-9-]{1,60}$')
    name:str=Field(min_length=1,max_length=120)
    enabled:bool=False
    employees:list[int]=Field(default_factory=list,max_length=300)
    metric:Literal['salary','refill_qty','service_qty','service_revenue','retail_qty','retail_revenue']
    threshold:int=Field(default=0,ge=0,le=10000000000)
    reward:Literal['fixed','percent','per_unit']='fixed'
    value:int=Field(gt=0,le=100000000)
    service:str=Field(default='',max_length=120)
    effective_month:str=Field(default='',pattern=r'^(?:[0-9]{4}-(?:0[1-9]|1[0-2]))?$')
    @model_validator(mode='after')
    def valid(self):
        if self.enabled and not self.employees:raise ValueError('Выберите сотрудников')
        if len(set(self.employees))!=len(self.employees) or any(i<=0 for i in self.employees):raise ValueError('Некорректный список сотрудников')
        if self.metric=='salary' and (self.reward!='fixed' or self.threshold):raise ValueError('Оклад — фиксированная сумма за месяц')
        if self.reward=='percent' and (self.metric not in MONEY or self.value>100):raise ValueError('Процент от выручки: 1–100')
        if self.reward=='per_unit' and self.metric not in ('refill_qty','service_qty','retail_qty'):raise ValueError('Ставка за единицу применима к количеству')
        if self.service and self.metric not in ('service_qty','service_revenue'):raise ValueError('Уточнение услуги доступно для работ')
        return self

def presets():
    # Only examples; never enable without choosing employees and saving.
    return [
        BonusRule(key='salary-example',name='Оклад за месяц (пример)',metric='salary',value=3500000),
        BonusRule(key='refill-100',name='Премия за 100 заправок',metric='refill_qty',threshold=100,value=150000),
        BonusRule(key='service-plan',name='План по услугам 100 000 ₽',metric='service_revenue',threshold=10000000,value=500000),
        BonusRule(key='retail-percent',name='15% с розничных продаж',metric='retail_revenue',reward='percent',value=15),
        BonusRule(key='retail-plan',name='Премия за 50 проданных товаров',metric='retail_qty',threshold=50,value=200000),
        BonusRule(key='screen-protector',name='150 ₽ за наклейку стекла',metric='service_qty',service='наклейка стекла',reward='per_unit',value=15000),
    ]

def rules_for(o):
    return presets() if o.wage_bonus_rules is None else [BonusRule.model_validate(x) for x in o.wage_bonus_rules]

def revision(rules):
    return sha(json.dumps([r.model_dump() for r in rules],ensure_ascii=False,sort_keys=True))

class RulesIn(Strict):
    revision:str
    rules:list[BonusRule]=Field(max_length=60)
    @model_validator(mode='after')
    def unique(self):
        if len({r.key for r in self.rules})!=len(self.rules):raise ValueError('Повторяющийся ключ правила')
        return self

@router.get('/settings')
def get_rules(db:Session=Depends(db_session),u=Depends(require('wages'))):
    rules=rules_for(org(db))
    return {'rules':[r.model_dump() for r in rules],'revision':revision(rules),'month':business_date(db)[:7],
            'employees':[{'id':e.id,'name':e.name,'active':e.active} for e in db.scalars(select(User).order_by(User.name))]}

@router.put('/settings')
def save_rules(body:RulesIn,db:Session=Depends(db_session),u=Depends(require('wages'))):
    o=lock_org(db);old=rules_for(o)
    if revision(old)!=body.revision:raise HTTPException(409,'Правила изменились. Обновите страницу.')
    previous={r.key:r for r in old};month=business_date(db)[:7]
    ids=set(db.scalars(select(User.id)))
    for r in body.rules:
        if set(r.employees)-ids:raise HTTPException(422,'Неизвестный сотрудник')
        before=previous.get(r.key)
        if r.enabled:
            # Explicit activation starts this month, never awards past periods silently.
            # A changed active rule applies from this month; prior posted ledger rows stay.
            if before and before.enabled:
                same=before.model_dump(exclude={'effective_month'})==r.model_dump(exclude={'effective_month'})
                r.effective_month=before.effective_month if same else month
            else:r.effective_month=month
        elif before:r.effective_month=before.effective_month
        else:r.effective_month=''
    o.wage_bonus_rules=[r.model_dump() for r in body.rules]
    event(db,u,'wage.bonus_rules','wage',0,{'count':len(body.rules)})
    db.commit();return get_rules(db,u)

def period(month):
    try:
        start=date.fromisoformat(month+'-01')
        if start.strftime('%Y-%m')!=month or start.year<1990:raise ValueError()
    except (ValueError,TypeError):raise HTTPException(422,'Укажите расчётный месяц')
    return start,start.replace(day=calendar.monthrange(start.year,start.month)[1])

def award_key(rule,uid,month):
    return str(uuid5(NS,f'{rule}:{uid}:{month}'))

def reward_for(rule,actual):
    if rule.metric=='salary':return rule.value
    if actual<rule.threshold:return 0
    if rule.reward=='fixed':return rule.value
    if rule.reward=='percent':return (actual*rule.value+50)//100
    return actual*rule.value

def calculate(db,month,rules):
    start,end=period(month);today=date.fromisoformat(business_date(db));closed=end<today
    if start>today:raise HTTPException(422,'Месяц ещё не наступил')
    tz=ZoneInfo(org(db).timezone)
    lo=datetime.combine(start,time.min,tzinfo=tz).astimezone(timezone.utc).replace(tzinfo=None)
    hi=datetime.combine(end+timedelta(days=1),time.min,tzinfo=tz).astimezone(timezone.utc).replace(tzinfo=None)
    active=[r for r in rules if r.enabled and r.effective_month and r.effective_month<=month]
    ids={uid for r in active for uid in r.employees}
    if not ids:return {'month':month,'closed':closed,'rows':[]}
    staff={u.id:u.name for u in db.scalars(select(User).where(User.id.in_(ids)))}
    # Only fully paid and issued work; count in the month when both conditions are met.
    # No historical imported work or parts/outsource revenue.
    from sqlalchemy import or_
    orders={}
    for o in db.scalars(select(Order).where(or_(Order.assignee_id.in_(ids),select(OrderLine.id).where(OrderLine.order_id==Order.id,OrderLine.line_kind=='labor',OrderLine.performed_by_id.in_(ids)).exists()),Order.status=='issued',Order.paid_at.is_not(None),Order.issued_on.is_not(None),or_(Order.issued_on.between(start,end),Order.paid_at.between(lo,hi)))):
        if o.attributes.get('legacy_no_accrual'):continue
        paid=o.paid_at.replace(tzinfo=timezone.utc).astimezone(tz).date()
        if start<=max(paid,o.issued_on)<=end:orders[o.id]=o
    work={uid:[] for uid in ids}
    keys=list(orders)
    for i in range(0,len(keys),500):
        for line in db.scalars(select(OrderLine).where(OrderLine.order_id.in_(keys[i:i+500]),OrderLine.line_kind=='labor')):
            o=orders[line.order_id];net=line.qty*line.unit_price-line.discount
            uid=line.performed_by_id or o.assignee_id
            if net>0 and uid in work:work[uid].append((o.category,line.title.casefold(),line.qty,net))
    retail={uid:[0,0] for uid in ids}
    for sale in db.scalars(select(RetailSale).where(RetailSale.created_by.in_(ids),RetailSale.sold_on.between(start,end))):
        retail[sale.created_by][0]+=sale.quantity;retail[sale.created_by][1]+=sale.quantity*sale.unit_price
    rows=[]
    for r in active:
        for uid in r.employees:
            if uid not in staff:continue
            matching=[x for x in work[uid] if not r.service or r.service.casefold().strip() in x[1]]
            actual={'salary':1,'refill_qty':sum(x[2] for x in matching if x[0]=='cartridge' and x[1].startswith('заправка')),
                    'service_qty':sum(x[2] for x in matching),'service_revenue':sum(x[3] for x in matching),
                    'retail_qty':retail[uid][0],'retail_revenue':retail[uid][1]}[r.metric]
            rows.append({'key':award_key(r.key,uid,month),'rule':r.key,'name':r.name,'user_id':uid,'employee':staff[uid],'metric':r.metric,'actual':actual,'threshold':r.threshold,'amount':reward_for(r,actual),'reward':r.reward,'value':r.value})
    keys=[r['key'] for r in rows];posted={}
    for i in range(0,len(keys),500):
        posted.update({e.request_key:e for e in db.scalars(select(WageEntry).where(WageEntry.request_key.in_(keys[i:i+500])))})
    for row in rows:
        e=posted.get(row['key'])
        row['posted']=e is not None;row['posted_amount']=e.amount if e else None
    return {'month':month,'closed':closed,'rows':rows}

@router.get('/preview')
def preview(month:str,db:Session=Depends(db_session),u=Depends(require('wages'))):
    return calculate(db,month,rules_for(org(db)))

class AwardIn(Strict):
    month:str
    key:str
    amount:int=Field(gt=0,le=10000000000)

@router.post('/award',status_code=201)
def award(body:AwardIn,db:Session=Depends(db_session),u=Depends(require('wages'))):
    o=lock_org(db)
    data=calculate(db,body.month,rules_for(o))
    if not data['closed']:raise HTTPException(422,'Начисление доступно после окончания месяца')
    row=next((x for x in data['rows'] if x['key']==body.key),None)
    if not row:raise HTTPException(404,'Правило недоступно для этого периода')
    lock_user(db,row['user_id'])
    old=db.scalar(select(WageEntry).where(WageEntry.request_key==row['key']))
    if old:
        if old.amount!=body.amount:raise HTTPException(409,'Начисление уже проведено с другой суммой')
        return entry_dict(old)
    if row['amount']!=body.amount:raise HTTPException(409,'Расчёт изменился. Обновите предварительный расчёт.')
    kind='salary' if row['metric']=='salary' else 'bonus'
    e=WageEntry(user_id=row['user_id'],actor_id=u.id,kind=kind,amount=row['amount'],request_key=row['key'],
                note=f"{row['name']} · {body.month}",breakdown=[{'title':row['name'],'mode':row['reward'],'qty':row['actual'],'basis':row['actual'],'value':row['value'],'amount':row['amount'],'month':body.month,'threshold':row['threshold'],'rule':row['rule']}])
    db.add(e);db.flush();event(db,u,'wage.'+kind,'wage',row['user_id'],{'entry_id':e.id,'month':body.month,'rule':row['rule'],'amount':e.amount});db.commit()
    return entry_dict(e)
