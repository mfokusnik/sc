"""Public-only ASGI service: no employee APIs or sessions."""
from datetime import timedelta
from pathlib import Path
from html import escape
import re, secrets, threading, time
from fastapi import FastAPI, Depends, Form, Request
from fastapi.responses import HTMLResponse, Response, FileResponse
from fastapi.exceptions import RequestValidationError
from sqlalchemy import select, update, or_, case
from sqlalchemy.orm import Session
from .db import db_session
from .models import Organization, PriceItem, CustomerTracking, Order, Client, now
from .domain import equipment_catalog, order_number
from .website_config import website_settings, normalize_tracking_phone, site_origin, TOKEN
from .public_origin import normalize_origin
from .portal_accounts import router as portal_router, remember_order, saved_order
from .site_design import HERO_ART, EXTRA_CSS, category_icon

app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
app.include_router(portal_router)
STEPS={'received':('Техника принята','Заявка зарегистрирована.'),'diagnostics':('Диагностика','Проверяем оборудование.'),'approval':('Согласование','Требуется согласование дальнейших работ.'),'repair':('В ремонте','Выполняются ремонтные работы.'),'waiting_parts':('Ожидание запчастей','Ожидаем необходимые комплектующие.'),'outsource':('В работе','Работа продолжается.'),'ready':('Готово к выдаче','Уточните получение техники в сервисном центре.'),'issued':('Техника выдана','Обслуживание завершено.'),'cancelled':('Работы прекращены','Подробности уточните в сервисном центре.')}
STYLE="""*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:#f5f7f6;color:#172722;font:16px/1.6 system-ui,sans-serif}a{color:inherit}header{border-bottom:1px solid #d9e4de;background:#fff}nav,.wrap{max-width:1120px;margin:auto;padding:24px}nav{display:flex;align-items:center;justify-content:space-between;gap:16px;flex-wrap:wrap}.brand{display:flex;align-items:center;gap:12px;font-size:21px;font-weight:750;text-decoration:none}.brand img{width:42px;height:42px;object-fit:contain;border-radius:9px}.links{display:flex;gap:20px;flex-wrap:wrap}.links a{text-decoration:none;font-weight:550;font-size:14px}.hero{background:#173d32;color:#fff;border-radius:24px;padding:clamp(28px,6vw,76px);display:grid;grid-template-columns:1.25fr .75fr;gap:38px;align-items:center}.eyebrow{font-size:13px;letter-spacing:.1em;text-transform:uppercase;font-weight:650;color:#b5dbcb}h1{font-size:clamp(32px,5vw,58px);line-height:1.08;letter-spacing:-.035em;margin:14px 0 18px;overflow-wrap:anywhere}h2{font-size:clamp(24px,3vw,34px);letter-spacing:-.025em;line-height:1.2;margin:0 0 18px}h3{font-size:18px;margin:0 0 6px}.hero p{max-width:560px;white-space:pre-wrap;color:#d9e8e0}.button,button{display:inline-block;text-decoration:none;background:#166348;color:white;border:0;border-radius:10px;padding:12px 20px;font:inherit;font-weight:650;cursor:pointer}.hero .button{background:#e2f1e8;color:#13382a}.info{border:1px solid #ffffff35;border-radius:18px;padding:24px;overflow-wrap:anywhere}.section{margin:48px 0}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px}.card,.status-card{background:#fff;border:1px solid #dce5df;border-radius:18px;padding:24px;overflow-wrap:anywhere}.status-card{max-width:640px;margin:42px auto}.status-card h1{font-size:36px}.price{display:flex;align-items:start;justify-content:space-between;gap:16px;padding:15px 0;border-bottom:1px solid #e6ebe8}.price:last-child{border-bottom:0}.muted{color:#53645c;font-size:14px}.price b{white-space:nowrap}.form{display:grid;gap:12px}label{font-weight:600}input{width:100%;padding:12px;border:1px solid #9baea4;border-radius:9px;background:#fff;color:#172722;font:inherit}input:focus-visible,button:focus-visible,a:focus-visible{outline:3px solid #58a989;outline-offset:3px}.error{background:#fff1ed;color:#8c2b22;padding:12px;border-radius:9px}.status{border-left:4px solid #20805b;padding:12px 18px;background:#e9f4ed;border-radius:8px;margin:20px 0}.status h2{font-size:26px;margin:0 0 5px}.contact{white-space:pre-wrap;overflow-wrap:anywhere}footer{border-top:1px solid #d9e4de;color:#53645c;font-size:14px}footer p{margin:5px 0}@media(max-width:720px){.hero{grid-template-columns:1fr;gap:20px}.wrap,nav{padding:18px}.section{margin:32px 0}.status-card{margin:12px auto;padding:20px}.price{flex-wrap:wrap}.price b{white-space:normal}}@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}"""
def e(v):return escape(str(v or ''),quote=True)
def money(value):return f'{value/100:,.2f}'.replace(',',' ').replace('.',',')+' ₽'
def organization(db):return db.get(Organization,1)
def name(o):return o.brand_name or o.name
def contact(o):
    address=f'<p class="contact">{e(o.address)}</p>' if o.address else ''
    if not o.phone:return address
    number=re.sub(r'[^+0-9]','',o.phone)
    phone=f'<a href="tel:{e(number)}">{e(o.phone)}</a>' if re.fullmatch(r'\+?[0-9]{7,15}',number) else e(o.phone)
    return address+f'<p class="contact">{phone}</p>'

