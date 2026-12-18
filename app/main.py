import asyncio, io, json, logging, os, re, secrets, time
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlsplit
from fastapi import FastAPI, Depends, Request, Response, HTTPException, UploadFile, File, Form, WebSocket, WebSocketDisconnect, Query
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select, or_, func, delete, case
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import StaleDataError
from sqlalchemy.orm import Session
from PIL import Image, UnidentifiedImageError
from . import schemas as s
from .config import settings
from .public_origin import origin_allowed, public_origin, configured_origin, normalize_origin, request_origin, customer_origin, request_is_secure
from .diagnostics import install_diagnostics
from . import order_payments as payments
from .db import db_session, customer_db_session, SessionLocal
from .models import *
from .security import *
from .domain import *
from .presentation import *
from .documents import render, render_label
from .brand_assets import display_name
from .print_layouts import router as print_layouts_router, selected_layout
from .frontdesk import router as frontdesk_router
from .cartridge_models import search_key as cartridge_search_key, exact_tariff_model
from .legacy_import import router as import_router
from .analytics import router as analytics_router
from .client_lookup import router as client_router, resolve_intake_client
from .knowledge import router as knowledge_router
from .setup import router as setup_router
from .collaboration import router as collaboration_router, pending, notify_staff, reviewers, buyers, inbox_state, resolve_superseded
from .sales import router as sales_router
from .wages import router as wages_router, accrue_on_close, reverse_accrual, has_accrual, freeze_performers
from .legacy_sd import router as legacy_sd_router
from .access import router as access_router, email_valid, invalidate
from .operations import router as operations_router, assign_number, archive_filters, queue_filters, WageRule

from .intake_config import router as intake_config_router, public_policy, extra_details, extra_projection, validate_location, release_storage, select_equipment_type, policy_for_type

app=FastAPI(title='Мастерская / Service Center',version='1.0.1',docs_url=None,redoc_url=None,openapi_url=None)
app.include_router(frontdesk_router)
app.include_router(print_layouts_router)
from .website_config import router as website_router, receipt_tracking, website_settings
app.include_router(website_router)
from .infrastructure import router as infrastructure_router
app.include_router(infrastructure_router)
from .portal_accounts import cleanup_expired_guests
app.include_router(import_router)
app.include_router(analytics_router)
app.include_router(client_router)
from .internal_tags import router as internal_tags_router
app.include_router(internal_tags_router)
app.include_router(knowledge_router)
app.include_router(setup_router)
from .discussion import router as discussion_router
app.include_router(collaboration_router)
app.include_router(discussion_router)
app.include_router(sales_router)
app.include_router(wages_router)
from .wage_bonuses import router as wage_bonuses_router
app.include_router(wage_bonuses_router)
from .refill_economics import router as refill_economics_router, snapshot_refill
app.include_router(refill_economics_router)
app.include_router(legacy_sd_router)
app.include_router(access_router)
from .staff_profiles import router as staff_profiles_router
app.include_router(staff_profiles_router)
app.include_router(operations_router)
app.include_router(intake_config_router)
from .equipment_catalog import router as equipment_catalog_router
app.include_router(equipment_catalog_router)
from .intake_suggestions import router as intake_suggestions_router
app.include_router(intake_suggestions_router)
from .label_reader import router as label_reader_router
app.include_router(label_reader_router)
from .status_settings import router as status_settings_router, status_variants, order_variant
app.include_router(status_settings_router)
from .system_backup import router as system_backup_router
app.include_router(system_backup_router)
from .backup_schedule import router as backup_schedule_router, scheduler as backup_scheduler
app.include_router(backup_schedule_router)

async def portal_cleanup_scheduler():
    while True:
        await asyncio.sleep(3600)
        try:
            await asyncio.to_thread(cleanup_expired_guests)
        except Exception:
            logging.getLogger(__name__).exception('Customer portal retention cleanup failed')

@app.on_event('startup')
async def start_backup_scheduler():
    app.state.backup_scheduler=asyncio.create_task(backup_scheduler())
    app.state.portal_cleanup_scheduler=asyncio.create_task(portal_cleanup_scheduler())

@app.on_event('shutdown')
async def stop_backup_scheduler():
    for name in ('backup_scheduler','portal_cleanup_scheduler'):
        task=getattr(app.state,name,None)
        if task:
            task.cancel()
            try:await task
            except asyncio.CancelledError:pass
from .personal_workspace import router as personal_workspace_router
app.include_router(personal_workspace_router)
from .personal_notes import router as personal_notes_router
app.include_router(personal_notes_router)
from .staff_messages import router as staff_messages_router
app.include_router(staff_messages_router)
from .journal_layout import router as journal_layout_router, layout_snapshot
app.include_router(journal_layout_router)
from .item_suggestions import router as item_suggestions_router
app.include_router(item_suggestions_router)
from .device_library import router as device_library_router
app.include_router(device_library_router)
from .mobile import router as mobile_router
app.include_router(mobile_router)
@app.get('/customer',include_in_schema=False)
@app.get('/customer/{path:path}',include_in_schema=False)
def customer_site_root(request:Request,path:str='',db:Session=Depends(db_session)):
    # Old printed links remain usable, but public pages are served only by site.
    origin=customer_origin(request,website_settings(db).public_url)
    if not origin:raise HTTPException(404,'Публичный сайт выключен')
    destination=origin+'/'+path.lstrip('/')
    if request.url.query:destination+='?'+request.url.query
    return RedirectResponse(destination,status_code=307,headers={'Referrer-Policy':'no-referrer'})

@app.get('/robots.txt',include_in_schema=False)
def root_robots():
    return Response('User-agent: *\nDisallow: /\n',media_type='text/plain; charset=utf-8')

STATIC=Path(__file__).parent/'static'
app.mount('/static',StaticFiles(directory=STATIC),name='static')
UI=Path(__file__).parent/'ui'
if (UI/'index.html').is_file(): app.mount('/ui',StaticFiles(directory=UI),name='ui')

@app.middleware('http')
async def security_headers(request, call_next):
    customer_path=request.url.path=='/customer' or request.url.path.startswith('/customer/')
    if request.method not in ('GET','HEAD','OPTIONS'):
        origin=request.headers.get('origin')
        # Use the actual inbound base for the Codespaces localhost rewrite.
        base=str(request.base_url) if configured_origin() else request_origin(request)
        site=request.headers.get('sec-fetch-site')
        if not origin_allowed(origin,base,site):
            # Log only normalized origins and an enumerated Fetch Metadata value;
            # never log cookies, CSRF tokens, payloads or query strings.
            logging.getLogger('uvicorn.error').warning(
                'SC origin rejected: request_id=%s method=%s origin=%s base=%s configured=%s fetch_site=%s',
                request.state.request_id, request.method, normalize_origin(origin) or ('absent' if origin is None else 'invalid'),
                normalize_origin(base) or 'invalid', configured_origin() or 'unset',
                site if site in ('same-origin','same-site','cross-site','none') else 'absent-or-unknown')
            return JSONResponse({'detail':'Недопустимый источник запроса'},403)
    res=await call_next(request)
    res.headers['X-Content-Type-Options']='nosniff'; res.headers['X-Frame-Options']='DENY'; res.headers['Referrer-Policy']='no-referrer' if customer_path else 'same-origin'
    if not request.url.path.startswith('/static/'): res.headers['Cache-Control']='no-store'
    if customer_path and 'Content-Security-Policy' in res.headers:
        return res
    if not request.url.path.startswith('/print/'):
        # Mantine and AG Grid generate styles at runtime. No inline scripts or eval.
        style="'self' 'unsafe-inline'" if customer_path or request.url.path in ('/','/mobile','/mobile/') and (UI/'index.html').is_file() or request.url.path.startswith('/ui/') else "'self'"
        res.headers['Content-Security-Policy']=f"default-src 'self'; script-src 'self'; style-src {style}; img-src 'self' blob: data:; connect-src 'self' ws: wss:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
    elif request.url.path=='/print/template-preview' and request.query_params.get('embedded')=='1' and res.status_code==200:
        # Only the fictional, authorized preview may be embedded in the same SC origin.
        res.headers['X-Frame-Options']='SAMEORIGIN'
        res.headers['Content-Security-Policy']="default-src 'none'; style-src 'unsafe-inline'; script-src 'none'; img-src data:; frame-ancestors 'self'; base-uri 'none'; form-action 'none'"
    else: res.headers['Content-Security-Policy']="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:; frame-ancestors 'none'; base-uri 'none'"
    return res

