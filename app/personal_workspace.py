"""Per-account preferences; local, opt-in frequency/recency recommendations."""
from collections import Counter
from datetime import timedelta
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field, field_validator
from sqlalchemy import update
from sqlalchemy.orm import Session

from .db import db_session
from .models import User, UserWorkspace, now
from .schemas import Strict
from .security import current, can, require
from .journal_layout import BASE, OPTIONAL

router=APIRouter(prefix='/api/workspace')
ROUTES=('overview','orders','clients','showcase','sales','parts','my-wages','messages')
TABS=('work','lines','parts','docs','history','discussion')
ASSIGNMENTS=('all','mine','accepted','unassigned')
CATEGORIES=('all','repair','cartridge')
STATUSES=('all','received','diagnostics','approval','repair','waiting_parts','outsource','ready','issued','cancelled')
COLUMNS=('id','device','client.name','status','total','created_at')
REQUIRED_COLUMNS=('id','device','status')
INTAKE=('client','device')
ACTIONS=('intake','cartridges')


class Preferences(Strict):
    pinned:list[str]|None=Field(default=None,max_length=len(ROUTES))
    menu_order:list[str]|None=Field(default=None,max_length=len(ROUTES))
    home:str|None=None
    assignment:Literal['all','mine','accepted','unassigned']='all'
    category:Literal['all','repair','cartridge']='all'
    status:Literal['all','received','diagnostics','approval','repair','waiting_parts','outsource','ready','issued','cancelled']='all'
    tabs:list[str]=Field(default_factory=lambda:list(TABS),min_length=len(TABS)-1,max_length=len(TABS))
    columns:list[str]=Field(default_factory=lambda:list(COLUMNS),min_length=3,max_length=80)
    follow_journal_layout:bool|None=None
    intake_first:Literal['client','device']='client'
    quick_actions:list[str]=Field(default_factory=lambda:list(ACTIONS),min_length=2,max_length=2)
    learning:bool=False
    show_balance:bool=False

    @field_validator('pinned','menu_order','tabs','columns','quick_actions')
    @classmethod
    def valid_list(cls,v,info):
        if v is None:return v
        allowed={'pinned':ROUTES,'menu_order':ROUTES,'tabs':TABS,'columns':COLUMNS,'quick_actions':ACTIONS}[info.field_name]
        if info.field_name=='columns':
            import re
            if any(x not in BASE and x not in OPTIONAL and not re.fullmatch(r'extra:(pc|laptop|phone|tablet|printer|cartridge|tv|navigation|monitor|console|audio|network|ups|other):[a-zA-Z0-9_-]{1,36}',x) for x in v):raise ValueError('Недопустимая колонка')
        elif any(x not in allowed for x in v):raise ValueError('Недопустимые разделы')
        if len(set(v))!=len(v):raise ValueError('Повторяющиеся разделы')
        if info.field_name=='tabs':
            if set(v)==set(TABS)-{'discussion'}:return [*v,'discussion']
            if set(v)!=set(TABS):raise ValueError('Все вкладки карточки должны быть указаны')
        if info.field_name=='columns' and not set(REQUIRED_COLUMNS)<=set(v):raise ValueError('Номер, оборудование и статус обязательны')
        return v

    @field_validator('home')
    @classmethod
    def valid_home(cls,v):
        if v is not None and v not in ROUTES:raise ValueError('Недопустимая стартовая страница')
        return v


class Activity(Strict):
    kind:Literal['nav','tab','assignment','category','status','intake','action']
    value:str=Field(max_length=32)


def allowed_routes(u):
    return [r for r in ROUTES if r=='messages' or (can(u,'orders') if r not in ('parts','my-wages') else
            (can(u,'orders') or can(u,'buy')) if r=='parts' else can(u,'own_wages'))]


def preferences(u,row):
    p=Preferences.model_validate(row.preferences if row else {})
    allowed=allowed_routes(u)
    if not can(u,'own_wages'):p.show_balance=False
    p.pinned=allowed if p.pinned is None else [x for x in p.pinned if x in allowed]
    ordered=[x for x in (p.menu_order or []) if x in allowed]
    p.menu_order=[*ordered,*[x for x in allowed if x not in ordered]]
    p.home=p.home if p.home in allowed else ('overview' if can(u,'reports') and 'overview' in allowed else 'orders' if 'orders' in allowed else next(iter(allowed),None))
    return p


def locked(db,u):
    # The existing user row serializes creation and updates of the preferences row
    # on both SQLite and PostgreSQL. Never use a caller-provided user ID.
    db.execute(update(User).where(User.id==u.id).values(id=User.id))
    row=db.get(UserWorkspace,u.id)
    if row is None:
        row=UserWorkspace(user_id=u.id,preferences={},activity={})
        db.add(row);db.flush()
    return row


def days(activity):
    cutoff=(now().date()-timedelta(days=29)).isoformat()
    today=now().date().isoformat()
    return {d:v for d,v in activity.items() if cutoff<=d<=today}