PALETTES={'teal':('#173d32','#166348','#e2f1e8'),'green':('#213e29','#26683b','#e7f1e7'),'blue':('#183b56','#245d88','#e7f1fb'),'indigo':('#292e58','#494d96','#ececff'),'violet':('#382b50','#64488b','#f1ebf7'),'grape':('#412b50','#795095','#f1ebf7'),'orange':('#512e1d','#9b4b17','#fff0e2'),'red':('#52252b','#9e343b','#f9e5e6'),'gray':('#29373d','#465860','#edf0f2')}
def theme_css(o):
    dark,accent,pale=PALETTES.get(o.accent,PALETTES['teal'])
    return (STYLE+EXTRA_CSS).replace('#173d32',dark).replace('#166348',accent).replace('#e2f1e8',pale)

def shell(o,body,title,tracking=False):
    logo='<img src="/logo" alt="">' if o.brand_icon else ''
    links='<a href="/#services">Услуги</a><a href="/#contacts">Контакты</a>'
    if tracking:links+='<a href="/#track">Проверить ремонт</a><a class="account-nav" href="/account">Мои ремонты</a>'
    legal=' · '.join(e(v) for v in (o.name,'ИНН '+o.inn if o.inn else '', 'ОГРН '+o.ogrn if o.ogrn else '') if v)
    return f'<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(title)} — {e(name(o))}</title><style>{theme_css(o)}</style><script src="/assets/customer-site.js" defer></script></head><body><header><nav><a class="brand" href="/">{logo}{e(name(o))}</a><div class="links">{links}</div></nav></header><main class="wrap">{body}</main><footer><div class="wrap">{legal}{contact(o)}</div></footer></body></html>'
def tracking_form(token='',error=''):
    message=f'<div class="error" role="alert">{e(error)}</div>' if error else ''
    code='' if token else '<label for="code">Код с квитанции</label><input id="code" name="code" required maxlength="22" autocomplete="off" spellcheck="false">'
    action='/t/'+token if token else '/track'
    return f'{message}<form class="form" method="post" action="{action}">{code}<label for="phone">Телефон из заявки</label><input id="phone" name="phone" type="tel" inputmode="tel" autocomplete="tel" required maxlength="64" placeholder="+7 (___) ___-__-__"><label class="remember"><input type="checkbox" name="remember" value="1" checked> Запомнить ремонт на этом устройстве</label><p class="muted">На общем компьютере снимите отметку.</p><button type="submit">Проверить статус</button></form>'
def tracking_page(o,token='',error='',status=200,result=''):
    body='<section class="status-card"><a class="muted" href="/">← На сайт сервисного центра</a><h1>Статус ремонта</h1>'
    if result:body+=result+'<p><a class="button" href="/account">Мои ремонты</a></p><p><a href="/t/'+token+'">Обновить статус</a></p>'
    else:body+='<p class="muted">Укажите телефон, который оставили при приёмке техники.</p>'+tracking_form(token,error)
    return HTMLResponse(shell(o,body+'</section>','Статус ремонта',True),status_code=status)
@app.middleware('http')
async def headers(request,call_next):
    if request.method=='POST':
        # Browser forms use URL-encoded data, not file uploads. Bound request
        # size before FastAPI parses it; the proxy must enforce its own limit.
        content_type=request.headers.get('content-type','').split(';',1)[0].lower()
        try:size=int(request.headers.get('content-length','-1'))
        except ValueError:size=-1
        if request.headers.get('sec-fetch-site')=='cross-site' or (request.headers.get('origin') is not None and normalize_origin(request.headers.get('origin'))!=site_origin()):res=Response(status_code=403)
        elif content_type!='application/x-www-form-urlencoded':res=Response(status_code=415)
        elif not 0<=size<=4096:res=Response(status_code=413)
        else:res=await call_next(request)
    else:res=await call_next(request)
    res.headers.update({'Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Content-Security-Policy':"default-src 'none'; style-src 'unsafe-inline'; script-src 'self'; img-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'",'X-Robots-Tag':'noindex, nofollow' if request.url.path!='/' else 'index, follow'})
    return res