@app.exception_handler(StaleDataError)
@app.exception_handler(IntegrityError)
async def conflict(request,exc): return JSONResponse({'detail':'Конфликт данных. Обновите страницу и повторите действие.'},409)

install_diagnostics(app)

@app.get('/',include_in_schema=False)
def index():
    return FileResponse(UI/'index.html' if (UI/'index.html').is_file() else STATIC/'index.html')

@app.get('/mobile',include_in_schema=False)
@app.get('/mobile/',include_in_schema=False)
def mobile_index():
    if not (UI/'index.html').is_file():raise HTTPException(503,'Мобильный интерфейс не собран')
    return FileResponse(UI/'index.html')

@app.get('/legacy',include_in_schema=False)
def legacy(): return FileResponse(STATIC/'index.html')
@app.get('/healthz')
def health(db:Session=Depends(db_session)):
    db.execute(select(1)); return {'status':'ok'}

attempts=defaultdict(list)
@app.post('/api/login')
def login(body:s.Login,request:Request,response:Response,db:Session=Depends(db_session)):
    key=request.client.host if request.client else 'unknown'; t=time.monotonic()
    # Local single-worker mitigation; reverse-proxy rate limits required for Internet exposure.
    if len(attempts)>2000:
        for k in list(attempts):
            if not any(t-a<60 for a in attempts[k]): attempts.pop(k,None)
        if len(attempts)>2000: raise HTTPException(429,'Попробуйте позже')
    attempts[key]=[a for a in attempts[key] if t-a<60]
    if len(attempts[key])>=15: raise HTTPException(429,'Слишком много попыток входа')
    attempts[key].append(t)
    u=db.scalar(select(User).where(User.login==body.login.lower()))
    valid=verify(body.password,u.password_hash if u else DUMMY_HASH)
    if not u or not valid or not u.active: raise HTTPException(401,'Неверный логин или пароль')
    old=request.cookies.get(COOKIE)
    if old: db.execute(delete(LoginSession).where(LoginSession.token_hash==sha(old)))
    db.execute(delete(LoginSession).where(LoginSession.expires_at<=now()))
    token,session=new_session(db,u,settings.session_hours); event(db,u,'login','user',u.id); db.commit()
    response.set_cookie(COOKIE,token,httponly=True,secure=settings.cookie_secure or request_is_secure(request),samesite='strict',max_age=settings.session_hours*3600,path='/')
    return {'user':user_dict(u),'csrf':session.csrf}
@app.get('/api/me')
def me(request:Request,db:Session=Depends(db_session),u=Depends(current)):
    _,session=resolve(db,request.cookies.get(COOKIE)); return {'user':user_dict(u),'csrf':session.csrf,'permissions':[p for p in PERMISSIONS if can(u,p)]}
@app.post('/api/logout')
def logout(request:Request,response:Response,db:Session=Depends(db_session),u=Depends(current)):
    db.execute(delete(LoginSession).where(LoginSession.token_hash==sha(request.cookies[COOKIE]))); db.commit(); response.delete_cookie(COOKIE,path='/'); return {'ok':True}
@app.get('/api/meta')
def meta(db:Session=Depends(db_session),u=Depends(current)):
    o=org(db); return {'categories':category_labels(db),'equipment_catalog':equipment_catalog(db),'statuses':status_labels(db),'status_variants':status_variants(db),'part_statuses':PART_STATUSES,'doc_kinds':DOC_KINDS,'diagnosis_fee':o.diagnosis_fee,'organization':o.name,'timezone':o.timezone,'today':business_date(db),'intake_policy':public_policy(db),'storage_locations':o.storage_locations,'journal_layout':layout_snapshot(db) if can(u,'orders') else None,'device_library_enabled':o.device_library_enabled,'customer_tracking_enabled':website_settings(db).tracking}
def text_matches(column, q):
    return func.lower(column).contains(q.lower(), autoescape=True)


def search_phone(q):
    # Letters in a serial/model must not accidentally match a phone number.
    if re.fullmatch(r'[+\d\s().-]+', q):
        return phone_key(q)
    return ''


def serial_matches(q):
    return text_matches(Order.attributes['serial_number'].as_string(), q)


def client_search_conditions(q):
    conditions=[text_matches(Client.name,q)]
    key=search_phone(q)
    if key: conditions.extend([Client.phone_key.contains(key, autoescape=True),Client.id.in_(select(Order.client_id).where(text_matches(Order.attributes['legacy_phones'].as_string(),key)))])
    conditions.append(Client.id.in_(select(Order.client_id).where(serial_matches(q))))
    return conditions


@app.get('/api/clients')
def clients(q:str='',db:Session=Depends(db_session),u=Depends(require('orders'))):
    q=q.strip()[:100]
    if not q: return []
    return [client_dict(c) for c in db.scalars(select(Client).where(or_(*client_search_conditions(q))).order_by(Client.id.desc()).limit(20))]
@app.get('/api/client-directory')
def client_directory(q:str='',limit:int=50,offset:int=0,sort:s.Literal['new','name','visits','recent']='new',db:Session=Depends(db_session),u=Depends(require('orders'))):
    q=q.strip()[:100]; offset=max(0,offset); limit=min(100,max(1,limit))
    filters=[]
    if q:
        filters.append(or_(*client_search_conditions(q)))
    counts=select(Order.client_id.label('cid'),func.count(Order.id).label('orders'),func.max(case((Order.attributes['legacy_missing_intake'].as_boolean()==True,None),else_=Order.created_at)).label('last_order')).group_by(Order.client_id).subquery()
    ordering={'new':Client.id.desc(),'name':func.lower(Client.name).asc(),'visits':func.coalesce(counts.c.orders,0).desc(),'recent':counts.c.last_order.desc().nulls_last()}[sort]
    rows=db.execute(select(Client,counts.c.orders,counts.c.last_order).outerjoin(counts,counts.c.cid==Client.id).where(*filters).order_by(ordering,Client.id.desc()).offset(offset).limit(limit))
    return {'total':db.scalar(select(func.count(Client.id)).where(*filters)), 'items':[{**client_dict(c),'order_count':n or 0,'last_order':last} for c,n,last in rows]}

@app.get('/api/client-directory/{cid}')
def client_history(cid:int,limit:int=50,offset:int=0,q:str='',kind:s.Literal['all','repair','refill']='all',db:Session=Depends(db_session),u=Depends(require('orders'))):
    client=get(db,Client,cid)
    filters=[Order.client_id==cid]
    term=q.strip()[:100]
    if term:
        filters.append(or_(*order_identity_matches(term)))
    intake_kind=Order.attributes['intake_kind'].as_string()
    if kind=='refill':
        filters.append(intake_kind=='refill')
    elif kind=='repair':
        filters.append(or_(intake_kind.is_(None),intake_kind!='refill'))
    missing=case((Order.attributes['legacy_missing_intake'].as_boolean()==True,1),else_=0)
    total=db.scalar(select(func.count(Order.id)).where(*filters))
    page=select(Order).where(*filters).order_by(*order_search_rank(term),missing,Order.created_at.desc(),Order.id.desc()).offset(max(0,offset)).limit(min(100,max(1,limit)))
    return {'client':client_dict(client),'total':total,'orders':order_list(db,db.scalars(page),u)}

def order_identity_matches(q):
    conditions=[text_matches(Order.device,q),text_matches(Order.issue,q),serial_matches(q),text_matches(Order.attributes['custom_search'].as_string(),q)]
    if q.lstrip('#'):
        conditions.append(text_matches(Order.attributes['legacy_number'].as_string(),q.lstrip('#')))
    if re.fullmatch(r'[A-Za-z0-9]+-\d{1,9}',q.lstrip('#')):
        label,num=q.lstrip('#').rsplit('-',1);conditions.append((Order.series==label.upper()) & (Order.sequence==int(num)))
    if q.lstrip('#').isdigit() and len(q.lstrip('#'))<10: conditions.extend([Order.id==int(q.lstrip('#')),Order.sequence==int(q.lstrip('#'))])
    return conditions

