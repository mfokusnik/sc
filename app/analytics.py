"""Operational analytics: period events and today's backlog are distinct."""
from collections import defaultdict, Counter
from datetime import date, datetime, time, timedelta, timezone
from statistics import median
from math import ceil
from zoneinfo import ZoneInfo
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func, or_
from sqlalchemy.orm import Session
from .db import db_session
from .domain import org,CATEGORIES,STATUSES,category_labels
from .models import Order,OrderLine,PartRequest,User
from .security import require
from .order_payments import cash_events

router=APIRouter()
ACTIVE=('received','diagnostics','approval','repair','waiting_parts','outsource','ready')
def local_day(dt,tz):
    if dt is None:return None
    return dt.replace(tzinfo=timezone.utc).astimezone(tz).date()
def utc_start(day,tz):
    return datetime.combine(day,time.min,tzinfo=tz).astimezone(timezone.utc).replace(tzinfo=None)
def in_range(d,start,end):return d is not None and start<=d<=end
def bucket(day,grain):
    if grain=='week':return day-timedelta(days=day.weekday())
    if grain=='month':return day.replace(day=1)
    return day
def intake_day(o,tz):return None if o.attributes.get('legacy_missing_intake') else local_day(o.created_at,tz)
def duration(o,tz):
    if o.attributes.get('legacy_missing_intake'):return None
    return (o.issued_on-local_day(o.created_at,tz)).days if o.issued_on else None
def tally(orders,start,end,tz,first,events):
    received=[o for o in orders if in_range(intake_day(o,tz),start,end)]
    issued=[o for o in orders if o.status=='issued' and in_range(o.issued_on,start,end)]
    paid=[amount for _,at,amount,_ in events if in_range(local_day(at,tz),start,end)]
    receipts=[amount for amount in paid if amount>0]
    days=sorted(d for o in issued if (d:=duration(o,tz)) is not None and d>=0)
    customers={o.client_id for o in received}
    repeat={cid for cid in customers if first.get(cid) and local_day(first[cid],tz)<start}
    return {'received':len(received),'issued':len(issued),'paid_count':len(receipts),'paid_total':sum(paid),
        'average_paid':round(sum(receipts)/len(receipts)) if receipts else None,
        'median_days':median(days) if days else None,'p90_days':days[ceil(len(days)*.9)-1] if days else None,
        'duration_count':len(days),'clients':len(customers),'repeat_clients':len(repeat),
        'warranty_returns':sum(o.return_order_id is not None for o in received),
        'cancelled_cohort':sum(o.status=='cancelled' for o in received)}