@app.exception_handler(RequestValidationError)
async def invalid_form(request,exc):
    # Do not echo submitted phone numbers or validation payloads.
    return HTMLResponse('<!doctype html><html lang="ru"><meta charset="utf-8"><title>Проверьте данные</title><p>Проверьте данные и повторите попытку.</p><a href="/">На сайт</a></html>',status_code=400)

@app.get('/assets/customer-site.js',include_in_schema=False)
def site_script():
    return FileResponse(Path(__file__).parent/'static'/'customer-site.js',media_type='text/javascript')

@app.get('/healthz')
def health(db:Session=Depends(db_session)):
    if not organization(db):return Response(status_code=503)
    return {'status':'ok'}
@app.get('/logo')
def logo(db:Session=Depends(db_session)):
    o=organization(db)
    if not o or not o.brand_icon:return Response(status_code=404)
    return Response(o.brand_icon,media_type='image/png')
@app.get('/',response_class=HTMLResponse)
def home(db:Session=Depends(db_session)):
    o=organization(db);cfg=website_settings(db)
    categories={r['key']:r['label'] for r in equipment_catalog(db) if r['active']}
    visible=[(k,categories[k]) for k in cfg.categories if k in categories]
    prices=list(db.execute(select(PriceItem.id,PriceItem.category,PriceItem.title,PriceItem.model,PriceItem.price).where(PriceItem.active==True,PriceItem.id.in_(cfg.price_ids),PriceItem.category.in_(list(categories))).order_by(PriceItem.category,PriceItem.title,PriceItem.id)))
    tracking=cfg.tracking and bool(site_origin())
    intro=f'<p>{e(cfg.description)}</p>' if cfg.description else ''
    calls='<a class="button" href="#track">Проверить ремонт</a><a class="secondary-action" href="#services">Услуги и цены</a>' if tracking else '<a class="button" href="#services">Услуги и цены</a><a class="secondary-action" href="#contacts">Контакты</a>'
    info=contact(o)+(f'<p class="contact">{e(cfg.hours)}</p>' if cfg.hours else '')
    body=f'<section class="hero"><div><div class="eyebrow">Сервисный центр · {e(name(o))}</div><h1>{e(cfg.headline or "Ремонт и обслуживание техники")}</h1>{intro}<div class="hero-actions">{calls}</div></div><div>{HERO_ART}</div></section><section id="services" class="section"><p class="section-kicker">Что мы обслуживаем</p><h2>Услуги сервисного центра</h2>'
    if visible:body+='<div class="grid">'+''.join(f'<div class="card service-card"><span class="service-icon">{category_icon(k)}</span><h3>{e(v)}</h3></div>' for k,v in visible)+'</div>'
    if prices:
        groups={}
        for p in prices:
            if p.category in categories:groups.setdefault(p.category,[]).append(p)
        if groups:
            body+='<div class="section"><p class="section-kicker">Стоимость</p><h2>Прайс-лист</h2><div class="price-search" data-price-search hidden><label for="price-search">Найти услугу или модель</label><input type="search" id="price-search" placeholder="Название, модель техники"><p class="muted" role="status" aria-live="polite"></p></div><div class="price-groups">'
            for key,items in groups.items():
                body+=f'<section class="card price-group" data-price-group><h3>{e(categories[key])}</h3>'+''.join(f'<div class="price" data-price-row><div><strong>{e(p.title)}</strong><div class="muted">{e(p.model)}</div></div><b>{money(p.price)}</b></div>' for p in items)+'</section>'
            body+='</div></div>'
    if not visible and not prices:body+='<p>Уточнить возможность ремонта и стоимость можно в сервисном центре.</p>'
    body+='</section>'
    body+='<section class="section"><p class="section-kicker">Порядок работы</p><h2>От приёмки до выдачи</h2><div class="process">'+''.join(f'<div class="step"><span class="step-number">0{i}</span><strong>{title}</strong><span class="muted">{detail}</span></div>' for i,(title,detail) in enumerate((('Приёмка','Оформляем заявку и выдаём квитанцию.'),('Диагностика','Определяем неисправность.'),('Согласование и ремонт','Согласовываем работы с заказчиком.'),('Выдача','Сообщаем о готовности техники.')),1))+'</div></section>'
    if tracking:body+='<section id="track" class="section tracking-section"><div><p class="section-kicker">Для клиентов</p><h2>Узнайте, что с ремонтом</h2><p class="muted">Код находится на квитанции. После первой проверки можно сохранить ремонт на этом устройстве и возвращаться в личный кабинет.</p><a href="/account">Мои ремонты</a></div><div class="card">'+tracking_form()+'</div></section>'
    body+='<section id="contacts" class="section"><p class="section-kicker">Свяжитесь с нами</p><h2>Контакты</h2><div class="card contact-card">'+(info or '<p>Контактные данные не указаны.</p>')+'</div></section>'
    return HTMLResponse(shell(o,body,'Ремонт и обслуживание',tracking))
