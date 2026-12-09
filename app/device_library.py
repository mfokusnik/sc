"""Optional equipment lookup backed solely by installed, read-only data packages."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from .db import db_session
from .domain import CATEGORIES, org, event, category_labels
from .schemas import Strict
from .security import current, require, can
from .device_packages import catalog, norm

router=APIRouter(prefix='/api/device-library')

class SettingsIn(Strict):
    enabled:bool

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
    rows=catalog().find(category,q,exact=True,limit=7)
    return {'enabled':True,'items':rows[:6],'more':len(rows)>6}