def order_search_filters(q: str):
    q=q.strip()[:100]
    if not q: return []
    conditions=[*order_identity_matches(q),text_matches(Client.name,q)]
    key=search_phone(q)
    if key: conditions.extend([Client.phone_key.contains(key,autoescape=True),Client.id.in_(select(Order.client_id).where(text_matches(Order.attributes['legacy_phones'].as_string(),key)))])
    return [or_(*conditions)]

def order_search_rank(q):
    term=q.strip().lstrip('#')[:100]
    if not term:return []
    exact=[func.lower(Order.attributes['legacy_number'].as_string())==term.lower(),func.lower(Order.attributes['serial_number'].as_string())==term.lower()]
    if term.isdigit() and len(term)<10:
        n=int(term);exact.extend([Order.id==n,Order.sequence==n,Order.attributes['legacy_number'].as_string()==str(n)])
    elif re.fullmatch(r'[A-Za-z0-9]+-\d{1,9}',term):
        series,num=term.rsplit('-',1);exact.append((Order.series==series.upper()) & (Order.sequence==int(num)))
    return [case((or_(*exact),0),else_=1)]

def custom_field_filters(db,field,value):
    if not field:return []
    category,sep,key=field.partition(':')
    policy=public_policy(db).get(category,{})
    if not sep or not any(f['key']==key and f.get('active',True) and f.get('searchable',True) for f in policy.get('fields',[])):
        raise HTTPException(422,'Неизвестное поле фильтра')
    expr=Order.attributes['custom_values'][key].as_string()
    return [Order.category==category,text_matches(expr,value[:1000]) if value else expr.is_not(None)]

def status_variant_filters(db,key):
    if not key:return []
    item=next((v for v in status_variants(db) if v['key']==key),None)
    if not item:raise HTTPException(422,'Неизвестный дополнительный статус')
    return [Order.status==Order.attributes['_status_variant']['base'].as_string(),Order.attributes['_status_variant']['key'].as_string()==key]

def category_filters(category):
    if category=='repair': return [Order.category!='cartridge']
    if category=='cartridge': return [Order.category=='cartridge']
    if category: raise HTTPException(422,'Неизвестная категория')
    return []

def assignment_filters(assignment,u):
    if assignment=='mine': return [Order.assignee_id==u.id]
    if assignment=='accepted': return [Order.created_by==u.id,or_(Order.attributes['legacy_unknown_reception'].as_boolean().is_(None),Order.attributes['legacy_unknown_reception'].as_boolean()==False)]
    if assignment=='unassigned': return [Order.assignee_id.is_(None)]
    if assignment: raise HTTPException(422,'Неизвестный фильтр исполнителя')
    return []

def warranty_filters(warranty):
    if not warranty:return []
    if warranty=='returns':return [Order.return_order_id.is_not(None)]
    if warranty in ('pending','covered','not_covered'):return [Order.return_order_id.is_not(None),Order.warranty_decision==warranty]
    raise HTTPException(422,'Неизвестный фильтр гарантии')

@app.get('/api/order-summary')
def order_summary(q:str='',assignment:str='',category:str='',extra_field:str='',extra_value:str='',status_variant:str='',warranty:str='',scope:s.Literal['auto','active','archived','all']='auto',queue:str='',db:Session=Depends(db_session),u=Depends(require('orders'))):
    counts=dict.fromkeys(STATUSES,0)
    rows=db.execute(select(Order.status,func.count(Order.id)).join(Client).where(*order_search_filters(q),*assignment_filters(assignment,u),*category_filters(category),*warranty_filters(warranty),*custom_field_filters(db,extra_field,extra_value),*status_variant_filters(db,status_variant),*([] if queue and scope=='auto' else archive_filters(scope,q)),*queue_filters(db,queue)).group_by(Order.status))
    counts.update(dict(rows.all()))
    return counts

@app.get('/api/orders')
def orders(q:str='',status:str='',assignment:str='',category:str='',extra_field:str='',extra_value:str='',status_variant:str='',warranty:str='',limit:int=100,offset:int=0,scope:s.Literal['auto','active','archived','all']='auto',queue:str='',sort:s.Literal['recent','oldest','number','device','client','total_high','total_low']='recent',db:Session=Depends(db_session),u=Depends(require('orders'))):
    query=select(Order).join(Client).where(*order_search_filters(q),*assignment_filters(assignment,u),*category_filters(category),*warranty_filters(warranty),*custom_field_filters(db,extra_field,extra_value),*status_variant_filters(db,status_variant),*([] if queue and scope=='auto' else archive_filters(scope,q)),*queue_filters(db,queue))
    if status:
        if status not in STATUSES: raise HTTPException(422,'Неизвестный статус')
        query=query.where(Order.status==status)
    if sort in ('total_high','total_low'):
        totals=select(OrderLine.order_id.label('oid'),func.sum(OrderLine.qty*OrderLine.unit_price-OrderLine.discount).label('amount')).group_by(OrderLine.order_id).subquery()
        query=query.outerjoin(totals,totals.c.oid==Order.id)
        ordering=totals.c.amount.desc().nulls_last() if sort=='total_high' else totals.c.amount.asc().nulls_last()
    else:
        ordering={'recent':Order.created_at.desc(),'oldest':Order.created_at.asc(),'number':Order.id.desc(),'device':func.lower(Order.device).asc(),'client':func.lower(Client.name).asc()}[sort]
    missing=case((Order.attributes['legacy_missing_intake'].as_boolean()==True,1),else_=0)
    order_by=order_search_rank(q) if sort=='recent' else []
    if sort in ('recent','oldest'):order_by.append(missing)
    return order_list(db,db.scalars(query.order_by(*order_by,ordering,Order.id.desc()).offset(max(0,offset)).limit(min(200,max(1,limit)))),u)
@app.post('/api/orders',status_code=201)
def intake(body:s.Intake,db:Session=Depends(db_session),u=Depends(require('intake'))):
    source=None; evidence=None
    if body.return_line_id and not body.return_order_id:
        raise HTTPException(422,'Выберите исходную заявку')
    if body.return_order_id:
        source=get(db,Order,body.return_order_id)
        if source.status!='issued': raise HTTPException(422,'Исходная заявка ещё не выдана')
        if body.client_id!=source.client_id: raise HTTPException(422,'Клиент должен совпадать с исходной заявкой')
        if body.category!=source.category or body.device!=source.device: raise HTTPException(422,'Оборудование должно совпадать с исходной заявкой')
        candidates=lines(db,source.id)
        if body.return_line_id:
            candidates=[x for x in candidates if x.id==body.return_line_id]
            if not candidates: raise HTTPException(422,'Позиция не относится к исходной заявке')
        evidence={'issued_on':source.issued_on.isoformat() if source.issued_on else None,
                  'lines':[{'id':x.id,'title':x.title,'months':x.warranty_months,'until':warranty_until(source.issued_on,x.warranty_months)} for x in candidates],
                  'selected_line_id':body.return_line_id}
    from .assignment import validate_assignee
    validate_assignee(db,body.assignee_id)
    validate_category(db,body.category,active=not bool(source))
    base_policy=public_policy(db)[body.category]
    selected_type=select_equipment_type(base_policy,body.equipment_type,source.attributes.get('_equipment_type') if source else None)
    policy=policy_for_type(base_policy,body.equipment_type)
    validate_location(db,body.storage_key)
    details=extra_details(policy,body.extra_fields)
    c=resolve_intake_client(db,body.client_id,body.name,body.phone)
    o=Order(client_id=c.id,created_by=u.id,assignee_id=body.assignee_id,category=body.category,device=body.device,issue=body.issue,kit=body.kit,condition=body.condition,attributes={**body.attributes,**extra_projection(base_policy,details),**({'_equipment_type':{'key':selected_type['key'],'label':selected_type['label']}} if selected_type else {})},diagnosis_fee=body.diagnosis_fee if body.diagnosis_fee is not None else policy['diagnosis_fee'],diagnosis_conditional=body.diagnosis_conditional if body.diagnosis_conditional is not None else policy['diagnosis_conditional'],storage_key=body.storage_key,intake_details=details,diagnosis_price_id=policy['diagnosis_price_id'],diagnosis_title=policy['diagnosis_title'])
    if source:
        o.return_order_id=source.id; o.return_evidence=evidence; o.warranty_decision='pending'
    assign_number(db,o);db.add(o); db.flush(); event(db,u,'order.created','order',o.id)
    if o.assignee_id is not None:
        event(db,u,'order.updated','order',o.id,{'assignee_id':[None,o.assignee_id]})
        notify_staff(db,u,{o.assignee_id},o,'order_assigned','Назначен ремонт: '+o.device)
    if source: event(db,u,'warranty.return_created','order',o.id,{'source_order_id':source.id,'line_id':body.return_line_id})
    doc=create_document(db,o,'intake',u); db.commit()
    return {'order':order_dict(db,o,u,True),'document_id':doc.id}
