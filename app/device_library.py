"""Optional equipment lookup backed solely by installed, read-only data packages."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from .db import db_session
from .domain import CATEGORIES, org, event, category_labels
from .schemas import Strict
from .security import current, require, can
from .device_packages import catalog, norm, SOURCES

router=APIRouter(prefix='/api/device-library')

class SettingsIn(Strict):
    enabled:bool

REPAIR_FIELDS={
    'phone':[
        ('Плата','Плата'),('Модель платы','Плата'),('Board ID','Плата'),
        ('Платформа (SoC)','Платформа'),('Процессор','Процессор'),('ОЗУ','ОЗУ'),
        ('Накопитель (варианты)','Память'),('Накопитель','Память'),
        ('Матрица','Матрица'),('Панель дисплея','Матрица'),('Тип дисплея','Тип экрана'),
        ('Разъём дисплея','Разъём дисплея'),('Шлейф дисплея','Шлейф дисплея'),
        ('Диагональ','Экран'),('Разрешение','Разрешение'),('Аккумулятор','Аккумулятор'),('USB-разъём','USB')],
    'tablet':[
        ('Плата','Плата'),('Модель платы','Плата'),('Board ID','Плата'),
        ('Платформа (SoC)','Платформа'),('Процессор','Процессор'),('ОЗУ','ОЗУ'),
        ('Накопитель (варианты)','Память'),('Накопитель','Память'),
        ('Матрица','Матрица'),('Панель дисплея','Матрица'),('Тип дисплея','Тип экрана'),
        ('Разъём дисплея','Разъём дисплея'),('Шлейф дисплея','Шлейф дисплея'),
        ('Диагональ','Экран'),('Разрешение','Разрешение'),('Аккумулятор','Аккумулятор'),('USB-разъём','USB')],
    'laptop':[
        ('Плата','Плата'),('Модель платы','Плата'),('Board ID','Плата'),
        ('Процессор','Процессор'),('Графика','Видеочип'),('ОЗУ','ОЗУ'),
        ('Накопитель','Накопитель'),('Тип накопителя','Тип накопителя'),
        ('Матрица','Матрица'),('Панель дисплея','Матрица'),('Разъём дисплея','Разъём дисплея'),
        ('Шлейф дисплея','Шлейф дисплея'),('Диагональ','Экран'),('Разрешение','Разрешение'),
        ('Аккумулятор','Аккумулятор')],
    'pc':[
        ('Плата','Материнская плата'),('Модель платы','Материнская плата'),('Board ID','Плата'),
        ('Процессор','Процессор'),('Графика','Видеокарта'),('ОЗУ','ОЗУ'),('Накопитель','Накопитель')],
    'monitor':[
        ('Модель панели','Матрица'),('Панель','Матрица'),('Матрица','Матрица'),
        ('Диагональ','Диагональ'),('Разрешение','Разрешение'),('Частота экрана','Частота'),
        ('Тип дисплея','Тип матрицы'),('Разъёмы','Разъёмы')],
    'printer':[
        ('Технология печати','Печать'),('Разрешение из каталога','Разрешение'),
        ('Языки печати','Языки печати')]
}

def repair_facts(category,rows,more=False):
    if not rows or more:return []
    if len(rows)==1:
        row=rows[0]
        if row.get('match_kind') not in ('exact','description'):return []
        trusted=bool(row.get('upstream_verified')) or category=='printer' and row.get('source')==SOURCES['foomatic']['name']
        if not trusted:return []
        specs=row.get('specs') or {}
    else:
        if not all(r.get('upstream_verified') for r in rows):return []
        specs={}
        for key,_label in REPAIR_FIELDS.get(category,[]):
            values=[(r.get('specs') or {}).get(key) for r in rows]
            if values and values[0] and all(v==values[0] for v in values):specs[key]=values[0]
    facts=[];labels=set()
    for key,label in REPAIR_FIELDS.get(category,[]):
        value=specs.get(key)
        if not isinstance(value,str) or not value.strip() or label in labels:continue
        facts.append({'label':label,'value':value.strip()[:120]});labels.add(label)
        if len(facts)>=6:break
    return facts

def suggestions(db,category,q,rows):
    if not org(db).device_library_enabled or len(norm(q))<2:return rows
    seen={norm(x['value']) for x in rows}
    added=[]
    for r in catalog().find(category,q,limit=12):
        k=norm(r['name'])
        if k in seen:continue
        seen.add(k);added.append({'value':r['name'],'uses':0,'source':'library'})
    return (rows[:6]+added+rows[6:])[:8] if added else rows

@router.get('/settings')
def settings(db:Session=Depends(db_session),u=Depends(require('settings'))):
    o=org(db)
    # Only the administrator's catalog page or an enabled lookup loads the files.
    sources=catalog().sources
    return {'enabled':o.device_library_enabled,'count':sum(s['count'] for s in sources),'sources':sources}

@router.put('/settings')
def set_settings(body:SettingsIn,db:Session=Depends(db_session),u=Depends(require('settings'))):
    o=org(db);o.device_library_enabled=body.enabled
    event(db,u,'device_library.settings','organization',o.id,{'enabled':body.enabled})
    db.commit();return settings(db,u)

@router.get('/lookup')
def lookup(category:str,q:str=Query(default='',max_length=240),db:Session=Depends(db_session),u=Depends(current)):
    if not (can(u,'orders') or can(u,'intake') or can(u,'buy')):raise HTTPException(403,'Недостаточно прав')
    if not org(db).device_library_enabled:return {'enabled':False,'items':[]}
    if category not in category_labels(db):raise HTTPException(422,'Неизвестная категория')
    found=catalog().find(category,q,exact=True,limit=25)
    rows=[r for r in found if r.get('upstream_verified') or category=='printer' and r.get('source')==SOURCES['foomatic']['name']]
    more=len(rows)>6
    items=rows[:6]
    return {'enabled':True,'items':items,'more':more,'repair_facts':repair_facts(category,rows,more)}