@router.get('/api/analytics')
def analytics(start:date|None=None,end:date|None=None,category:str='',assignee:str='',grain:Literal['day','week','month']='day',
              db:Session=Depends(db_session),u=Depends(require('reports'))):
    tz=ZoneInfo(org(db).timezone);today=datetime.now(timezone.utc).astimezone(tz).date()
    end=end or today;start=start or end-timedelta(days=29)
    if not (date(1990,1,1)<=start<=end<=today) or (end-start).days>=366:
        raise HTTPException(422,'Выберите период до 366 дней, не позже сегодняшнего дня')
    filters=[]
    if category:
        if category not in category_labels(db):raise HTTPException(422,'Неизвестная категория')
        filters.append(Order.category==category)
    if assignee=='unassigned':filters.append(Order.assignee_id.is_(None))
    elif assignee:
        if not assignee.isdigit() or len(assignee)>9:raise HTTPException(422,'Неизвестный сотрудник')
        filters.append(Order.assignee_id==int(assignee))
    span=end-start+timedelta(days=1);prior_start=start-span;prior_end=start-timedelta(days=1)
    lo,hi=utc_start(prior_start,tz),utc_start(end+timedelta(days=1),tz)
    query=select(Order).where(*filters,or_(Order.created_at.between(lo,hi),Order.paid_at.between(lo,hi),Order.issued_on.between(prior_start,end)))
    orders=list(db.scalars(query))
    cids={o.client_id for o in orders if in_range(intake_day(o,tz),prior_start,end)}
    first={}
    keys=list(cids)
    for i in range(0,len(keys),500):
        first.update(dict(db.execute(select(Order.client_id,func.min(Order.created_at)).where(Order.client_id.in_(keys[i:i+500])).group_by(Order.client_id)).all()))
    events=list(cash_events(db,lo,hi,filters))
    current=tally(orders,start,end,tz,first,events);previous=tally(orders,prior_start,prior_end,tz,first,events)
    buckets={}
    day=start
    while day<=end:
        b=bucket(day,grain).isoformat()
        buckets.setdefault(b,{'date':b,'received':0,'issued':0,'paid_total':0,'warranty_returns':0})
        day+=timedelta(days=1)
    bycat=defaultdict(lambda:{'received':0,'issued':0,'paid_total':0})
    byperson=defaultdict(lambda:{'received':0,'issued':0,'paid_total':0})
    models=defaultdict(lambda:{'received':0,'issued':0,'paid_total':0})
    issued_ids=[];weekday=[0]*7
    for o in orders:
        received=intake_day(o,tz);paid=local_day(o.paid_at,tz)
        dimensions=[bycat[o.category],byperson[o.assignee_id],models[o.device.strip() or '—']]
        if in_range(received,start,end):
            b=buckets[bucket(received,grain).isoformat()];b['received']+=1;b['warranty_returns']+=int(o.return_order_id is not None);weekday[received.weekday()]+=1
            for d in dimensions:d['received']+=1
        if o.status=='issued' and in_range(o.issued_on,start,end):
            issued_ids.append(o.id);buckets[bucket(o.issued_on,grain).isoformat()]['issued']+=1
            for d in dimensions:d['issued']+=1
    for o,at,amount,_ in events:
        paid=local_day(at,tz)
        if in_range(paid,start,end):
            buckets[bucket(paid,grain).isoformat()]['paid_total']+=amount
            for dimension in (bycat[o.category],byperson[o.assignee_id],models[o.device.strip() or '—']):dimension['paid_total']+=amount
    users={x.id:x.name for x in db.scalars(select(User))}
    def breakdown(data,label):
        return sorted([{'key':str(k) if k is not None else 'unassigned','label':label(k),**v} for k,v in data.items() if any(v.values())],key=lambda v:(-v['received'],-v['issued'],-v['paid_total'],v['label']))
    services=defaultdict(lambda:{'qty':0,'value':0})
    for i in range(0,len(issued_ids),500):
        for line in db.scalars(select(OrderLine).where(OrderLine.order_id.in_(issued_ids[i:i+500]))):
            d=services[line.title];d['qty']+=line.qty;d['value']+=line.qty*line.unit_price-line.discount
    backlog=list(db.scalars(select(Order).where(*filters,Order.status.in_(ACTIVE)).order_by(Order.created_at,Order.id)))
    age=lambda o:max(0,(today-local_day(o.created_at,tz)).days) if not o.attributes.get('legacy_missing_intake') else None
    ages={'0–2':0,'3–7':0,'8–14':0,'15+':0,'Неизвестно':0};stages=dict.fromkeys(ACTIVE,0)
    for o in backlog:
        a=age(o);ages['Неизвестно' if a is None else '0–2' if a<=2 else '3–7' if a<=7 else '8–14' if a<=14 else '15+']+=1;stages[o.status]+=1
    part_rows=db.execute(select(PartRequest).join(Order,Order.id==PartRequest.order_id).where(*filters,PartRequest.status.in_(['requested','approved','ordered','purchased']))).scalars()
    open_parts=list(part_rows)
    missing_issued=db.scalar(select(func.count(Order.id)).where(*filters,Order.status=='issued',Order.issued_on.is_(None)))
    return {'start':start,'end':end,'previous_start':prior_start,'previous_end':prior_end,'today':today,'timezone':str(tz),
        'current':current,'previous':previous,'trend':list(buckets.values()),'weekday':weekday,
        'categories':breakdown(bycat,lambda k:category_labels(db).get(k,k)),
        'staff':breakdown(byperson,lambda k:users.get(k,'Без исполнителя')),
        'staff_options':[{'value':str(k),'label':v} for k,v in sorted(users.items(),key=lambda x:x[1])],
        'models':breakdown(models,str)[:15],
        'services':sorted([{'title':k,**v} for k,v in services.items()],key=lambda v:(-v['qty'],-v['value'],v['title']))[:15],
        'backlog':{'total':len(backlog),'ages':ages,'stages':stages,'oldest':[{'id':o.id,'device':o.device,'status':o.status,'age':age(o),'assignee':users.get(o.assignee_id,'Без исполнителя')} for o in backlog[:15]],
                   'open_parts':len(open_parts),'parts_waiting_7d':sum((today-local_day(p.created_at,tz)).days>=7 for p in open_parts)},
        'quality':{'issued_without_date_all_time':missing_issued}}
