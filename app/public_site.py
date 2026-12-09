"""Public-only ASGI service: no employee APIs or sessions."""
from datetime import timedelta
from pathlib import Path
from html import escape
import json, re, secrets, threading, time
from io import BytesIO
from PIL import Image, ImageOps
from fastapi import FastAPI, Depends, Form, Request
from fastapi.responses import HTMLResponse, Response, FileResponse
from fastapi.exceptions import RequestValidationError
from sqlalchemy import select, update, or_, case
from sqlalchemy.orm import Session
from .db import db_session, customer_db_session
from .models import CustomerTracking, now
from .domain import order_number
from .website_config import normalize_tracking_phone, TOKEN, seo_metadata
from .site_data import organization, settings as website_settings, categories as public_categories, prices as public_prices, tracked_orders
from .public_origin import origin_allowed, configured_origin, request_origin, public_origin
from .portal_accounts import router as portal_router, remember_order, saved_order, current_portal
from .site_design import EXTRA_CSS, LANDING_CSS, category_icon
from .site_visuals import device_visual, ART_DIR, ART_NAMES

app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
app.dependency_overrides[db_session]=customer_db_session
app.include_router(portal_router)
STEPS={'received':('Техника принята','Заявка зарегистрирована.'),'diagnostics':('Диагностика','Проверяем оборудование.'),'approval':('Согласование','Требуется согласование дальнейших работ.'),'repair':('В ремонте','Выполняются ремонтные работы.'),'waiting_parts':('Ожидание запчастей','Ожидаем необходимые комплектующие.'),'outsource':('В работе','Работа продолжается.'),'ready':('Готово к выдаче','Уточните получение техники в сервисном центре.'),'issued':('Техника выдана','Обслуживание завершено.'),'cancelled':('Работы прекращены','Подробности уточните в сервисном центре.')}
STYLE="""*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:#f5f7f6;color:#172722;font:16px/1.6 system-ui,sans-serif}a{color:inherit}header{border-bottom:1px solid #d9e4de;background:#fff}nav,.wrap{max-width:1120px;margin:auto;padding:24px}nav{display:flex;align-items:center;justify-content:space-between;gap:16px;flex-wrap:wrap}.brand{display:flex;align-items:center;gap:12px;font-size:21px;font-weight:750;text-decoration:none}.brand img{width:42px;height:42px;object-fit:contain;border-radius:9px}.links{display:flex;gap:20px;flex-wrap:wrap}.links a{text-decoration:none;font-weight:550;font-size:14px}.hero{background:#173d32;color:#fff;border-radius:24px;padding:clamp(28px,6vw,76px);display:grid;grid-template-columns:1.25fr .75fr;gap:38px;align-items:center}.eyebrow{font-size:13px;letter-spacing:.1em;text-transform:uppercase;font-weight:650;color:#b5dbcb}h1{font-size:clamp(32px,5vw,58px);line-height:1.08;letter-spacing:-.035em;margin:14px 0 18px;overflow-wrap:anywhere}h2{font-size:clamp(24px,3vw,34px);letter-spacing:-.025em;line-height:1.2;margin:0 0 18px}h3{font-size:18px;margin:0 0 6px}.hero p{max-width:560px;white-space:pre-wrap;color:#d9e8e0}.button,button{display:inline-block;text-decoration:none;background:#166348;color:white;border:0;border-radius:10px;padding:12px 20px;font:inherit;font-weight:650;cursor:pointer}.hero .button{background:#e2f1e8;color:#13382a}.info{border:1px solid #ffffff35;border-radius:18px;padding:24px;overflow-wrap:anywhere}.section{margin:48px 0}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px}.card,.status-card{background:#fff;border:1px solid #dce5df;border-radius:18px;padding:24px;overflow-wrap:anywhere}.status-card{max-width:640px;margin:42px auto}.status-card h1{font-size:36px}.price{display:flex;align-items:start;justify-content:space-between;gap:16px;padding:15px 0;border-bottom:1px solid #e6ebe8}.price:last-child{border-bottom:0}.muted{color:#53645c;font-size:14px}.price b{white-space:nowrap}.form{display:grid;gap:12px}label{font-weight:600}input{width:100%;padding:12px;border:1px solid #9baea4;border-radius:9px;background:#fff;color:#172722;font:inherit}input:focus-visible,button:focus-visible,a:focus-visible{outline:3px solid #58a989;outline-offset:3px}.error{background:#fff1ed;color:#8c2b22;padding:12px;border-radius:9px}.status{border-left:4px solid #20805b;padding:12px 18px;background:#e9f4ed;border-radius:8px;margin:20px 0}.status h2{font-size:26px;margin:0 0 5px}.contact{white-space:pre-wrap;overflow-wrap:anywhere}footer{border-top:1px solid #d9e4de;color:#53645c;font-size:14px}footer p{margin:5px 0}@media(max-width:720px){.hero{grid-template-columns:1fr;gap:20px}.wrap,nav{padding:18px}.section{margin:32px 0}.status-card{margin:12px auto;padding:20px}.price{flex-wrap:wrap}.price b{white-space:normal}}@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}"""
def e(v):return escape(str(v or ''),quote=True)
def money(value):
    whole,cents=divmod(int(value or 0),100)
    rubles=f'{whole:,}'.replace(',','\u202f')
    return rubles+(f',{cents:02d}' if cents else '')+'\u00a0₽'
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
    deep='#'+''.join(f'{round(int(dark[i:i+2],16)*.68):02x}' for i in (1,3,5))
    variables=f':root{{--brand-deep:{deep};--brand-ink:{dark};--brand-accent:{accent};--brand-soft:{pale};}}'
    return variables+(STYLE+EXTRA_CSS+LANDING_CSS).replace('#173d32',dark).replace('#166348',accent).replace('#e2f1e8',pale)

