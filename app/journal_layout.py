"""Organization defaults for the order journal, independent from personal overrides."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy import update
from sqlalchemy.orm import Session
from .db import db_session
from .models import Organization
from .domain import org, event
from .schemas import Strict
from .security import require
from .intake_config import public_policy

router=APIRouter(prefix='/api/journal-layout')
BASE={'id':'Номер','device':'Оборудование / неисправность','client.name':'Клиент','status':'Статус','total':'Сумма','created_at':'Принято'}
OPTIONAL={'assignee_name':'Ответственный','category':'Категория','equipment_type':'Вид техники','serial_number':'Серийный номер','storage_label':'Место хранения','callback_on':'Дата звонка','updated_at':'Обновлено','issued_on':'Выдано','warranty_decision':'Гарантийное обращение','payment':'Оплата','custom-fields':'Доп. поля (общая колонка)'}
REQUIRED={'id','device','status'}

def catalog(db):
    from .domain import CATEGORIES
    choices={**BASE,**OPTIONAL}
    policies=public_policy(db)
    for category,policy in policies.items():
        for f in policy.get('fields',[]):
            if f.get('active',True):
                choices[f"extra:{category}:{f['key']}"]=f"{f['label']} · {CATEGORIES.get(category,category)}"
    return choices

def standard_columns(db):
    columns=list(BASE)
    if any(f.get('active',True) and f.get('show_in_journal') for p in public_policy(db).values() for f in p.get('fields',[])):
        columns.append('custom-fields')
    return columns

def layout_snapshot(db):
    o=org(db);choices=catalog(db);standard=standard_columns(db)
    configured=o.journal_layout
    columns=[x for x in (configured or standard) if x in choices]
    if not REQUIRED<=set(columns):columns=standard
    return {'columns':columns,'choices':choices,'standard':standard,'customized':bool(configured)}

class LayoutIn(Strict):
    columns:list[str]|None=Field(default=None,max_length=80)

@router.get('')
def get_layout(db:Session=Depends(db_session),u=Depends(require('orders'))):
    return layout_snapshot(db)

@router.put('')
def save_layout(body:LayoutIn,db:Session=Depends(db_session),u=Depends(require('forms'))):
    choices=catalog(db)
    if body.columns is not None:
        if len(set(body.columns))!=len(body.columns) or not REQUIRED<=set(body.columns) or any(c not in choices for c in body.columns):
            raise HTTPException(422,'Проверьте колонки: номер, оборудование и статус обязательны; недоступные поля нельзя добавить.')
    o=org(db)
    db.execute(update(Organization).where(Organization.id==o.id).values(journal_layout=body.columns or []))
    event(db,u,'organization.journal_layout','organization',o.id,{'columns':body.columns})
    db.commit()
    return layout_snapshot(db)