@app.get('/api/orders/{oid}')
def order_get(oid:int,db:Session=Depends(db_session),u=Depends(require('orders'))): return order_dict(db,get(db,Order,oid),u,True)
@app.patch('/api/orders/{oid}')
def order_patch(oid:int,body:s.OrderPatch,db:Session=Depends(db_session),u=Depends(require('orders'))):
    o=get(db,Order,oid); check_version(o,body.version); changes={}
    old_variant=order_variant(db,o)
    variant=None
    if body.status_variant:
        variant=next((v for v in status_variants(db) if v['key']==body.status_variant and v['active']),None)
        if not variant:raise HTTPException(422,'Дополнительный статус отключён')
        if body.status is not None and variant['base']!=body.status:raise HTTPException(422,'Статус не соответствует базовому этапу')
        body.status=variant['base']
    if body.status is not None and body.status!=o.status:
        if body.status not in order_transitions(o): raise HTTPException(422,'Недопустимый переход статуса')
        if body.status=='cancelled' and (payments.historical_unknown(o) or payments.received(db,o)>0): raise HTTPException(422,'Сначала урегулируйте полученные платежи')
        if body.status=='issued':
            if o.warranty_decision=='pending': raise HTTPException(422,'Укажите результат рассмотрения гарантии перед выдачей')
            o.issued_on=date.fromisoformat(business_date(db));release_storage(db,u,o)
        if o.status=='issued' and body.status!='issued':
            changes['issued_on']=[o.issued_on.isoformat() if o.issued_on else None,None]
            o.issued_on=None
        changes['status']=[o.status,body.status]; o.status=body.status
        o.ready_since=now() if o.status=='ready' else None
        if o.status in ('issued','cancelled'):o.callback_on=None
    if body.status_variant is not None or 'status' in changes:
        if old_variant!=variant:
            o.attributes={**o.attributes,'_status_variant':variant} if variant else {k:v for k,v in o.attributes.items() if k!='_status_variant'}
            changes['status_variant']=[old_variant['label'] if old_variant else None,variant['label'] if variant else None]
    # Intake facts remain correctable even on closed orders; documents and payments remain snapshots.
    for k in ('diagnosis','internal_note','device','issue','kit','condition'):
        v=getattr(body,k)
        if v is not None and v!=getattr(o,k):
            changes[k]=[getattr(o,k),v]; setattr(o,k,v)
    if body.serial_number is not None and body.serial_number!=o.attributes.get('serial_number',''):
        changes['serial_number']=[o.attributes.get('serial_number',''),body.serial_number]
        o.attributes={**o.attributes,'serial_number':body.serial_number}
    policy=public_policy(db)[o.category] if body.equipment_type is not None or body.extra_fields is not None else None
    equipment=o.attributes.get('_equipment_type') or {}
    if body.equipment_type is not None and body.equipment_type!=equipment.get('key',''):
        selected=select_equipment_type(policy,body.equipment_type,equipment)
        replacement={'key':selected['key'],'label':selected['label']} if selected else {}
        o.attributes={**o.attributes,'_equipment_type':replacement}
        changes['equipment_type']=[equipment.get('label'),replacement.get('label')]
        equipment=replacement
    if body.extra_fields is not None:
        previous=o.intake_details or []
        revised=extra_details(policy_for_type(policy,equipment.get('key','')),body.extra_fields,previous)
        if revised!=previous:
            o.intake_details=revised
            o.attributes={**o.attributes,**extra_projection(policy,revised)}
            changes['extra_fields']=[previous,revised]
    if 'assignee_id' in body.model_fields_set and body.assignee_id!=o.assignee_id:
        if body.assignee_id is not None:
            from .assignment import validate_assignee
            validate_assignee(db,body.assignee_id)
        if has_accrual(db,o.id) or (changes.get('status') or [o.status])[0]=='issued':
            freeze_performers(db,o)
        changes['assignee_id']=[o.assignee_id,body.assignee_id]; o.assignee_id=body.assignee_id
    if changes:
        if 'status' in changes and o.status in ('issued','cancelled'):
            for p in db.scalars(select(PartRequest).where(PartRequest.order_id==oid)):
                resolve_superseded(db,u,o,p,'Ремонт закрыт')
        if 'status' in changes and o.status in ('ready','approval'):
            notify_staff(db,u,{o.created_by},o,'order_ready' if o.status=='ready' else 'order_approval','Ремонт готов: '+o.device if o.status=='ready' else 'Требуется согласование: '+o.device)
        if 'assignee_id' in changes and o.assignee_id:
            notify_staff(db,u,{o.assignee_id},o,'order_assigned','Назначен ремонт: '+o.device)
        if 'status' in changes and o.status in ('ready','issued'):snapshot_refill(db,u,o)
        if ('status' in changes or 'assignee_id' in changes and o.status=='ready' and o.wage_trigger) and o.status in ('ready','issued'):accrue_on_close(db,u,o)
        touch(o); event(db,u,'order.updated','order',oid,changes); db.commit()
    return order_dict(db,o,u,True)
@app.post('/api/orders/{oid}/claim')
def claim_order(oid:int,body:s.Version,db:Session=Depends(db_session),u=Depends(require('orders'))):
    from .assignment import validate_claim
    o=get(db,Order,oid)
    check_version(o,body.version)
    validate_claim(o,u)
    # Use the same optimistic version, notification, audit and financial rules
    # as a normal assignment. No implicit transition of the repair status.
    return order_patch(oid,s.OrderPatch(version=body.version,assignee_id=u.id),db,u)

@app.patch('/api/orders/{oid}/warranty-decision')
def warranty_decision(oid:int,body:s.WarrantyDecision,db:Session=Depends(db_session),u=Depends(require('orders'))):
    o=get(db,Order,oid); check_version(o,body.version)
    if not o.return_order_id or o.status in ('issued','cancelled'): raise HTTPException(422,'Нет открытого гарантийного обращения')
    if o.warranty_decision!=body.decision:
        previous=o.warranty_decision; o.warranty_decision=body.decision; touch(o)
        event(db,u,'warranty.decision','order',oid,{'previous':previous,'decision':body.decision,'note':body.note}); db.commit()
    return order_dict(db,o,u,True)

def update_full_payment(db,u,o,amount,total):
    # Advance may be entered before the estimate exists. Only a positive,
    # fully covered estimate is eligible for payment-dependent accrual.
    was_paid=o.paid_at is not None
    full=total>0 and amount==total
    if full:
        if not was_paid:o.paid_at=now();o.paid_by=u.id
        o.paid_total=total
        if o.status in ('ready','issued'):snapshot_refill(db,u,o);accrue_on_close(db,u,o)
    elif was_paid:
        reverse_accrual(db,u,o);o.paid_at=None;o.paid_by=None;o.paid_total=None
    return full

