"""Names are customizable; semantic states, payment and warranty logic stay stable."""
from fastapi import APIRouter,Depends,HTTPException
from pydantic import Field
from sqlalchemy import select,func
from sqlalchemy.orm import Session
from .db import db_session
from .domain import STATUSES,status_labels,org,event
from .models import Order
from .operations import lock_org
from .schemas import Strict
from .security import require
router=APIRouter()
MEANINGS={
 'received':'Техника принята, работа ещё не начата.',
 'diagnostics':'Выясняем причину неисправности и объём работ.',
 'approval':'Ожидаем решения клиента по стоимости или объёму ремонта.',
 'repair':'Выполняем согласованные работы.',
 'waiting_parts':'Ожидаем детали или материалы.',
 'outsource':'Оборудование передано стороннему исполнителю.',
 'ready':'Работа закончена, оборудование ещё не выдано.',
 'issued':'Оборудование выдано. Оплата учитывается отдельной отметкой.',
 'cancelled':'Ремонт не выполняется или отменён. Не подтверждает возврат техники.',
}
@router.get('/api/status-settings')
def read(db:Session=Depends(db_session),u=Depends(require('settings'))):
    counts=dict(db.execute(select(Order.status,func.count(Order.id)).group_by(Order.status)).all())
    labels=status_labels(db)
    return {'items':[{'key':k,'label':labels[k],'default':v,'meaning':MEANINGS[k],'count':counts.get(k,0)} for k,v in STATUSES.items()]}
class Labels(Strict):
    labels:dict[str,str]=Field(max_length=9)
@router.put('/api/status-settings')
def write(body:Labels,db:Session=Depends(db_session),u=Depends(require('settings'))):
    if set(body.labels)!=set(STATUSES):raise HTTPException(422,'Укажите названия всех этапов')
    labels={k:v.strip() for k,v in body.labels.items()}
    if any(not v or len(v)>50 or any(ord(c)<32 for c in v) for v in labels.values()) or len({v.casefold() for v in labels.values()})!=len(labels):
        raise HTTPException(422,'Названия должны быть непустыми, уникальными и не длиннее 50 символов')
    o=lock_org(db);old=status_labels(db);o.status_labels={k:v for k,v in labels.items() if v!=STATUSES[k]}
    event(db,u,'status.labels_updated','organization',1,{'before':old,'after':labels});db.commit()
    return {'ok':True}
