"""Validated reusable print layouts; never mutate a document snapshot."""
from types import SimpleNamespace
from html import escape
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from pydantic import Field, model_validator, ValidationError
from sqlalchemy.orm import Session
from .schemas import Strict
from .db import db_session
from .domain import DOC_KINDS, org, event
from .operations import lock_org
from .security import require
from .public_origin import public_origin

router=APIRouter()
TEMPLATE_KINDS={**DOC_KINDS,'free':'Свободный бланк'}
FIELDS={'client':'Клиент','phone':'Телефон','device':'Оборудование','category':'Категория','serial':'Серийный номер / IMEI','issue':'Заявленная неисправность','kit':'Комплектация','condition':'Внешнее состояние','extras':'Дополнительные поля'}
REQUIRED={'client','device','issue'}
class PrintField(Strict):
    key:Literal['client','phone','device','category','serial','issue','kit','condition','extras']
    visible:bool=True
    wide:bool=False
    size:int=Field(default=11,ge=8,le=20)
    label:str=Field(default='',max_length=100)

def default_fields():
    return [PrintField(key=k,wide=k in ('issue','extras')) for k in FIELDS]

class TextBlock(Strict):
    key:str=Field(pattern=r'^[a-z0-9-]{1,60}$')
    position:Literal['top','after-fields','after-cost','before-signatures','bottom']='before-signatures'
    title:str=Field(default='',max_length=100)
    text:str=Field(default='',max_length=1500)
    align:Literal['left','center','right']='left'
    size:int=Field(default=11,ge=8,le=20)
    bold:bool=False
    border:bool=False

class PrintLayout(Strict):
    key:str=Field(pattern=r'^[a-z0-9-]{1,60}$')
    kind:Literal['intake','estimate','completion','free']
    name:str=Field(min_length=1,max_length=100)
    title:str=Field(default='',max_length=100)
    paper:Literal['A4','A5']='A4'
    orientation:Literal['portrait','landscape']='portrait'
    margin:int=Field(default=12,ge=5,le=20)
    font:int=Field(default=11,ge=8,le=16)
    number_size:int=Field(default=22,ge=12,le=38)
    title_size:int=Field(default=16,ge=10,le=26)
    columns:Literal[1,2]=2
    compact:bool=False
    show_qr:bool=True
    show_customer_tracking:bool=True
    active:bool=True
    blocks:list[TextBlock]=Field(default_factory=list,max_length=8)
    body:str=Field(default='',max_length=6000)
    text_align:Literal['left','center','right']='left'
    fields:list[PrintField]=Field(default_factory=default_fields,max_length=9)
    @model_validator(mode='after')
    def check_fields(self):
        if len({b.key for b in self.blocks})!=len(self.blocks):raise ValueError('Повторяющиеся текстовые блоки')
        if self.kind=='free':
            if self.blocks:raise ValueError('Свободный бланк использует собственный текст')
            if self.fields:raise ValueError('Свободный бланк не содержит полей заявки')
            return self
        if len(self.fields)!=len(FIELDS) or {f.key for f in self.fields}!=set(FIELDS):raise ValueError('Все поля должны быть указаны один раз')
        if any(not f.visible for f in self.fields if f.key in REQUIRED):raise ValueError('Основные поля обязательны')
        return self

class LayoutsIn(Strict):
    templates:list[PrintLayout]=Field(min_length=1,max_length=40)
    @model_validator(mode='after')
    def check_templates(self):
        if len({x.key for x in self.templates})!=len(self.templates):raise ValueError('Ключи шаблонов должны быть уникальными')
        if not set(DOC_KINDS)<={x.kind for x in self.templates if x.active}:raise ValueError('Оставьте хотя бы один шаблон каждого документа')
        return self

def defaults():
    return [PrintLayout(key=f'{kind}-{paper.lower()}',kind=kind,name=f'{DOC_KINDS[kind]} · {paper}',paper=paper,margin=10 if paper=='A5' else 12,font=10 if paper=='A5' else 11,compact=paper=='A5',fields=[PrintField(key=k,wide=k in ('issue','extras'),size=10 if paper=='A5' else 11) for k in FIELDS]) for kind in DOC_KINDS for paper in ('A4','A5')]

def layouts(db):
    raw=org(db).intake_policy.get('_print_templates')
    return [PrintLayout.model_validate(x) for x in raw] if raw is not None else defaults()

def selected_layout(db,key,kind):
    if not key:return None
    for layout in layouts(db):
        if layout.key==key and layout.kind==kind and layout.active:return layout
    raise HTTPException(404,'Шаблон печати недоступен. Выберите другой.')

@router.get('/api/print-templates')
def templates(db:Session=Depends(db_session),u=Depends(require('orders'))):
    return {'templates':[x.model_dump() for x in layouts(db) if x.active and x.kind in DOC_KINDS],'fields':FIELDS,'kinds':DOC_KINDS}

@router.get('/api/print-templates/settings')
def settings(db:Session=Depends(db_session),u=Depends(require('forms'))):
    return {'templates':[x.model_dump() for x in layouts(db)],'fields':FIELDS,'kinds':TEMPLATE_KINDS}

@router.put('/api/print-templates/settings')
def save(body:LayoutsIn,db:Session=Depends(db_session),u=Depends(require('forms'))):
    o=lock_org(db)
    o.intake_policy={**o.intake_policy,'_print_templates':[x.model_dump() for x in body.templates]}
    event(db,u,'print.templates','organization',o.id,{'count':len(body.templates)})
    db.commit()
    return settings(db,u)