@app.post('/api/orders/{oid}/payments')
def add_payment(oid:int,body:payments.PaymentEntryIn,db:Session=Depends(db_session),u=Depends(require('orders'))):
    o=get(db,Order,oid);check_version(o,body.version)
    if payments.historical_unknown(o):raise HTTPException(422,'Сведения о прежней оплате неполные. Нужна проверка руководителем.')
    current=payments.received(db,o);items=lines(db,oid);total=total_for(items)
    if body.kind=='receipt':
        if o.status=='cancelled':raise HTTPException(422,'Заявка отменена')
        if o.paid_at or items and body.amount>max(0,total-current):raise HTTPException(422,'Сумма превышает остаток к оплате')
        signed=body.amount
    else:
        if body.amount>current:raise HTTPException(422,'Сумма превышает полученные платежи')
        signed=-body.amount
    payments.append(db,o,u,signed,body.kind,body.method,body.note)
    update_full_payment(db,u,o,current+signed,total)
    touch(o);event(db,u,'payment.'+body.kind,'order',oid,{'amount':signed,'received':current+signed,'method':body.method,'note':body.note});db.commit()
    return order_dict(db,o,u,True)

@app.patch('/api/orders/{oid}/payment')
def confirm_payment(oid:int,body:s.PaymentIn,db:Session=Depends(db_session),u=Depends(require('orders'))):
    o=get(db,Order,oid);check_version(o,body.version)
    if payments.historical_unknown(o):raise HTTPException(422,'Оплата уже отмечена в старой базе, дата неизвестна. Повторная оплата запрещена.')
    if body.paid and o.status=='cancelled':raise HTTPException(422,'Заявка отменена')
    if body.issue and (not body.paid or o.status!='ready' or o.warranty_decision=='pending'):raise HTTPException(422,'Выдача доступна для готового ремонта с решённой гарантией')
    current=payments.received(db,o);total=total_for(lines(db,oid));previous=o.paid_total
    if body.paid and total<=0:raise HTTPException(422,'Нет суммы к оплате')
    if body.paid and current>total:raise HTTPException(422,'Сначала урегулируйте переплату')
    if body.issue:
        o.attributes={k:v for k,v in o.attributes.items() if k!='_status_variant'}
        o.status='issued';o.issued_on=date.fromisoformat(business_date(db));o.ready_since=None;o.callback_on=None;release_storage(db,u,o)
        for p in db.scalars(select(PartRequest).where(PartRequest.order_id==oid)):resolve_superseded(db,u,o,p,'Ремонт закрыт')
        event(db,u,'order.updated','order',oid,{'status':['ready','issued']})
    if body.paid and o.paid_at:
        if body.issue:snapshot_refill(db,u,o);accrue_on_close(db,u,o);touch(o);db.commit()
        return order_dict(db,o,u,True)
    if not body.paid and not o.paid_at:return order_dict(db,o,u,True)
    if body.paid:
        if total>current:payments.append(db,o,u,total-current,'receipt')
        update_full_payment(db,u,o,max(total,current),total)
    else:
        if current:payments.append(db,o,u,-current,'correction',note='Исправление отметки полной оплаты')
        update_full_payment(db,u,o,0,total)
    touch(o);event(db,u,'payment.confirmed' if body.paid else 'payment.corrected','order',oid,{'previous_total':previous,'paid_total':o.paid_total});db.commit()
    return order_dict(db,o,u,True)

@app.patch('/api/orders/{oid}/lines/{lid}/warranty')
def set_warranty(oid:int,lid:int,body:s.WarrantyIn,db:Session=Depends(db_session),u=Depends(require('orders'))):
    o=get(db,Order,oid); check_version(o,body.version)
    if o.status=='cancelled': raise HTTPException(422,'Заявка отменена')
    line=get(db,OrderLine,lid)
    if line.order_id!=oid: raise HTTPException(404,'Позиция не найдена')
    if line.warranty_months!=body.months:
        before=line.warranty_months; line.warranty_months=body.months; touch(o)
        event(db,u,'warranty.updated','order',oid,{'line_id':lid,'title':line.title,'months':[before,body.months]}); db.commit()
    return order_dict(db,o,u,True)

@app.get('/api/prices')
def prices(q:str='',category:str='',include_inactive:bool=Query(False,alias='all'),db:Session=Depends(db_session),u=Depends(require('orders'))):
    q=q.strip().casefold(); qry=select(PriceItem).order_by(PriceItem.category,PriceItem.model,PriceItem.title)
    if category: qry=qry.where(PriceItem.category==category)
    if not (include_inactive and can(u,'pricing')): qry=qry.where(PriceItem.active==True)
    def matches(p):
        hay=' '.join([p.model,p.title,*p.aliases])
        if category=='cartridge':
            key=cartridge_search_key(hay)
            return exact_tariff_model(q,p.model,p.aliases) or not any(word not in key for word in cartridge_search_key(q).split())
        return not q or all(word in hay.casefold() for word in q.split())
    result=[]
    for p in db.scalars(qry):
        if not matches(p):continue
        item=price_dict(p,u)
        if category=='cartridge' and q:item['model_match']=exact_tariff_model(q,p.model,p.aliases)
        result.append(item)
    if category=='cartridge' and q:result.sort(key=lambda p:not p['model_match'])
    return result[:500]
@app.post('/api/prices',status_code=201)
def price_create(body:s.PriceIn,db:Session=Depends(db_session),u=Depends(require('pricing'))):
    validate_category(db,body.category,active=True)
    if body.wage_mode=='percent' and body.wage_value>100 or body.wage_mode in ('inherit','none') and body.wage_value:raise HTTPException(422,'Некорректное правило начисления')
    p=PriceItem(**body.model_dump()); db.add(p); db.flush(); event(db,u,'price.created','price',p.id); db.commit(); return price_dict(p,u)
@app.put('/api/prices/{pid}')
def price_update(pid:int,body:s.PriceIn,db:Session=Depends(db_session),u=Depends(require('pricing'))):
    if body.wage_mode=='percent' and body.wage_value>100 or body.wage_mode in ('inherit','none') and body.wage_value:raise HTTPException(422,'Некорректное правило начисления')
    p=get(db,PriceItem,pid)
    validate_category(db,body.category,active=body.category!=p.category)
    for k,v in body.model_dump().items(): setattr(p,k,v)
    event(db,u,'price.updated','price',p.id); db.commit(); return price_dict(p,u)
def editable(o):
    if o.status in ('issued','cancelled'): raise HTTPException(422,'Заявка закрыта')
def price_editable(o):
    editable(o)
    if o.paid_at or o.attributes.get('legacy_payment_state')=='paid': raise HTTPException(422,'Сначала исправьте отметку об оплате')
@app.post('/api/orders/{oid}/lines',status_code=201)
def add_line(oid:int,body:s.LineIn,db:Session=Depends(db_session),u=Depends(require('orders'))):
    o=get(db,Order,oid); check_version(o,body.version); price_editable(o)
    if body.price_item_id is not None:
        p=get(db,PriceItem,body.price_item_id)
        if not p.active or p.category!=o.category: raise HTTPException(422,'Позиция недоступна для категории')
        is_diagnosis=o.diagnosis_price_id==p.id
        if is_diagnosis and (body.qty!=1 or any(x.is_diagnosis or x.price_item_id==p.id for x in lines(db,oid))):raise HTTPException(422,'Диагностика добавляется один раз')
        x=OrderLine(order_id=oid,price_item_id=p.id,title=(o.diagnosis_title or p.title) if is_diagnosis else p.title,qty=body.qty,unit_price=o.diagnosis_fee if is_diagnosis else p.price,unit_cost=p.cost,line_kind=p.line_kind,is_diagnosis=is_diagnosis)
    else:
        if not body.title or body.unit_price is None: raise HTTPException(422,'Укажите название и цену')
        if body.unit_cost and not can(u,'pricing'): raise HTTPException(403,'Нет права указывать себестоимость')
        x=OrderLine(order_id=oid,title=body.title,qty=body.qty,unit_price=body.unit_price,unit_cost=body.unit_cost,line_kind=body.line_kind)
    x.warranty_months=body.warranty_months
    db.add(x); touch(o); event(db,u,'line.added','order',oid,{'title':x.title}); db.commit(); return order_dict(db,o,u,True)
