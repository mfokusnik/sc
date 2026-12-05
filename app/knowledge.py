"""On-demand diagnostic reference and similar finished cases. No AI service or GPU."""
import re
from pathlib import Path
from urllib.parse import urlparse
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func, or_, case
from sqlalchemy.orm import Session
from .db import db_session
from .models import Order, OrderLine
from .domain import CATEGORIES
from .security import current, require

router=APIRouter()
ROOT=Path(__file__).parent/'static'
# Curated short routing cards; links are authoritative references, not generated diagnoses.
REFERENCES=[
 {'category':['laptop','pc'],'title':'Нет питания / нет запуска','keywords':['не включ','не запуска','нет питания','no power','no post','не реагир'],
  'checks':['Уточнить: нет питания, нет POST, нет загрузки ОС или только нет изображения.','Записать модель, состояние индикаторов, сигналы и коды диагностики.','Проверить документацию производителя для конкретной модели.'],
  'sources':[{'title':'Dell: No Power / No POST / No Boot / No Video','url':'https://www.dell.com/support/kbdoc/en-us/000125609/resolve-no-power-no-post-no-boot-or-no-video-issues-with-your-dell-computer'},{'title':'iFixit: диагностика ноутбуков','url':'https://www.ifixit.com/Troubleshooting/PC_Laptop'}]},
 {'category':['laptop','pc'],'title':'Нет изображения','keywords':['черный экран','чёрный экран','нет изображ','нет картинки','матриц','no video','не показывает'],
  'checks':['Отделить отсутствие изображения от отсутствия запуска.','Проверить, есть ли признаки работы устройства и изображение на внешнем дисплее, если модель это допускает.','Записать результат и искать руководство именно для этой модели.'],
  'sources':[{'title':'Dell: разделение неисправностей запуска и изображения','url':'https://www.dell.com/support/kbdoc/en-us/000125609/resolve-no-power-no-post-no-boot-or-no-video-issues-with-your-dell-computer'},{'title':'iFixit: диагностика ноутбуков','url':'https://www.ifixit.com/Troubleshooting/PC_Laptop'}]},
 {'category':['laptop','pc'],'title':'Не загружается операционная система','keywords':['не загружа','не груз','boot','windows','биос','bios','завис'],
  'checks':['Записать точный текст ошибки и этап остановки.','Уточнить, обнаруживается ли накопитель в UEFI/BIOS.','До действий с диском согласовать сохранение данных; не форматировать без разрешения.'],
  'sources':[{'title':'iFixit: диагностика ноутбуков','url':'https://www.ifixit.com/Troubleshooting/PC_Laptop'}]},
 {'category':['laptop','pc'],'title':'Перегрев / шум','keywords':['перегрев','греет','горяч','шум','гудит','вентилятор','кулер','выключается'],
  'checks':['Зафиксировать условия проявления: простой, нагрузка, зарядка.','Проверить показания температур и доступную диагностику производителя.','Зафиксировать состояние вентиляции и результаты осмотра.'],
  'sources':[{'title':'iFixit: диагностика ноутбуков','url':'https://www.ifixit.com/Troubleshooting/PC_Laptop'}]}
]
STOP={'нет','не','при','после','это','как','что','или','для','под','ноутбук','компьютер','телефон','модель','ремонт','система','очень'}
def normalize(s):return ' '.join(s.casefold().replace('ё','е').split())
def tokens(s,limit=6):
    return list(dict.fromkeys(w for w in re.findall(r'[\w-]+',normalize(s)) if len(w)>=3 and w not in STOP))[:limit]
def safe_snippet(s,n=700):return (s or '')[:n]

@router.get('/api/guide')
def guide(u=Depends(current)):
    return {'markdown':(ROOT/'staff-guide.md').read_text(encoding='utf-8')}

@router.get('/api/knowledge')
def knowledge(category:str='',device:str='',symptom:str='',exclude:int|None=None,db:Session=Depends(db_session),u=Depends(require('orders'))):
    if category not in CATEGORIES:raise HTTPException(422,'Выберите категорию')
    device=device.strip()[:160];symptom=symptom.strip()[:500]
    words=tokens(symptom);models=tokens(device,4)
    normalized=normalize(symptom)
    refs=[{'title':r['title'],'checks':r['checks'],'sources':r['sources']} for r in REFERENCES
          if category in r['category'] and any(normalize(k) in normalized for k in r['keywords'])]
    if not words and not models:return {'references':refs,'cases':[]}
    # Only completed repairs with actual recorded diagnosis. No client join or private notes.
    # On-demand bounded query; no background inference. Portable SQL for SQLite/PostgreSQL.
    issue=func.replace(func.lower(Order.issue),'ё','е')
    model=func.replace(func.lower(Order.device),'ё','е')
    terms=[issue.contains(w,autoescape=True) for w in words]
    model_terms=[model.contains(w,autoescape=True) for w in models]
    model_exact=model==normalize(device)
    score=case((model_exact,8),else_=0)
    for term in terms:score=score+case((term,3),else_=0)
    for term in model_terms:score=score+case((term,1),else_=0)
    filters=[Order.category==category,Order.status=='issued',func.length(func.trim(Order.diagnosis))>0]
    if exclude:filters.append(Order.id!=exclude)
    filters.append(or_(*terms,*model_terms))
    rows=list(db.scalars(select(Order).where(*filters).order_by(score.desc(),Order.id.desc()).limit(8)))
    results=[]
    for o in rows:
        # Historical amounts are context only, not a current tariff.
        ls=db.execute(select(OrderLine.title,OrderLine.qty).where(OrderLine.order_id==o.id).order_by(OrderLine.id).limit(12)).all()
        results.append({'id':o.id,'device':o.device,'issue':safe_snippet(o.issue,400),'diagnosis':safe_snippet(o.diagnosis),
                        'issued_on':o.issued_on,'works':[{'title':t,'qty':q} for t,q in ls]})
    return {'references':refs,'cases':results}