def snapshot(u,row):
    p=preferences(u,row)
    return {'preferences':p.model_dump(),'allowed':allowed_routes(u)}


@router.get('')
def get_workspace(db:Session=Depends(db_session),u=Depends(current)):
    return snapshot(u,db.get(UserWorkspace,u.id))


@router.put('')
def save_workspace(body:Preferences,db:Session=Depends(db_session),u=Depends(current)):
    allowed=allowed_routes(u)
    if body.home is not None and body.home not in allowed or any(r not in allowed for r in (body.pinned or [])+(body.menu_order or [])):
        raise HTTPException(403,'Раздел недоступен')
    if not can(u,'own_wages'):body.show_balance=False
    row=locked(db,u)
    old=preferences(u,row)
    if any(getattr(old,k)!=getattr(body,k) for k in ('assignment','category','status')):
        data=journal_snapshot(row);data['last']=None;row.journal=data
    row.preferences=body.model_dump()
    if not body.learning:row.activity={}
    db.commit()
    return snapshot(u,row)


@router.post('/activity',status_code=204)
def activity(body:Activity,db:Session=Depends(db_session),u=Depends(current)):
    allowed={'nav':allowed_routes(u),'tab':TABS if can(u,'orders') else (),
             'assignment':ASSIGNMENTS if can(u,'orders') else (),
             'category':CATEGORIES if can(u,'orders') else (),
             'status':STATUSES if can(u,'orders') else (),
             'intake':INTAKE if can(u,'intake') else (),
             'action':ACTIONS if can(u,'intake') else ()}
    if body.value not in allowed[body.kind]:raise HTTPException(422,'Недопустимое действие')
    row=locked(db,u)
    if preferences(u,row).learning:
        a=days(row.activity);today=now().date().isoformat()
        # Copy the inner mapping too; mutating the existing JSON in place
        # would suppress SQLAlchemy change detection on subsequent clicks.
        bucket=dict(a.get(today,{}));a[today]=bucket
        k=body.kind+':'+body.value
        bucket[k]=min(200,bucket.get(k,0)+1)
        row.activity=a
    db.commit()


@router.delete('/activity',status_code=204)
def clear_activity(db:Session=Depends(db_session),u=Depends(current)):
    row=locked(db,u);row.activity={};db.commit()


@router.get('/recommendation')
def recommend(db:Session=Depends(db_session),u=Depends(current)):
    row=db.get(UserWorkspace,u.id)
    p=preferences(u,row);allowed=allowed_routes(u)
    a=days(row.activity) if row and p.learning else {}
    recent=(now().date()-timedelta(days=6)).isoformat()
    counts=Counter();weighted=Counter()
    for day,bucket in a.items():
        for key,n in bucket.items():
            counts[key]+=n;weighted[key]+=n*(2 if day>=recent else 1)
    reasons=[]

    def ranked(kind,options):
        return sorted(options,key=lambda x:-weighted[kind+':'+x])

    def choose(kind,options,field,minimum=5):
        if not options:return
        top=ranked(kind,options)[0]
        n=sum(counts[kind+':'+x] for x in options)
        w=sum(weighted[kind+':'+x] for x in options)
        if n>=minimum and counts[kind+':'+top]>=3 and weighted[kind+':'+top]*5>=w*3:
            setattr(p,field,top);reasons.append({'kind':kind,'value':top,'count':counts[kind+':'+top],'total':n})

    nav=ranked('nav',allowed)
    n=sum(counts['nav:'+r] for r in allowed)
    if n>=8:
        frequent=[r for r in nav if counts['nav:'+r]>=2][:4]
        if frequent:
            p.pinned=frequent
            reasons.append({'kind':'nav','value':frequent[0],'count':counts['nav:'+frequent[0]],'total':n})
        choose('nav',allowed,'home',8)
    if can(u,'orders'):
        choose('assignment',ASSIGNMENTS,'assignment')
        choose('category',CATEGORIES,'category')
        choose('status',STATUSES,'status')
        top=ranked('tab',list(p.tabs))[0]
        n=sum(counts['tab:'+x] for x in TABS);w=sum(weighted['tab:'+x] for x in TABS)
        if n>=5 and counts['tab:'+top]>=3 and weighted['tab:'+top]*5>=w*3:
            p.tabs=[top,*[x for x in p.tabs if x!=top]]
            reasons.append({'kind':'tab','value':top,'count':counts['tab:'+top],'total':n})
    if can(u,'intake'):
        choose('intake',INTAKE,'intake_first')
        top=ranked('action',p.quick_actions)[0]
        n=sum(counts['action:'+x] for x in ACTIONS);w=sum(weighted['action:'+x] for x in ACTIONS)
        if n>=5 and counts['action:'+top]>=3 and weighted['action:'+top]*5>=w*3:
            p.quick_actions=[top,*[x for x in p.quick_actions if x!=top]]
            reasons.append({'kind':'action','value':top,'count':counts['action:'+top],'total':n})
    if not reasons:
        # A role-based starting point is explicitly distinguished from measured use.
        if 'engineer' in u.roles and not can(u,'reports'):
            p.assignment='mine'
            p.pinned=[r for r in ('orders','parts','my-wages','clients') if r in allowed]
            p.home='orders'
        elif 'reception' in u.roles and not can(u,'reports'):
            p.pinned=[r for r in ('orders','clients','sales','showcase') if r in allowed]
            p.home='orders'
        elif can(u,'reports'):
            p.pinned=[r for r in ('overview','orders','parts','clients') if r in allowed]
    return {'preferences':p.model_dump(),'basis':'activity' if reasons else 'role','reasons':reasons,
            'observations':sum(counts.values()),'days':len(a)}