@router.get('/print/template-preview',response_class=HTMLResponse)
def preview(request:Request,config:str=Query(max_length=12000),db:Session=Depends(db_session),u=Depends(require('forms'))):
    try:layout=PrintLayout.model_validate_json(config)
    except ValidationError:raise HTTPException(422,'Проверьте настройки бланка')
    return HTMLResponse(preview_html(request,db,layout,request.query_params.get('embedded')=='1'))

@router.post('/api/print-templates/preview')
def preview_draft(layout:PrintLayout,request:Request,db:Session=Depends(db_session),u=Depends(require('forms'))):
    # POST keeps lengthy draft text out of URL and access logs.
    return {'html':preview_html(request,db,layout,True)}

@router.get('/print/saved-template-preview/{key}',response_class=HTMLResponse)
def preview_saved(key:str,request:Request,db:Session=Depends(db_session),u=Depends(require('forms'))):
    layout=next((x for x in layouts(db) if x.key==key),None)
    if not layout:raise HTTPException(404,'Бланк не найден')
    return HTMLResponse(preview_html(request,db,layout,False))

def preview_html(request,db,layout,embedded=False):
    from .documents import render
    if layout.kind=='free':
        return render_free(layout,embedded=embedded)
    o=org(db)
    snapshot={'organization':{k:getattr(o,k) for k in ('name','inn','ogrn','address','phone','terms')},'client':{'name':'Иван Иванов','phone':'+7 (900) 000-00-00'},'order_id':123,'order_number':'000123','kind':layout.kind,'revision':1,'issued_at':'2026-01-01T00:00:00Z','employee':'Сотрудник','category':'Принтер','device':'HP LaserJet Pro M1132','serial_number':'DEMO-123456','issue':'Не захватывает бумагу','kit':'Кабель питания','condition':'Следы эксплуатации','diagnosis_fee':50000,'diagnosis_conditional':True,'diagnosis':'Неисправность узла подачи' if layout.kind!='intake' else '', 'lines':[{'title':'Ремонт узла подачи','qty':1,'unit_price':150000,'discount':0,'total':150000,'warranty_months':3,'warranty_until':'2026-04-01'}] if layout.kind!='intake' else [],'total':150000 if layout.kind!='intake' else 0,'extra_fields':[{'label':'Дополнительное поле','value':'Пример'}],'paid':False,'print_options':o.intake_policy.get('_printing',{})}
    doc=SimpleNamespace(id=0,snapshot=snapshot,digest='Предпросмотр')
    from .website_config import website_settings
    from .public_origin import customer_origin
    demo=customer_origin(request,website_settings(db).public_url)+'/t/DEMO-ONLY-NOT-A-LINK'
    html=render(doc,public_origin(request),layout=layout,customer_url=demo if layout.kind=='intake' and layout.show_customer_tracking else None)
    if embedded:
        width,height=(210,297) if layout.paper=='A4' else (148,210)
        if layout.orientation=='landscape':width,height=height,width
        # Preview keeps the real paper proportions and field columns even on a phone.
        css=f'<style>.screenbar{{display:none}}.paper{{margin:0 auto;box-shadow:none;width:{width}mm;min-height:{height}mm;padding:{layout.margin}mm}}.paper .fields{{grid-template-columns:repeat({layout.columns},minmax(0,1fr))}}body{{background:#fff}}</style>'
        html=html.replace('</head>',css+'</head>',1)
    return html


def render_free(layout,auto_print=False,embedded=False):
    # Plain text only. Never interpret template text as HTML, JS or a URL.
    title=escape(layout.title.strip())
    body=escape(layout.body)
    name=escape(layout.name)
    heading=f'<h1>{title}</h1>' if title else ''
    toolbar='' if embedded else '<header class="screenbar"><button onclick="window.print()">Печать / Ctrl+P</button></header>'
    margin='0' if embedded else '12px auto'
    auto='<script>window.addEventListener("load",()=>window.print())</script>' if auto_print else ''
    width,height=(210,297) if layout.paper=='A4' else (148,210)
    if layout.orientation=='landscape':width,height=height,width
    return f'''<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{name}</title>
    <style>@page{{size:{layout.paper} {layout.orientation};margin:{layout.margin}mm}}
    *{{box-sizing:border-box}}body{{margin:0;background:#eee;color:#111;font-family:Arial,sans-serif;font-size:{layout.font}pt;line-height:1.4}}
    .sheet{{width:{width}mm;min-height:{height}mm;padding:{layout.margin}mm;margin:{margin};background:white;overflow-wrap:anywhere}}
    h1{{font-size:{layout.title_size}pt;text-align:center;margin:0 0 12pt;white-space:pre-wrap}}
    .body{{white-space:pre-wrap;text-align:{layout.text_align}}}
    .screenbar{{padding:10px;text-align:right;background:white}}.screenbar button{{padding:8px 16px;cursor:pointer}}\n    @media print{{.screenbar{{display:none}}body{{background:white}}.sheet{{margin:0;padding:0;width:auto;min-height:0}}}}
    </style></head><body>{toolbar}<main class="sheet">{heading}<div class="body">{body}</div></main>{auto}</body></html>'''

@router.get('/print/free-template/{key}',response_class=HTMLResponse)
def free_print(key:str,request:Request,db:Session=Depends(db_session),u=Depends(require('forms'))):
    layout=next((x for x in layouts(db) if x.key==key and x.kind=='free'),None)
    if layout is None or not layout.active:raise HTTPException(404,'Свободный бланк не найден или отключён')
    return HTMLResponse(render_free(layout,request.query_params.get('auto')=='1'))