_lock=threading.Lock()
_buckets={}
def allow_ip(request):
    key=request.client.host if request.client else 'unknown';t=time.monotonic()
    with _lock:
        if len(_buckets)>=4096:
            for k in list(_buckets):
                if t-_buckets[k][0]>=60:_buckets.pop(k,None)
            if len(_buckets)>=4096 and key not in _buckets:return False
        start,count=_buckets.get(key,(t,0))
        if t-start>=60:start,count=t,0
        if count>=60:return False
        _buckets[key]=(start,count+1)
        return True
def unavailable(o):return HTMLResponse(shell(o,'<section class="status-card"><h1>Проверка ремонта недоступна</h1><p>Свяжитесь с сервисным центром.</p></section>','Проверка ремонта'),status_code=404)
@app.get('/t/{token}',response_class=HTMLResponse)
def tracking_get(token:str,request:Request,db:Session=Depends(db_session)):
    o=organization(db)
    if not site_origin() or not website_settings(db).tracking:return unavailable(o)
    row=saved_order(db,request,token) if TOKEN.fullmatch(token) else None
    if row:return tracking_page(o,token,result=public_status(row))
    return tracking_page(o,token if TOKEN.fullmatch(token) else '')
def verify_tracking(db,request,token,phone,remember=False):
    o=organization(db)
    if not site_origin() or not website_settings(db).tracking:return unavailable(o)
    valid=bool(TOKEN.fullmatch(token));display=token if valid else ''
    failure='Не удалось найти заявку по этому коду и телефону. Проверьте данные или попробуйте позже.'
    if not allow_ip(request):return tracking_page(o,display,'Слишком много попыток. Попробуйте позже.',429)
    supplied=normalize_tracking_phone(phone)
    if not valid or not supplied:return tracking_page(o,display,failure,400)
    t=now();cutoff=t-timedelta(minutes=15)
    expired=or_(CustomerTracking.window_started==None,CustomerTracking.window_started<=cutoff)
    reserved=db.execute(update(CustomerTracking).where(CustomerTracking.token==token,or_(expired,CustomerTracking.attempts<8)).values(window_started=case((expired,t),else_=CustomerTracking.window_started),attempts=case((expired,1),else_=CustomerTracking.attempts+1))).rowcount
    if reserved!=1:
        db.rollback()
        return tracking_page(o,display,failure,400)
    # Fetch only explicitly public order fields and phone for comparison.
    row=db.execute(select(Order.id,Order.series,Order.sequence,Order.device,Order.status,Order.client_id,Client.phone).join(CustomerTracking,CustomerTracking.order_id==Order.id).join(Client,Client.id==Order.client_id).where(CustomerTracking.token==token)).first()
    db.commit()
    expected=normalize_tracking_phone(row.phone) if row else None
    if not expected or not secrets.compare_digest(supplied,expected):return tracking_page(o,display,failure,400)
    response=tracking_page(o,display,result=public_status(row))
    return remember_order(db,request,response,row.id,row.client_id,token) if remember else response

def public_status(row):
    status,detail=STEPS.get(row.status,('В обработке','Уточните подробности в сервисном центре.'))
    return f'<p class="muted">Заявка № {e(order_number(row))}</p><h2>{e(row.device)}</h2><div class="status"><h2>{e(status)}</h2><p>{e(detail)}</p></div><p class="muted">Актуальные данные на момент проверки.</p>'
@app.post('/t/{token}',response_class=HTMLResponse)
def tracking_post(token:str,request:Request,phone:str=Form(...,max_length=64),remember:str=Form('',max_length=1),db:Session=Depends(db_session)):
    return verify_tracking(db,request,token,phone,remember=='1')
@app.post('/track',response_class=HTMLResponse)
def tracking_home(request:Request,code:str=Form(...,max_length=22),phone:str=Form(...,max_length=64),remember:str=Form('',max_length=1),db:Session=Depends(db_session)):
    return verify_tracking(db,request,code.strip(),phone,remember=='1')