class JournalFilters(Strict):
    assignment:Literal['','mine','accepted','unassigned']=''
    category:Literal['','repair','cartridge']=''
    status:Literal['','received','diagnostics','approval','repair','waiting_parts','outsource','ready','issued','cancelled']=''
    warranty:Literal['','returns','pending','covered','not_covered']=''
    scope:Literal['auto','active','archived','all']='auto'
    queue:str=Field(default='',max_length=100,pattern=r'^($|open$|due$|callbacks$|unclaimed$|stale$|stored$|storage-missing$|(storage|rule)-[a-zA-Z0-9_-]+$)')
    sort:Literal['recent','oldest','number','device','client','total_high','total_low']='recent'
    extra_field:str=Field(default='',max_length=160)
    extra_value:str=Field(default='',max_length=1000)
    status_variant:str=Field(default='',max_length=100)

class NamedView(Strict):
    name:str=Field(min_length=1,max_length=60)
    filters:JournalFilters

class JournalRemember(Strict):
    remember:bool

def journal_snapshot(row):
    data=row.journal if row and row.journal else {}
    return {'remember':data.get('remember',True),'last':data.get('last'),'views':data.get('views',[]),'default_id':data.get('default_id')}

@router.get('/journal')
def get_journal(db:Session=Depends(db_session),u=Depends(require('orders'))):
    return journal_snapshot(db.get(UserWorkspace,u.id))

@router.put('/journal/last')
def remember_journal(body:JournalFilters,db:Session=Depends(db_session),u=Depends(require('orders'))):
    row=locked(db,u);data=journal_snapshot(row)
    if data['remember']:
        data['last']=body.model_dump(exclude={'extra_value'})
        row.journal=data;db.commit()
    return data

@router.put('/journal/remember')
def journal_remember(body:JournalRemember,db:Session=Depends(db_session),u=Depends(require('orders'))):
    row=locked(db,u);data=journal_snapshot(row)
    data['remember']=body.remember
    if not body.remember:data['last']=None
    row.journal=data;db.commit();return data

@router.post('/journal/views',status_code=201)
def create_journal_view(body:NamedView,db:Session=Depends(db_session),u=Depends(require('orders'))):
    row=locked(db,u);data=journal_snapshot(row);name=body.name.strip()
    if not name:raise HTTPException(422,'Введите название представления')
    if len(data['views'])>=20:raise HTTPException(422,'Не более 20 личных представлений')
    if any(v['name'].casefold()==name.casefold() for v in data['views']):raise HTTPException(409,'Представление с таким названием уже есть')
    data['views']=[*data['views'],{'id':uuid4().hex,'name':name,'filters':body.filters.model_dump()}]
    row.journal=data;db.commit();return data

@router.put('/journal/views/{vid}')
def update_journal_view(vid:str,body:NamedView,db:Session=Depends(db_session),u=Depends(require('orders'))):
    row=locked(db,u);data=journal_snapshot(row);name=body.name.strip()
    if not name:raise HTTPException(422,'Введите название представления')
    if not any(v['id']==vid for v in data['views']):raise HTTPException(404,'Представление не найдено')
    if any(v['id']!=vid and v['name'].casefold()==name.casefold() for v in data['views']):raise HTTPException(409,'Представление с таким названием уже есть')
    data['views']=[{'id':vid,'name':name,'filters':body.filters.model_dump()} if v['id']==vid else v for v in data['views']]
    row.journal=data;db.commit();return data

@router.delete('/journal/views/{vid}')
def delete_journal_view(vid:str,db:Session=Depends(db_session),u=Depends(require('orders'))):
    row=locked(db,u);data=journal_snapshot(row)
    data['views']=[v for v in data['views'] if v['id']!=vid]
    if data['default_id']==vid:data['default_id']=None
    row.journal=data;db.commit();return data

class JournalDefault(Strict):
    view_id:str|None=Field(default=None,max_length=32)

@router.put('/journal/default')
def journal_default(body:JournalDefault,db:Session=Depends(db_session),u=Depends(require('orders'))):
    row=locked(db,u);data=journal_snapshot(row)
    if body.view_id and not any(v['id']==body.view_id for v in data['views']):raise HTTPException(404,'Представление не найдено')
    data['default_id']=body.view_id
    data['last']=None
    if body.view_id:data['remember']=False
    row.journal=data;db.commit();return data