@app.patch('/api/orders/{oid}/lines/{lid}')
def edit_line(oid:int,lid:int,body:s.LinePatch,db:Session=Depends(db_session),u=Depends(require('orders'))):
    o=get(db,Order,oid); check_version(o,body.version); price_editable(o)
    x=get(db,OrderLine,lid)
    if x.order_id!=oid: raise HTTPException(404,'Позиция не найдена')
    if x.is_diagnosis and body.qty!=1:raise HTTPException(422,'Диагностика добавляется один раз')
    if body.discount>body.qty*body.unit_price: raise HTTPException(422,'Скидка превышает стоимость позиции')
    before=fields(x,'title','qty','unit_price','discount','line_kind')
    after=body.model_dump(exclude={'version'},exclude_none=True)
    after.setdefault('line_kind',x.line_kind)
    if before!=after:
        for k,v in after.items(): setattr(x,k,v)
        if x.line_kind!='labor' and not has_accrual(db,oid):x.performed_by_id=None
        touch(o); event(db,u,'line.updated','order',oid,{'line_id':lid,'title':x.title,'before':before,'after':after,
            'previous_total':before['qty']*before['unit_price']-before['discount'],
            'new_total':x.qty*x.unit_price-x.discount}); db.commit()
    return order_dict(db,o,u,True)

@app.patch('/api/orders/{oid}/lines/{lid}/performer')
def set_line_performer(oid:int,lid:int,body:s.LinePerformer,db:Session=Depends(db_session),u=Depends(require('orders'))):
    o=get(db,Order,oid);check_version(o,body.version);editable(o)
    x=get(db,OrderLine,lid)
    if x.order_id!=oid:raise HTTPException(404,'Позиция не найдена')
    if x.line_kind!='labor':raise HTTPException(422,'Исполнитель назначается только на работу инженера')
    if has_accrual(db,oid):raise HTTPException(409,'Начисление уже зафиксировано. Для исправления обратитесь к руководителю')
    from .assignment import validate_assignee
    validate_assignee(db,body.performed_by_id)
    if x.performed_by_id!=body.performed_by_id:
        previous=x.performed_by_id or o.assignee_id
        x.performed_by_id=body.performed_by_id
        current=x.performed_by_id or o.assignee_id
        touch(o);event(db,u,'line.performer_changed','order',oid,{'line_id':lid,'title':x.title,'performed_by_id':[previous,current]})
        if current and current!=previous:
            notify_staff(db,u,{current},o,'order_assigned','Назначена работа: '+x.title)
        if o.status=='ready':accrue_on_close(db,u,o)
        db.commit()
    return order_dict(db,o,u,True)

@app.delete('/api/orders/{oid}/lines/{lid}')
def remove_line(oid:int,lid:int,version:int,db:Session=Depends(db_session),u=Depends(require('orders'))):
    o=get(db,Order,oid); check_version(o,version); price_editable(o); x=get(db,OrderLine,lid)
    if x.order_id!=oid: raise HTTPException(404,'Позиция не найдена')
    event(db,u,'line.removed','order',oid,{'title':x.title}); db.delete(x); touch(o); db.commit(); return order_dict(db,o,u,True)
def rule_values(body,db):
    if body.category:validate_category(db,body.category)
    d=body.model_dump(exclude={'revision'},mode='json'); d['starts']=d['starts'] or ''; d['ends']=d['ends'] or ''
    if d['starts'] and d['ends'] and d['starts']>d['ends']: raise HTTPException(422,'Неверный период действия')
    if d['item_id']:
        p=get(db,PriceItem,d['item_id'])
        if d['discount']>p.price: raise HTTPException(422,'Скидка превышает цену')
    elif d['discount']: raise HTTPException(422,'Скидка требует позицию прайса')
    return d
@app.get('/api/rules')
def rules(db:Session=Depends(db_session),u=Depends(require('pricing'))): return [rule_dict(r) for r in db.scalars(select(CommercialRule).order_by(CommercialRule.priority.desc(),CommercialRule.id))]
@app.post('/api/rules',status_code=201)
def rule_create(body:s.RuleIn,db:Session=Depends(db_session),u=Depends(require('pricing'))):
    r=CommercialRule(**rule_values(body,db)); db.add(r); db.flush(); event(db,u,'rule.created','rule',r.id,rule_dict(r)); db.commit(); return rule_dict(r)
@app.put('/api/rules/{rid}')
def rule_update(rid:int,body:s.RulePatch,db:Session=Depends(db_session),u=Depends(require('pricing'))):
    r=get(db,CommercialRule,rid)
    if r.revision!=body.revision: raise HTTPException(409,'Правило изменено')
    old=rule_dict(r)
    for k,v in rule_values(body,db).items(): setattr(r,k,v)
    r.revision+=1; event(db,u,'rule.updated','rule',r.id,{'before':old,'after':rule_dict(r)}); db.commit(); return rule_dict(r)
@app.post('/api/orders/{oid}/rules/{rid}')
def apply_rule(oid:int,rid:int,body:s.Version,db:Session=Depends(db_session),u=Depends(require('orders'))):
    o=get(db,Order,oid); check_version(o,body.version); price_editable(o); r=get(db,CommercialRule,rid); ll=lines(db,oid)
    if not applicable(r,o.category,total_for(ll),business_date(db)) or not r.item_id or rid in {x.rule_id for x in ll}: raise HTTPException(422,'Правило недоступно')
    p=get(db,PriceItem,r.item_id)
    if not p.active or r.discount>p.price: raise HTTPException(422,'Цена изменилась. Проверьте правило в настройках')
    if p.id==o.diagnosis_price_id:raise HTTPException(422,'Добавьте диагностику отдельно по условиям приёма')
    db.add(OrderLine(order_id=oid,price_item_id=p.id,title=p.title,qty=1,unit_price=p.price,unit_cost=p.cost,line_kind=p.line_kind,discount=r.discount,rule_id=r.id,rule_revision=r.revision)); touch(o); event(db,u,'rule.applied','order',oid,{'rule_id':r.id,'revision':r.revision,'discount':r.discount}); db.commit(); return order_dict(db,o,u,True)
@app.get('/api/parts/overview')
def purchase_overview(db:Session=Depends(db_session),u=Depends(require('buy'))):
    pending=select(PartAlternative.id).where(PartAlternative.part_id==PartRequest.id,PartAlternative.state=='pending').exists()
    active=Order.status.not_in(('issued','cancelled'))
    ready=active & (PartRequest.status=='approved') & ~pending
    approval=active & ((PartRequest.status=='requested') | (pending & PartRequest.status.in_(('approved','ordered'))))
    counts=select(func.count().filter(ready).label('approved'),func.count().filter(approval).label('requested'),
                  func.count().filter(PartRequest.status=='ordered').label('ordered'),
                  func.count().filter(PartRequest.status=='purchased').label('purchased')).select_from(PartRequest).join(Order,Order.id==PartRequest.order_id)
    priority=select(PartRequest.id,PartRequest.title,PartRequest.qty,PartRequest.order_id,PartRequest.estimated,Order.device).join(Order,Order.id==PartRequest.order_id).where(ready).order_by(PartRequest.id).limit(5)
    return {**db.execute(counts).mappings().one(),'priority':db.execute(priority).mappings().all()}

@app.get('/api/parts')
def parts(db:Session=Depends(db_session),u=Depends(current)):
    if not (can(u,'buy') or can(u,'orders')): raise HTTPException(403,'Недостаточно прав')
    query=select(PartRequest,Order.device,Order.status,User.name).join(Order,Order.id==PartRequest.order_id).join(User,User.id==PartRequest.created_by)
    if not can(u,'orders'): query=query.where(PartRequest.status!='recommended')
    # Active requests must never disappear behind a historical record limit.
    waiting=set(db.scalars(select(PartAlternative.part_id).where(PartAlternative.state=='pending')))
    return [{**part_dict(p),'alternative_pending':p.id in waiting,'device':device,'order_status':status,'requested_by':name} for p,device,status,name in db.execute(query.order_by(PartRequest.id.desc()))]
