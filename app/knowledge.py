"""On-demand diagnostic reference and similar finished cases. No AI service or GPU."""
import re
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func, or_, case
from sqlalchemy.orm import Session
from .db import db_session
from .models import Order, OrderLine
from .domain import CATEGORIES, order_number
from .intake_suggestions import safe_model
from .local_assist import symptom_groups
from .search_index import issue_key,model_key,postgres,symptom_fts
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
,
 {'category':['printer'],'title':'Подача и замятие бумаги','keywords':['захват','замина','замят','не берет','не берёт','не подает','paper jam'],
  'checks':['Уточнить формат бумаги, лоток и место остановки листа.','Проверить доступные участки тракта и состояние роликов по руководству модели.','Зафиксировать точный код ошибки и условия повторения.'],'sources':[]},
 {'category':['printer','cartridge'],'title':'Дефекты печати','keywords':['полос','бледн','фон','пачка','пустые лист','тонер'],
  'checks':['Получить образец печати и отметить направление, цвет и повторяемость дефекта.','Уточнить модель аппарата и расходника.','Разделить дефект расходника и аппарата проверкой с заведомо исправным совместимым расходником, если это допустимо.'],'sources':[]},
 {'category':['phone','tablet','laptop'],'title':'Проблемы зарядки и аккумулятора','keywords':['не заряжа','разряжа','аккумулятор','батаре','зарядк'],
  'checks':['Уточнить, заряжается ли устройство в выключенном состоянии и с совместимым исправным адаптером.','Проверить внешнее состояние разъёма и корпуса без разборки.','При вздутии, повреждении или сильном нагреве прекратить зарядку и действовать по правилам безопасного обращения с аккумуляторами.'],'sources':[]},
 {'category':['phone','tablet'],'title':'Экран и сенсор','keywords':['экран','сенсор','диспле','стекло','тач'],
  'checks':['Раздельно зафиксировать изображение, реакцию сенсора и внешние повреждения.','Уточнить предшествующий удар, попадание жидкости или замену экрана.','До сброса или обновления согласовать сохранение данных.'],'sources':[]},
 {'category':['phone','tablet','laptop','pc','other'],'title':'Попадание жидкости','keywords':['жидкост','залит','залили','намок','вода','влаг'],
  'checks':['Уточнить время происшествия и попытки включения после него.','Не включать и не подключать зарядку до безопасного осмотра.','Зафиксировать состояние устройства и согласовать дальнейшую диагностику и сохранение данных.'],'sources':[]}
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
    groups=symptom_groups(category,symptom)
    labels=[{'key':g['key'],'label':g['label']} for g in groups]
    group_refs={title for g in groups for title in g['references']}
    refs=[{'title':r['title'],'checks':r['checks'],'sources':r['sources']} for r in REFERENCES
          if category in r['category'] and (r['title'] in group_refs or any(normalize(k) in normalized for k in r['keywords']))]
    if not normalized and not device:return {'references':refs,'cases':[],'history_summary':None,'symptom_groups':labels}
    # On-demand bounded queries; no background inference or client join.
    issue=issue_key()
    model=model_key()
    terms=[issue.contains(w,autoescape=True) for w in words]
    model_terms=[model.contains(w,autoescape=True) for w in models]
    group_terms=[or_(*(issue.contains(a,autoescape=True) for a in g['aliases'])) for g in groups]
    model_exact=model==normalize(device)
    symptom_exact=issue==normalized
    score=case((model_exact,8),else_=0) if device else 0
    if normalized:score=score+case((symptom_exact,20),else_=0)
    for term in terms:score=score+case((term,3),else_=0)
    for term in model_terms:score=score+case((term,1),else_=0)
    for term in group_terms:score=score+case((term,6),else_=0)
    filters=[Order.category==category,Order.status=='issued',func.length(func.trim(Order.diagnosis))>0]
    if exclude:filters.append(Order.id!=exclude)
    matches=[*terms,*model_terms,*group_terms]
    if postgres(db) and words:
        # FTS adds inflection-aware matches; exact and symptom aliases keep priority.
        fts=symptom_fts(normalized)
        matches.append(fts)
        score=score+case((fts,4),else_=0)
    if normalized:matches.append(symptom_exact)
    if device:matches.append(model_exact)
    rows=list(db.scalars(select(Order).where(*filters,or_(*matches)).order_by(score.desc(),Order.id.desc()).limit(8)))
    results=[]
    for o in rows:
        ls=db.execute(select(OrderLine.title,OrderLine.qty).where(OrderLine.order_id==o.id).order_by(OrderLine.id).limit(12)).all()
        results.append({'id':o.id,'number':order_number(o),'device':o.device,'issue':safe_snippet(o.issue,400),'diagnosis':safe_snippet(o.diagnosis),
                        'issued_on':o.issued_on,'works':[{'title':t,'qty':q} for t,q in ls]})
    # Only exact symptom (and exact model if specified) matches contribute to
    # descriptive statistics; do not treat similar cases as diagnoses or probabilities.
    summary=None
    if normalized:
        exact=[*filters,symptom_exact]
        if device:exact.append(model_exact)
        ids=list(db.scalars(select(Order.id).where(*exact).order_by(Order.id.desc()).limit(51)))
        if len(ids)>=3:
            sample=ids[:50]
            title_key=func.replace(func.lower(func.trim(OrderLine.title)),'ё','е')
            count=func.count(func.distinct(OrderLine.order_id))
            works=db.execute(select(func.min(OrderLine.title),count).where(OrderLine.order_id.in_(sample),OrderLine.line_kind=='labor').group_by(title_key).having(count>=2).order_by(count.desc(),title_key).limit(20)).all()
            summary={'sample_size':len(sample),'limited':len(ids)>50,'exact_model':bool(device),
                     'works':[{'title':title,'orders':n} for title,n in works if safe_model(title)][:6]}
    return {'references':refs,'cases':results,'history_summary':summary,'symptom_groups':labels}