def shell(o,body,title,tracking=False,body_class='',description='',request=None,seo=None,cfg=None):
    logo='<img src="/logo" alt="">' if o.brand_icon else '<span class="brand-mark" aria-hidden="true">А</span>'
    links='<a href="/#devices">Техника</a><a href="/#prices">Цены</a><a href="/#process">Как работаем</a><a href="/#contacts">Контакты</a>'
    if tracking:links+='<a href="/#track">Статус ремонта</a><a class="account-nav" href="/account">Кабинет</a>'
    legal=' · '.join(e(v) for v in (o.name,'ИНН '+o.inn if o.inn else '', 'ОГРН '+o.ogrn if o.ogrn else '') if v)
    desc=description or 'Ремонт и обслуживание компьютеров, ноутбуков, смартфонов, принтеров и другой техники.'
    class_attr=f' class="{e(body_class)}"' if body_class else ''
    canonical_url=(public_origin(request)+((request.scope.get('root_path') or '').rstrip('/'))+'/') if body_class=='site-home' and request is not None else None
    extra=''
    if seo and cfg:
        desc=seo['description']
        extra=f'<meta name="keywords" content="{e(seo["keywords"])}"><meta name="robots" content="{("index, follow" if cfg.seo_index else "noindex, follow")}">'
        for key,value in [('google-site-verification',cfg.seo_google_verification),('yandex-verification',cfg.seo_yandex_verification)]:
            if value:extra+=f'<meta name="{key}" content="{e(value)}">'
        if canonical_url:
            business={'@context':'https://schema.org','@type':'LocalBusiness','name':name(o),'url':canonical_url,'description':desc}
            if o.phone:business['telephone']=o.phone
            if o.address or cfg.seo_city.strip():
                business['address']={'@type':'PostalAddress'}
                if o.address:business['address']['streetAddress']=o.address
                if cfg.seo_city.strip():business['address']['addressLocality']=cfg.seo_city.strip()
            if o.brand_icon:business['logo']=canonical_url+'logo'
            if share_image_available(o,cfg):business['image']=canonical_url+'social-image.jpg'
            payload=json.dumps(business,ensure_ascii=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
            extra+=f'<script type="application/ld+json">{payload}</script>'
    canonical=f'<link rel="canonical" href="{e(canonical_url)}">' if canonical_url else ''
    page_title=seo['title'] if seo else title+' — '+name(o)
    social=(f'<meta property="og:locale" content="ru_RU"><meta property="og:type" content="website"><meta property="og:site_name" content="{e(name(o))}"><meta property="og:title" content="{e(page_title)}"><meta property="og:description" content="{e(desc)}"><meta name="twitter:card" content="summary">')
    if canonical_url:
        social+=f'<meta property="og:url" content="{e(canonical_url)}">'
        if cfg and share_image_available(o,cfg):
            image=e(canonical_url+'social-image.jpg')
            social=social.replace('content="summary"','content="summary_large_image"')+f'<meta property="og:image" content="{image}"><meta name="twitter:image" content="{image}">'
    theme=PALETTES.get(o.accent,PALETTES['teal'])[0]
    return f'<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="description" content="{e(desc)}"><meta name="theme-color" content="{e(theme)}"><link rel="icon" href="/favicon.ico" sizes="any">{canonical}{social}{extra}<title>{e(page_title)}</title><style>{theme_css(o)}</style><script src="/assets/customer-site.js" defer></script></head><body{class_attr}><a class="skip-link" href="#main-content">К содержанию</a><header><nav aria-label="Основная навигация"><a class="brand" href="/">{logo}<span>{e(name(o))}</span></a><div class="links">{links}</div></nav></header><main id="main-content" class="wrap">{body}</main><footer><div class="wrap">{legal}{contact(o)}</div></footer></body></html>'
def tracking_form(token='',error=''):
    message=f'<div class="error" role="alert">{e(error)}</div>' if error else ''
    code='' if token else '<label for="code">Код с квитанции</label><input id="code" name="code" required maxlength="22" autocomplete="off" spellcheck="false">'
    action='/t/'+token if token else '/track'
    return f'{message}<form class="form" method="post" action="{action}">{code}<label for="phone">Телефон из заявки</label><input id="phone" name="phone" type="tel" inputmode="tel" autocomplete="tel" required maxlength="64" placeholder="+7 (___) ___-__-__"><label class="remember"><input type="checkbox" name="remember" value="1" checked> Запомнить ремонт на этом устройстве</label><p class="muted">На общем компьютере снимите отметку.</p><button type="submit">Проверить статус</button></form>'
def tracking_page(o,token='',error='',status=200,result='',request=None):
    body='<section class="status-card"><a class="muted" href="/">← На сайт сервисного центра</a><h1>Статус ремонта</h1>'
    if result:body+=result+'<p><a class="button" href="/account">Мои ремонты</a></p><p><a href="/t/'+token+'">Обновить статус</a></p>'
    else:body+='<p class="muted">Укажите телефон, который оставили при приёмке техники.</p>'+tracking_form(token,error)
    return HTMLResponse(shell(o,body+'</section>','Статус ремонта',True,body_class='site-portal',request=request),status_code=status)
@app.middleware('http')
async def headers(request,call_next):
    if request.method=='POST':
        # Browser forms use URL-encoded data, not file uploads. Bound request
        # size before FastAPI parses it; the proxy must enforce its own limit.
        content_type=request.headers.get('content-type','').split(';',1)[0].lower()
        try:size=int(request.headers.get('content-length','-1'))
        except ValueError:size=-1
        if not origin_allowed(request.headers.get('origin'),str(request.base_url) if configured_origin() else request_origin(request),request.headers.get('sec-fetch-site')):res=Response(status_code=403)
        elif content_type!='application/x-www-form-urlencoded':res=Response(status_code=415)
        elif not 0<=size<=4096:res=Response(status_code=413)
        else:res=await call_next(request)
    else:res=await call_next(request)
    res.headers.update({'Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Content-Security-Policy':"default-src 'none'; style-src 'unsafe-inline'; script-src 'self'; img-src 'self' data:; form-action 'self'; frame-ancestors 'none'; base-uri 'none'",'X-Robots-Tag':res.headers.get('X-Robots-Tag','index, follow' if request.url.path in ('/', (request.scope.get('root_path') or '').rstrip('/')+'/','/favicon.ico','/logo','/social-image.jpg') or request.url.path.startswith('/assets/landing/') else 'noindex, nofollow')})
    prefix=(request.scope.get('root_path') or '').rstrip('/')
    if prefix:
        prefix_bytes=prefix.encode()
        headers=[]
        for key,value in res.raw_headers:
            if key.lower()==b'location' and value.startswith(b'/') and not value.startswith(prefix_bytes+b'/'):
                value=prefix_bytes+value
            elif key.lower()==b'set-cookie':
                match=re.search(rb"""(?i)(;\s*path=)(/[^;]*)""",value)
                if match and not match.group(2).startswith(prefix_bytes):
                    value=value[:match.start(2)]+prefix_bytes+match.group(2)+value[match.end(2):]
            headers.append((key,value))
        res.raw_headers=headers
        if 'text/html' in res.headers.get('content-type',''):
            body=b''.join([chunk async for chunk in res.body_iterator])
            body=re.sub(rb"""(["'])/(?!/)""",lambda match:match.group(1)+prefix_bytes+b'/',body)
            async def rewritten_body():
                yield body
            res.body_iterator=rewritten_body()
            res.raw_headers=[(key,value) for key,value in res.raw_headers if key.lower()!=b'content-length']
            res.raw_headers.append((b'content-length',str(len(body)).encode()))
    return res
@app.exception_handler(RequestValidationError)
async def invalid_form(request,exc):
    # Do not echo submitted phone numbers or validation payloads.
    return HTMLResponse('<!doctype html><html lang="ru"><meta charset="utf-8"><title>Проверьте данные</title><p>Проверьте данные и повторите попытку.</p><a href="/">На сайт</a></html>',status_code=400)

@app.get('/assets/customer-site.js',include_in_schema=False)
def site_script():
    return FileResponse(Path(__file__).parent/'static'/'customer-site.js',media_type='text/javascript')

@app.get('/assets/landing/{filename}',include_in_schema=False)
def landing_asset(filename:str):
    if filename not in {name+suffix+'.webp' for name in ART_NAMES for suffix in ('','-small')}:
        return Response(status_code=404)
    path=ART_DIR/filename
    if not path.is_file():return Response(status_code=404)
    return FileResponse(path,media_type='image/webp',headers={'Cache-Control':'public, max-age=86400'})

@app.get('/healthz')
def health(db:Session=Depends(db_session)):
    if not organization(db):return Response(status_code=503)
    return {'status':'ok'}
@app.get('/logo')
def logo(db:Session=Depends(db_session)):
    o=organization(db)
    if not o or not o.brand_icon:return Response(status_code=404)
    return Response(o.brand_icon,media_type='image/png')
@app.get('/favicon.ico',include_in_schema=False)
def favicon(db:Session=Depends(db_session)):
    o=organization(db)
    if o and o.brand_icon:return Response(o.brand_icon,media_type='image/png')
    return FileResponse(Path(__file__).parent/'static'/'favicon.svg',media_type='image/svg+xml')

def share_image_available(o,cfg):
    return bool(o.brand_icon or (ART_DIR/'hero.webp').is_file())

@app.get('/social-image.jpg',include_in_schema=False)
def social_image(db:Session=Depends(db_session)):
    o=organization(db)
    if not o:return Response(status_code=404)
    cfg=website_settings(db)
    hero=ART_DIR/'hero.webp'
    use_logo=bool(o.brand_icon and (cfg.seo_image=='logo' or not hero.is_file()))
    if not use_logo and not hero.is_file():return Response(status_code=404)
    with Image.open(BytesIO(o.brand_icon) if use_logo else hero) as image:
        if use_logo:
            canvas=Image.new('RGB',(1200,630),PALETTES.get(o.accent,PALETTES['teal'])[0])
            logo=ImageOps.contain(image.convert('RGBA'),(420,420))
            canvas.paste(logo,((1200-logo.width)//2,(630-logo.height)//2),logo)
        else:canvas=ImageOps.fit(image.convert('RGB'),(1200,630))
        out=BytesIO();canvas.save(out,format='JPEG',quality=88)
    return Response(out.getvalue(),media_type='image/jpeg')

# Public service directions are editorial groups, not counts of tariff rows.
SHOWCASE_GROUPS=[
    ('computers','Компьютеры и ноутбуки','Компьютер не включается, тормозит или перегревается? Проверим систему, комплектующие и охлаждение; предложим подходящий вариант обслуживания.',['pc','laptop','monitor']),
    ('mobile','Смартфоны и планшеты','Проблемы с зарядкой, экраном или программами? Начнём с проверки устройства и уточним стоимость ремонта с учётом модели.',['phone','tablet']),
    ('printing','Принтеры и МФУ','Полосы на листах, замятие бумаги, ошибки при печати — выясним причину. В прайсе отдельно указаны диагностика, обслуживание и прочистка печатающей головки.',['printer']),
    ('refills','Заправка картриджей','Подберите модель своего картриджа: HP, Canon, Samsung, Pantum и Kyocera. Стоимость зависит от конкретного расходника; искать по модели можно прямо в прайсе.',['cartridge']),
    ('home','Телевизоры и электроника','Расскажите, что произошло с телевизором, приставкой, навигатором или аудиотехникой. Возможность ремонта и необходимые детали уточним после осмотра.',['tv','navigation','console','audio']),
    ('network','Сеть и другое оборудование','Поможем разобраться с проблемой сетевого оборудования, источников бесперебойного питания и другой техники. Условия уточняются по модели.',['network','ups','other']),
]

# Staff category names are singular nouns. Public navigation uses natural
# Russian labels, but an administrator's custom category name is preserved.
PUBLIC_LABELS={
    'Компьютер':'Компьютеры','Ноутбук':'Ноутбуки','Телефон':'Смартфоны',
    'Планшет':'Планшеты','Принтер':'Принтеры и МФУ','Картридж':'Картриджи',
    'Телевизор':'Телевизоры','Навигатор':'Навигаторы','Монитор':'Мониторы',
    'Игровая приставка':'Игровые приставки','Другое':'Другая техника',
}

def ru_count(n,one,few,many):
    return f'{n} '+(many if 11<=n%100<=14 else one if n%10==1 else few if 2<=n%10<=4 else many)


def category_tags(keys,labels):
    return '<div class="category-tags">'+''.join(
        f'<span class="category-tag">{category_icon(key)}<span>{e(labels[key])}</span></span>'
        for key in keys if key in labels
    )+'</div>'

# Each chapter has a service-specific story, not a repeated icon panel.
SERVICE_STORIES={
    'computers':('Когда компьютер подводит','Не включается','Перегревается','Работает медленно','Не загружается система'),
    'mobile':('Вернуть связь с привычным миром','Не заряжается','Разбит экран','Не работает разъём','Сбои программ'),
    'printing':('Чтобы работа не останавливалась','Полосы при печати','Замятие бумаги','Ошибки принтера','Не печатает'),
    'refills':('Снова чёткая печать','Бледный отпечаток','Заканчивается тонер','Подбор по модели','Заправка и обслуживание'),
    'home':('Техника для дома и отдыха','Нет изображения','Не включается','Пропадает звук','Сбои устройства'),
    'network':('Связь и питание без лишних хлопот','Нестабильная сеть','Сбои питания','Не включается','Не работает оборудование'),
}

def preview_prices(prices,keys,kind):
    items=[p for p in prices if p.category in keys]
    if kind=='refills':
        # Show different manufacturers, without publishing an entire price wall.
        unique={}
        for p in sorted(items,key=lambda row:(row.price,row.title)):
            maker=((p.model or p.title or '').split() or [''])[0]
            unique.setdefault(maker,p)
        items=list(unique.values())
    else:
        items=sorted(items,key=lambda row:(0 if 'диагностик' in row.title.casefold() else 1,row.price,row.title))
    if not items:return '<p class="chapter-price-note">Стоимость уточняется после диагностики.</p>'
    rows=''.join(f'<li><span>{e(p.title)}</span><strong>{money(p.price)}'+(' <small>ориентир</small>' if getattr(p,'line_kind','')=='unclassified' else '')+'</strong></li>' for p in items[:3])
    return '<div class="chapter-price-preview"><p>Примеры цен из прайса</p><ul>'+rows+'</ul></div>'

# Each scene points to a category actually published by this installation.
WORKBENCH_SCENES = (
    ('mobile', ('phone', 'tablet'), 'Не заряжается?', 'Проверим кабель, разъём и аккумулятор. Объясним, что мешает зарядке и сколько будет стоить ремонт.', 'Разъём питания'),
    ('printing', ('printer',), 'Полосы на листе?', 'По отпечатку и состоянию принтера проверим, откуда берутся полосы. Стоимость согласуем до начала работ.', 'Пробный отпечаток'),
    ('computers', ('laptop', 'pc'), 'Шумит и греется?', 'Проверим охлаждение и выясним, почему техника шумит даже при небольшой нагрузке.', 'Проверка охлаждения'),
    ('refills', ('cartridge',), 'Бледная печать?', 'Осмотрим картридж и подберём обслуживание по модели. Результат проверим на контрольном листе.', 'Плотность отпечатка'),
)

def workbench(visible, prices, headline, description, tracking, customer_session):
    labels = dict(visible)
    priced = {row.category for row in prices}
    choices = []
    panels = []
    for kind, keys, question, explanation, caption in WORKBENCH_SCENES:
        key = next((k for k in keys if k in labels), None)
        if key is None:
            continue
        label = labels[key]
        choices.append(f'<a href="#bench-{kind}" id="choose-{kind}" data-bench-choice="{kind}">{e(label)}</a>')
        target = (f'<a class="bench-action" href="#prices" data-price-jump="{e(key)}">Услуги и цены <span aria-hidden="true">↗</span></a>'
                  if key in priced else '<a class="bench-action" href="#contacts">Уточнить стоимость <span aria-hidden="true">↗</span></a>')
        visual = ('<div class="port-study" aria-hidden="true"><div class="port-case"><div class="port-glass"></div>'
                  '<div class="port-edge"><i class="port-grille"></i><i class="port-socket"><b></b></i>'
                  '<i class="port-grille"></i></div></div></div>' if kind == 'mobile' else device_visual(kind))
        if not panels:
            visual = visual.replace('loading="lazy"', 'loading="eager" fetchpriority="high"')
        if kind in ('printing', 'refills'):
            detail = ('<div class="proof-sheet" aria-hidden="true"><div class="proof-ink"></div><div class="proof-divider"></div></div>'
                      '<label class="proof-control" hidden>Сравнить отпечатки <input type="range" min="0" max="100" value="50" aria-label="Доля чистого отпечатка"></label>')
        else:
            detail = '<span class="bench-loupe" aria-hidden="true">'+visual+'</span>'
        panels.append(f'<article class="bench-panel bench-{kind}" id="bench-{kind}" data-bench-panel="{kind}">'
                      f'<div class="bench-copy"><h2>{question}</h2><p>{explanation}</p>{target}</div>'
                      f'<figure class="bench-figure"><div class="bench-object">{visual}{detail}</div>'
                      f'<figcaption>{caption}</figcaption></figure></article>')
    status_link = ('<a href="/account">Мой кабинет ↗</a>' if customer_session else
                   '<a href="#track">Проверить статус ремонта ↗</a>') if tracking else ''
    if not panels:
        panels.append('<article class="bench-panel"><div class="bench-copy"><h2>Что случилось с техникой?</h2>'
                      '<p>Расскажите о неисправности. Подскажем, с чего начать.</p>'
                      '<a class="bench-action" href="#contacts">Связаться с сервисом ↗</a></div>'
                      '<figure class="bench-figure">'+device_visual('hero')+'</figure></article>')
    choices_html = ('<div class="bench-choices" aria-label="Выберите технику">' + ''.join(choices) + '</div>') if choices else ''
    return ('<section class="workbench" data-workbench><div class="bench-inner">'
            f'<div class="bench-mast"><h1>{e(headline)}</h1>{status_link}</div>{choices_html}'
            + ''.join(panels) + (f'<p class="bench-description">{e(description)}</p>' if description else '')
            + '</div></section>')

def showcase_section(visible,prices):
    labels=dict(visible)
    groups=[]
    grouped=set()
    for key,title,description,keys in SHOWCASE_GROUPS:
        actual=[item for item in keys if item in labels]
        if not actual:continue
        grouped.update(actual)
        groups.append((key,title,description,actual))
    extra=[key for key,_ in visible if key not in grouped]
    if extra:
        groups.append(('other-devices','Другая техника','Расскажите о модели и неисправности — уточним возможность ремонта.',extra))
    if not groups:return ''
    tabs=[]
    panels=[]
    for key,title,description,keys in groups:
        story=SERVICE_STORIES.get(key,('Поможем разобраться','Уточнение неисправности','Диагностика по модели'))
        tabs.append(
            f'<a id="showcase-tab-{e(key)}" class="chapter-link" href="#showcase-panel-{e(key)}" data-showcase-tab="{e(key)}">'
            f'<span class="chapter-menu-icon">{category_icon(keys[0])}</span><span class="chapter-menu-title">{e(title)}</span></a>'
        )
        symptoms=''.join(f'<li>{e(symptom)}</li>' for symptom in story[1:])
        priced_keys={p.category for p in prices}
        links=''.join(
            f'<a href="#prices" class="chapter-price-link" data-price-jump="{e(k)}">{e(labels[k])} <span aria-hidden="true">↗</span></a>'
            if k in priced_keys else
            f'<a href="#contacts" class="chapter-price-link">{e(labels[k])} — уточнить цену <span aria-hidden="true">↗</span></a>'
            for k in keys
        )
        panels.append(
            f'<article class="showcase-panel service-chapter chapter-{e(key)}" id="showcase-panel-{e(key)}" data-showcase-panel="{e(key)}" aria-labelledby="showcase-heading-{e(key)}">'
            f'<div class="chapter-visual" data-scene>'
            f'<div class="chapter-art">{device_visual(key)}</div></div>'
            f'<div class="showcase-copy chapter-copy" data-reveal><p class="chapter-eyebrow">{e(story[0])}</p>'
            f'<h3 id="showcase-heading-{e(key)}">{e(title)}</h3><p>{e(description)}</p>'
            f'<ul class="chapter-symptoms" aria-label="С чем можно обратиться">{symptoms}</ul>'
            f'{preview_prices(prices,keys,key)}'
            f'<div class="chapter-links" aria-label="Перейти к ценам">{links}</div></div></article>'
        )
    return '<div class="showcase story-showcase" data-showcase><div class="chapter-menu" data-showcase-tabs role="group" aria-label="Категории техники">'+''.join(tabs)+'</div><div class="story-chapters">'+''.join(panels)+'</div></div>'


def price_row(p):
    model=(p.model or '').strip()
    subtitle=f'<span class="price-model">{e(model)}</span>' if model and model.casefold() not in (p.title or '').casefold() else ''
    qualifier='<span class="price-qualifier">Ориентир</span>' if getattr(p,'line_kind','')=='unclassified' else ''
    return (
        f'<article class="price-row" data-price-row><div class="price-description"><strong>{e(p.title)}</strong>{subtitle}</div>'
        f'<div class="price-value"><b>{money(p.price)}</b>{qualifier}</div></article>'
    )

@app.get('/robots.txt')
def robots(request:Request):
    origin=public_origin(request)
    rules=['User-agent: *','Allow: /','Disallow: /account','Disallow: /t/']
    if origin:rules.append('Sitemap: '+origin+'/sitemap.xml')
    return Response('\n'.join(rules)+'\n',media_type='text/plain; charset=utf-8')

@app.get('/sitemap.xml')
def sitemap(request:Request):
    origin=public_origin(request)
    if not origin:return Response(status_code=404)
    xml=('<?xml version="1.0" encoding="UTF-8"?>'
         '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
         f'<url><loc>{e(origin)}/</loc></url></urlset>')
    return Response(xml,media_type='application/xml; charset=utf-8')

@app.get('/',response_class=HTMLResponse)
def home(request:Request,db:Session=Depends(db_session)):
    o=organization(db);cfg=website_settings(db)
    all_categories={key:PUBLIC_LABELS.get(label,label) for key,label in public_categories(o).items()}
    visible=[(key,all_categories[key]) for key in cfg.categories if key in all_categories]
    visible_keys=[key for key,_ in visible]
    prices=public_prices(db,cfg,visible_keys)
    tracking=cfg.tracking
    customer_session=bool(tracking and current_portal(db,request)[0])
    add_repair_requested=request.query_params.get('add')=='1'
    details_open=' open' if add_repair_requested else ''
    headline=cfg.headline or 'Ремонт техники и обслуживание оргтехники'
    description=cfg.description or 'Диагностируем технику, объясняем неисправность и согласуем стоимость до начала работ.'
    phone_number=re.sub(r'[^+0-9]','',o.phone or '')
    can_call=bool(re.fullmatch(r'\+?[0-9]{7,15}',phone_number))
    hero=workbench(visible,prices,headline,cfg.description,tracking,customer_session)
    devices=(
        '<section id="devices" class="site-section devices-section"><div class="section-heading" data-reveal>'
        '<div><h2>Что <span>ремонтируем</span></h2></div>'
        '<p>Выберите технику, чтобы посмотреть услуги и цены.</p></div>'
        +showcase_section(visible,prices)+'</section>'
    )
    grouped={}
    for p in prices:
        if p.category in visible_keys:grouped.setdefault(p.category,[]).append(p)
    price_groups=[]
    for key,label in visible:
        items=grouped.get(key,[])
        if not items:continue
        price_groups.append(
            f'<details class="price-group" data-price-group data-category="{e(key)}">'
            f'<summary class="price-group-heading"><span class="price-category-icon">{category_icon(key)}</span>'
            f'<span class="price-group-title"><strong>{e(label)}</strong><span>{ru_count(len(items),"позиция","позиции","позиций")}</span></span>'
            f'<span class="price-expand" aria-hidden="true">+</span></summary>'
            f'<div class="price-list">{"".join(price_row(p) for p in items)}</div></details>'
        )
    price_controls=''
    if price_groups:
        filters='<button type="button" class="price-filter is-active" data-price-filter="all" aria-pressed="true">Все услуги</button>'
        filters+=''.join(f'<button type="button" class="price-filter" data-price-filter="{e(key)}" aria-pressed="false">{e(label)}</button>' for key,label in visible if key in grouped)
        price_controls=(
            '<div class="price-toolbar" data-price-search hidden><div class="price-filters">'+filters+'</div>'
            '<label class="price-search"><span class="sr-only">Найти услугу или модель</span>'
            '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="10.8" cy="10.8" r="6.8"/><path d="m16 16 5 5"/></svg>'
            '<input type="search" id="price-search" placeholder="Найти услугу или модель" autocomplete="off"></label>'
            '<div class="price-search-footer"><p class="price-count" role="status" aria-live="polite"></p>'
            '<button type="button" class="price-reset" data-price-reset hidden>Сбросить фильтры</button></div></div>'
        )
    price_content=(
        '<div class="price-layout"><div class="price-intro" data-reveal><p class="section-kicker">ПОНЯТНАЯ СТОИМОСТЬ</p>'
        '<h2>Услуги <span>и цены</span></h2>'
        '<p>Выберите вид техники или введите название услуги, модель устройства либо картриджа. Не нашли нужную работу? Уточним её стоимость после диагностики.</p>'
        '<div class="price-assurance"><span class="assurance-icon">✓</span><span>Стоимость согласуется до начала ремонта.</span></div>'
        f'<div class="price-summary"><span>{ru_count(len(prices),"позиция","позиции","позиций")} в опубликованном прайсе</span></div></div>'
        '<div class="price-content" data-reveal>'+price_controls+
        ('<div class="price-groups">'+''.join(price_groups)+'</div>' if price_groups else
         '<div class="price-empty"><h3>Стоимость уточняется по модели и неисправности</h3><p>Опишите устройство и проблему — подскажем, с чего начать.</p><a class="text-link" href="#contacts">Связаться с нами ↗</a></div>')+
        '<p class="price-disclaimer">Цены указаны в рублях и служат ориентиром по типовым работам и моделям. Итоговая стоимость зависит от состояния устройства, состава работ и необходимых деталей; её согласуем после диагностики, до начала ремонта.</p></div></div>'
    )
    pricing='<section id="prices" class="site-section pricing-section">'+price_content+'</section>'
    steps=[
        ('01','Приёмка','Фиксируем устройство, описание проблемы и комплектацию.'),
        ('02','Диагностика','Проверяем технику и определяем причину неисправности.'),
        ('03','Согласование','Объясняем состав работ и стоимость до начала ремонта.'),
        ('04','Ремонт и выдача','Выполняем согласованные работы и сообщаем о готовности.'),
    ]
    process_cards='<div class="process-grid" data-process-steps>'+''.join(
        f'<article class="process-step" data-reveal><span class="process-index">{num}</span><div class="process-line"></div><h3>{e(title)}</h3><p>{e(copy)}</p></article>'
        for num,title,copy in steps
    )+'</div>'
    process=(
        '<section id="process" class="site-section process-section"><div class="section-heading" data-reveal>'
        '<div><p class="section-kicker">КАК ВСЁ УСТРОЕНО</p><h2>Как проходит <span>ремонт</span></h2></div>'
        '<p>Понятный маршрут без сюрпризов: сначала выясняем причину, затем обсуждаем решение и только после согласования выполняем работы.</p></div>'
        +('<div class="diagnostic-art" data-reveal>'+device_visual('diagnostics')+'</div>' if (ART_DIR/'diagnostics.webp').is_file() else '')+process_cards+'</section>'
    )
    faq_items=[
        ('Можно ли узнать стоимость заранее?','В прайсе указаны цены на типовые услуги и модели. Точная стоимость зависит от состояния устройства, необходимых работ и деталей. Смету согласуем до начала ремонта.'),
        ('Сколько времени занимает ремонт?','Срок зависит от неисправности, сложности работ и наличия комплектующих. После диагностики сообщим, сколько времени потребуется.'),
        ('Что делать, если нужной модели нет в прайсе?','Прайс не ограничивает список техники. Напишите или позвоните нам — возможность ремонта и стоимость уточним по конкретной модели.'),
    ]
    if tracking:
        faq_items.append(('Как проверить статус ремонта?','Введите код с квитанции и телефон, указанный при приёмке. После проверки можно сохранить обращение на устройстве или привязать его к личному кабинету.'))
    faq='<div class="faq-list">'+''.join(
        f'<details class="faq-item" data-reveal><summary>{e(question)}<span aria-hidden="true">+</span></summary><p>{e(answer)}</p></details>'
        for question,answer in faq_items
    )+'</div>'
    faq_section=(
        '<section class="site-section faq-section"><div class="section-heading" data-reveal>'
        '<div><p class="section-kicker">ЧАСТЫЕ ВОПРОСЫ</p><h2>Частые <span>вопросы</span></h2></div>'
        '<p>Если не нашли ответ — свяжитесь с нами. Разберёмся в конкретной ситуации.</p></div>'+faq+'</section>'
    )
    tracking_section=''
    if tracking:
        if customer_session:
            tracking_action=(
                '<div class="tracking-returning">'
                '<div class="tracking-form-card tracking-account-card" data-reveal>'
                '<div class="tracking-card-heading"><span class="tracking-card-icon">✓</span><div><strong>Вы уже с нами</strong><span>Ваши сохранённые ремонты доступны в кабинете</span></div></div>'
                '<a class="button button-dark" href="/account">Открыть мой кабинет <span aria-hidden="true">↗</span></a>'
                '<p class="tracking-login">Новый ремонт можно добавить по QR-коду или по коду с квитанции.</p></div>'
                f'<details class="tracking-add-more"{details_open}><summary>Добавить ещё один ремонт по квитанции</summary>'
                '<div class="tracking-form-card tracking-add-more-card"><div class="tracking-card-heading"><span class="tracking-card-icon">＋</span><div><strong>Новая квитанция</strong><span>Код и телефон из нового обращения</span></div></div>'
                +tracking_form()+
                '</div></details></div>'
            )
        else:
            tracking_action=(
                '<div class="tracking-form-card" data-reveal><div class="tracking-card-heading"><span class="tracking-card-icon">↗</span><div><strong>Проверить ремонт</strong><span>Данные с вашей квитанции</span></div></div>'
                +tracking_form()+
                '<p class="tracking-login">Уже есть кабинет? <a href="/account">Войти</a></p></div>'
            )
        tracking_section=(
            '<section id="track" class="site-section tracking-section"><div class="tracking-grid">'
            '<div class="tracking-copy" data-reveal><p class="section-kicker">КЛИЕНТСКИЙ КАБИНЕТ</p>'
            '<h2>Проверьте <span>статус ремонта</span></h2>'
            '<p>Проверьте этап ремонта по коду с квитанции. После первого обращения сохраните доступ, чтобы возвращаться без повторного ввода данных.</p>'
            '<div class="tracking-points"><span>✓ Проверка по квитанции</span><span>✓ Сохранение обращений</span><span>✓ Доступ к истории ремонта</span></div>'
            '<a class="text-link" href="/account">Открыть личный кабинет ↗</a>'+('<div class="tracking-art">'+device_visual('tracking')+'</div>' if (ART_DIR/'tracking.webp').is_file() else '')+'</div>'
            +tracking_action+'</div></section>'
        )
    info=contact(o)+(f'<p class="contact-hours">{e(cfg.hours)}</p>' if cfg.hours else '')
    contact_actions=(f'<a class="button button-dark" href="tel:{e(phone_number)}">Позвонить <span aria-hidden="true">↗</span></a>' if can_call else '<a class="button button-dark" href="#prices">Посмотреть услуги</a>')
    contact_section=(
        '<section id="contacts" class="site-section contact-section"><div class="contact-grid">'
        '<div data-reveal><p class="section-kicker">МЫ НА СВЯЗИ</p><h2>Контакты <span>сервисного центра</span></h2>'
        '<p>Расскажите, что произошло с устройством. Подскажем, с чего начать и как передать технику на диагностику.</p>'
        +contact_actions+'</div>'
        '<div class="contact-card" data-reveal><p class="contact-label">СЕРВИСНЫЙ ЦЕНТР</p>'
        f'<h3>{e(name(o))}</h3>{info or "<p>Свяжитесь с нами, чтобы уточнить адрес и условия приёма.</p>"}'
        '</div></div></section>'
    )
    mobile_cta=(f'<a class="mobile-contact-cta" href="tel:{e(phone_number)}">Позвонить в сервисный центр</a>' if can_call else '<a class="mobile-contact-cta" href="#prices">Услуги и цены</a>')
    body='<div class="reading-progress" data-reading-progress aria-hidden="true"></div>'+hero+devices+pricing+process+tracking_section+faq_section+contact_section+mobile_cta
    seo=seo_metadata(o,cfg,public_categories(o))
    return HTMLResponse(shell(o,body,'Ремонт техники',tracking,body_class='site-home',description=description,request=request,seo=seo,cfg=cfg),headers={'X-Robots-Tag':'index, follow' if cfg.seo_index else 'noindex, follow'})

_lock=threading.Lock()
_buckets={}

def client_ip(request):
    # Uvicorn does not trust forwarded headers; the socket peer is authoritative.
    return request.client.host if request.client else 'unknown'

def allow_ip(request):
    key=client_ip(request);t=time.monotonic()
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
def unavailable(o,request=None):return HTMLResponse(shell(o,'<section class="status-card"><h1>Проверка ремонта недоступна</h1><p>Свяжитесь с сервисным центром.</p></section>','Проверка ремонта',body_class='site-portal',request=request),status_code=404)
@app.get('/t/{token}',response_class=HTMLResponse)
def tracking_get(token:str,request:Request,db:Session=Depends(db_session)):
    o=organization(db)
    if not website_settings(db).tracking:return unavailable(o,request)
    row=saved_order(db,request,token) if TOKEN.fullmatch(token) else None
    if row:return tracking_page(o,token,result=public_status(row),request=request)
    return tracking_page(o,token if TOKEN.fullmatch(token) else '',request=request)
def verify_tracking(db,request,token,phone,remember=False):
    o=organization(db)
    if not website_settings(db).tracking:return unavailable(o,request)
    valid=bool(TOKEN.fullmatch(token));display=token if valid else ''
    failure='Не удалось найти заявку по этому коду и телефону. Проверьте данные или попробуйте позже.'
    if not allow_ip(request):return tracking_page(o,display,'Слишком много попыток. Попробуйте позже.',429,request=request)
    supplied=normalize_tracking_phone(phone)
    if not valid or not supplied:return tracking_page(o,display,failure,400,request=request)
    t=now();cutoff=t-timedelta(minutes=15)
    expired=or_(CustomerTracking.window_started==None,CustomerTracking.window_started<=cutoff)
    reserved=db.execute(update(CustomerTracking).where(CustomerTracking.token==token,or_(expired,CustomerTracking.attempts<8)).values(window_started=case((expired,t),else_=CustomerTracking.window_started),attempts=case((expired,1),else_=CustomerTracking.attempts+1))).rowcount
    if reserved!=1:
        db.rollback()
        return tracking_page(o,display,failure,400,request=request)
    # Fetch only explicitly public order fields and phone for comparison.
    source=tracked_orders(db)
    row=db.execute(select(source).where(source.c.token==token)).first()
    db.commit()
    expected=normalize_tracking_phone(row.phone) if row else None
    if not expected or not secrets.compare_digest(supplied,expected):return tracking_page(o,display,failure,400,request=request)
    response=tracking_page(o,display,result=public_status(row),request=request)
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