@app.get('/api/parts/order-context/{oid}')
def procurement_order_context(oid:int,db:Session=Depends(db_session),u=Depends(require('buy'))):
    o=get(db,Order,oid)
    requests=list(db.scalars(select(PartRequest).where(PartRequest.order_id==oid,PartRequest.status!='recommended').order_by(PartRequest.id)))
    if not requests: raise HTTPException(404,'Закупки для заявки не найдены')
    # Restricted projection: no client, retail prices, diagnosis, or private notes.
    return {'id':o.id,'device':o.device,'status':o.status,'category':o.category,'parts':[{**part_dict(p),'alternative_pending':bool(pending(db,p.id))} for p in requests]}

@app.post('/api/orders/{oid}/parts',status_code=201)
def request_part(oid:int,body:s.PartIn,db:Session=Depends(db_session),u=Depends(require('orders'))):
    o=get(db,Order,oid); check_version(o,body.version); editable(o); p=PartRequest(order_id=oid,created_by=u.id,**body.model_dump(exclude={'version'})); db.add(p); db.flush(); touch(o); event(db,u,'part.'+p.status,'order',oid,{'part_id':p.id,'title':p.title}); db.commit(); return order_dict(db,o,u,True)
@app.post('/api/orders/{oid}/parts/{pid}/submit')
def submit_part(oid:int,pid:int,body:s.Version,db:Session=Depends(db_session),u=Depends(require('orders'))):
    o=get(db,Order,oid); editable(o); p=get(db,PartRequest,pid)
    if p.order_id!=oid: raise HTTPException(404,'Деталь не найдена в заявке')
    check_version(p,body.version)
    if p.status!='recommended': raise HTTPException(422,'Можно отправить только рекомендацию')
    p.status='requested'; touch(o); event(db,u,'part.requested','order',oid,{'part_id':pid,'title':p.title}); db.commit()
    return order_dict(db,o,u,True)
@app.patch('/api/parts/{pid}')
def part_patch(pid:int,body:s.PartPatch,db:Session=Depends(db_session),u=Depends(require('buy'))):
    p=get(db,PartRequest,pid); check_version(p,body.version); changes={}
    if p.status=='recommended': raise HTTPException(403,'Сначала отправьте рекомендацию в закупки из заявки')
    target=body.status or p.status
    if target in ('recommended','requested','cancelled') and (body.payment=='paid' or body.actual is not None): raise HTTPException(422,'Оплату и фактическую стоимость указывают после согласования')
    if target=='cancelled' and p.payment=='paid': raise HTTPException(422,'Нельзя отменить оплаченную закупку без урегулирования оплаты')
    if get(db,Order,p.order_id).status in ('issued','cancelled') and target in ('approved','ordered','purchased') and target!=p.status: raise HTTPException(422,'Ремонт закрыт')
    if body.status is not None and body.status!=p.status:
        if body.status not in PART_TRANSITIONS[p.status]: raise HTTPException(422,'Недопустимый переход закупки')
        if body.status=='approved' and not can(u,'pricing'): raise HTTPException(403,'Согласование доступно руководителю')
        if body.status=='purchased' and body.actual is None and p.actual is None: raise HTTPException(422,'Укажите фактическую стоимость')
        changes['status']=[p.status,body.status]; p.status=body.status
    if body.estimated is not None and body.estimated!=p.estimated:
        if target not in ('requested','approved','ordered') or p.actual is not None or p.payment=='paid': raise HTTPException(422,'Плановую стоимость можно уточнить до покупки и оплаты')
        changes['estimated']=[p.estimated,body.estimated]; p.estimated=body.estimated
    if body.purchased_title is not None and body.purchased_title!=p.title:
        if target not in ('ordered','purchased'): raise HTTPException(422,'Укажите фактическую деталь при заказе или покупке')
        changes['title']=[p.title,body.purchased_title];p.title=body.purchased_title
    for k in ('payment','actual','supplier'):
        v=getattr(body,k)
        if v is not None and v!=getattr(p,k): changes[k]=v; setattr(p,k,v)
    if changes:
        if 'payment' in changes:p.paid_at=now() if p.payment=='paid' else None
        o=get(db,Order,p.order_id)
        if p.status in ('ordered','purchased','delivered','cancelled') or p.actual is not None or p.payment=='paid':
            resolve_superseded(db,u,o,p,'Закупка выполнена или изменена без ожидания ответа')
        if 'status' in changes and p.status=='delivered': notify_staff(db,u,reviewers(db,o,p),o,'part_delivered','Запчасть доставлена: '+p.title,p.id)
        if 'status' in changes and p.status=='approved': notify_staff(db,u,buyers(db),o,'part_approved','Закупка согласована: '+p.title,p.id)
        event(db,u,'part.updated','order',p.order_id,{'part_id':p.id,**changes}); db.commit()
    return part_dict(p)
@app.post('/api/orders/{oid}/documents',status_code=201)
def doc_create(oid:int,body:s.DocIn,db:Session=Depends(db_session),u=Depends(require('orders'))):
    o=get(db,Order,oid); check_version(o,body.version); touch(o); db.flush(); d=create_document(db,o,body.kind,u); db.commit(); return doc_dict(d)
@app.get('/api/documents/{did}')
def doc_get(did:int,db:Session=Depends(db_session),u=Depends(require('orders'))):
    d=get(db,Document,did); return {**doc_dict(d),'snapshot':d.snapshot}
@app.get('/print/label/{oid}',response_class=HTMLResponse)
def print_label(oid:int,request:Request,db:Session=Depends(db_session),u=Depends(require('orders'))):
    return HTMLResponse(render_label(get(db,Order,oid),public_origin(request),request.query_params.get('auto')=='1',org(db).intake_policy.get('_printing',{})))

@app.get('/print/{did}',response_class=HTMLResponse)
def print_doc(did:int,request:Request,db:Session=Depends(db_session),u=Depends(require('orders'))):
    doc=get(db,Document,did)
    layout=selected_layout(db,request.query_params.get('template'),doc.kind)
    return HTMLResponse(render(doc,public_origin(request),request.query_params.get('auto')=='1',layout=layout,customer_url=receipt_tracking(db,doc,layout,origin=customer_origin(request,website_settings(db).public_url))))
MAX_IMAGE=10*1024*1024
Image.MAX_IMAGE_PIXELS=25_000_000
@app.post('/api/orders/{oid}/attachments',status_code=201)
def upload(oid:int,file:UploadFile=File(...),kind:str=Form('equipment'),document_id:int|None=Form(None),db:Session=Depends(db_session),u=Depends(require('orders'))):
    get(db,Order,oid)
    if kind not in ('equipment','signed_scan'): raise HTTPException(422,'Неизвестный тип вложения')
    if kind=='signed_scan':
        if document_id is None or get(db,Document,document_id).order_id!=oid: raise HTTPException(422,'Укажите документ этой заявки')
    elif document_id is not None: raise HTTPException(422,'Фото оборудования не привязано к документу')
    data=file.file.read(MAX_IMAGE+1)
    if len(data)>MAX_IMAGE: raise HTTPException(413,'Максимум 10 МБ')
    try:
        with Image.open(io.BytesIO(data)) as im:
            if im.format not in ('JPEG','PNG','WEBP') or im.width*im.height>Image.MAX_IMAGE_PIXELS: raise ValueError()
            mime=Image.MIME[im.format]; im.verify()
        with Image.open(io.BytesIO(data)) as im: im.load()
    except (UnidentifiedImageError,OSError,ValueError,Image.DecompressionBombError, SyntaxError): raise HTTPException(422,'Нужна корректная фотография JPEG, PNG или WebP')
    a=Attachment(order_id=oid,document_id=document_id,kind=kind,digest=sha(data),mime=mime,data=data,created_by=u.id); db.add(a); db.flush(); event(db,u,'attachment.added','order',oid,{'attachment_id':a.id,'document_id':document_id,'kind':kind}); db.commit(); return attachment_dict(a)
@app.get('/api/attachments/{aid}')
def attachment(aid:int,db:Session=Depends(db_session),u=Depends(require('orders'))):
    a=get(db,Attachment,aid); ext={'image/jpeg':'jpg','image/png':'png','image/webp':'webp'}[a.mime]; return Response(a.data,media_type=a.mime,headers={'Content-Disposition':f'inline; filename="attachment-{aid}.{ext}"'})
@app.get('/api/branding')
def branding(db:Session=Depends(db_session)):
    o=org(db)
    return {'name':display_name(o),'accent':o.accent,'timezone':o.timezone,'icon':sha(o.brand_icon) if o.brand_icon else None}

@app.get('/favicon.ico')
def favicon(db:Session=Depends(db_session)):
    o=org(db)
    if o.brand_icon: return Response(o.brand_icon,media_type='image/png')
    return FileResponse(STATIC/'favicon.svg',media_type='image/svg+xml')

@app.put('/api/settings/icon')
async def icon_upload(file:UploadFile=File(...),db:Session=Depends(db_session),u=Depends(require('settings'))):
    data=await file.read(2*1024*1024+1)
    if len(data)>2*1024*1024: raise HTTPException(413,'Изображение больше 2 МБ')
    try:
        with Image.open(io.BytesIO(data)) as im:
            if im.format not in ('PNG','JPEG','WEBP') or im.width*im.height>4_000_000: raise ValueError()
            im.load(); im=im.convert('RGBA'); im.thumbnail((256,256))
            canvas=Image.new('RGBA',(256,256)); canvas.paste(im,((256-im.width)//2,(256-im.height)//2))
            out=io.BytesIO(); canvas.save(out,format='PNG')
    except (UnidentifiedImageError,OSError,ValueError,Image.DecompressionBombError,SyntaxError):
        raise HTTPException(422,'Выберите изображение PNG, JPEG или WebP')
    o=org(db); o.brand_icon=out.getvalue(); event(db,u,'settings.icon.updated','organization',1); db.commit()
    return {'icon':sha(o.brand_icon)}

@app.delete('/api/settings/icon')
def icon_delete(db:Session=Depends(db_session),u=Depends(require('settings'))):
    o=org(db); o.brand_icon=None; event(db,u,'settings.icon.deleted','organization',1); db.commit(); return {'ok':True}

@app.get('/api/settings')
def settings_get(db:Session=Depends(db_session),u=Depends(require('settings'))): return fields(org(db),*s.OrgIn.model_fields)
@app.put('/api/settings')
def settings_put(body:s.OrgIn,db:Session=Depends(db_session),u=Depends(require('settings'))):
    o=org(db)
    for k,v in body.model_dump().items():
        if k=='brand_name' and k not in body.model_fields_set:continue
        setattr(o,k,v)
    event(db,u,'settings.updated','organization',1); db.commit(); return fields(o,*s.OrgIn.model_fields)
@app.get('/api/assignees')
def assignees(db:Session=Depends(db_session),u=Depends(require('orders'))):
    return [fields(x,'id','name') for x in db.scalars(select(User).where(User.active==True).order_by(User.name)) if 'engineer' in x.roles]
@app.get('/api/users')
def users(db:Session=Depends(db_session),u=Depends(current)):
    if can(u,'users'): return [user_dict(x) for x in db.scalars(select(User).order_by(User.name))]
    if can(u,'orders'): return [fields(x,'id','name') for x in db.scalars(select(User).where(User.active==True).order_by(User.name))]
    raise HTTPException(403,'Недостаточно прав')
@app.post('/api/users',status_code=201)
def user_create(body:s.UserIn,db:Session=Depends(db_session),u=Depends(require('users'))):
    if not re.fullmatch(r'[A-Za-z0-9_.-]{1,80}',body.login): raise HTTPException(422,'Логин: латиница, цифры, точка, дефис')
    if not email_valid(body.email):raise HTTPException(422,'Некорректная почта')
    a=User(login=body.login.lower(),name=body.name,password_hash=ph.hash(body.password),roles=list(dict.fromkeys(body.roles)),active=True,email=body.email); db.add(a); db.flush(); event(db,u,'user.created','user',a.id); db.commit(); return user_dict(a)
@app.patch('/api/users/{uid}')
def user_update(uid:int,body:s.UserUpdate,db:Session=Depends(db_session),u=Depends(require('users'))):
    target=get(db,User,uid); roles=list(dict.fromkeys(body.roles))
    # Self-disable and self-demotion are disallowed to preserve administrative access.
    if uid==u.id and (not body.active or 'admin' not in roles): raise HTTPException(422,'Нельзя отключить свою учётную запись или снять с себя права администратора')
    if (target.active and not body.active) or ('engineer' in target.roles and 'engineer' not in roles):
        assigned=db.scalar(select(func.count(Order.id)).where(Order.assignee_id==uid,Order.status.not_in(['issued','cancelled'])))
        if assigned: raise HTTPException(422,'Сначала переназначьте незавершённые ремонты сотрудника')
    changed_access=target.active!=body.active or set(target.roles)!=set(roles) or body.password is not None
    if body.login is not None:
        if not re.fullmatch(r'[A-Za-z0-9_.-]{1,80}',body.login):raise HTTPException(422,'Логин: латиница, цифры, точка, дефис')
        changed_access=changed_access or target.login!=body.login.lower();target.login=body.login.lower()
    if body.email is not None:
        if not email_valid(body.email):raise HTTPException(422,'Некорректная почта')
        changed_access=changed_access or target.email!=body.email;target.email=body.email
    if body.active and target.password_hash=='!' and not body.password:raise HTTPException(422,'Сначала задайте пароль сотрудника')
    target.name=body.name; target.roles=roles; target.active=body.active
    if body.password is not None: target.password_hash=ph.hash(body.password)
    if changed_access: invalidate(db,uid)
    event(db,u,'user.updated','user',uid,{'roles':roles,'active':body.active,'password_changed':body.password is not None}); db.commit()
    return user_dict(target)
@app.get('/api/reports')
def reports(db:Session=Depends(db_session),u=Depends(require('reports'))):
    counts={k:0 for k in STATUSES}; forder=list(db.scalars(select(Order)))
    for o in forder: counts[o.status]+=1
    ll=list(db.scalars(select(OrderLine).join(Order).where(Order.status=='issued')))
    return {'counts':counts,'issued_value':total_for(ll),'issued_direct_cost':sum(x.qty*x.unit_cost for x in ll),'open_parts':db.scalar(select(func.count(PartRequest.id)).where(PartRequest.status.in_(['requested','approved','purchased'])))}
@app.websocket('/ws')
async def ws(socket:WebSocket):
    origin=socket.headers.get('origin'); host=socket.headers.get('host','')
    proxied_https = bool(os.getenv('SC_PROXY_ADMIN')) and socket.headers.get('x-forwarded-proto') == 'https'
    base=('https://' if socket.url.scheme=='wss' or proxied_https else 'http://')+host
    if not origin or not origin_allowed(origin,base,socket.headers.get('sec-fetch-site')): await socket.close(code=1008); return
    token=socket.cookies.get(COOKIE)
    def poll(last=None):
        with SessionLocal() as db:
            u,_=resolve(db,token)
            if not u: return None
            # Generic invalidation only, no client IDs or data in socket payload.
            latest=db.scalar(select(func.max(AuditEvent.id))) or 0
            discussion_only=False
            if last is not None and latest>last:
                other=db.scalar(select(AuditEvent.id).where(AuditEvent.id>last,~AuditEvent.kind.startswith('comment.')).limit(1))
                discussion_only=other is None
            return (latest,inbox_state(db,u.id),discussion_only)
    last=await asyncio.to_thread(poll)
    if last is None: await socket.close(code=1008); return
    await socket.accept(); await socket.send_json({'type':'connected'})
    try:
        while True:
            try: await asyncio.wait_for(socket.receive_text(),timeout=2)
            except asyncio.TimeoutError: pass
            latest=await asyncio.to_thread(poll,last[0])
            if latest is None: await socket.close(code=1008); return
            if latest[0]!=last[0]: await socket.send_json({'type':'discussion' if latest[2] else 'changed'})
            if latest[1]!=last[1]: await socket.send_json({'type':'inbox'})
            last=latest
    except (WebSocketDisconnect,RuntimeError): pass
