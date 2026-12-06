"""Informational staff duties, separate from authorization; local avatars."""
from io import BytesIO
import hashlib
from PIL import Image, ImageOps, UnidentifiedImageError
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Response
from pydantic import Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from .db import db_session
from .models import User, StaffProfile
from .security import current, require
from .schemas import Strict
from .domain import get, event

router=APIRouter(prefix='/api/staff-profiles')
DUTIES={
 'intake':'Приём техники и оформление заявок',
 'client_contact':'Связь с клиентами и согласование работ',
 'diagnostics':'Диагностика оборудования',
 'repair':'Ремонт и тестирование техники',
 'refill':'Заправка и восстановление картриджей',
 'issue':'Выдача техники и проверка комплектности',
 'sales':'Продажа товаров и услуг',
 'procurement':'Закупка запчастей и материалов',
 'stock':'Учёт склада и расходных материалов',
 'quality':'Контроль качества работ',
 'management':'Организация работы сервисного центра',
 'finance':'Расчёты, выплаты и финансовый контроль',
 'administration':'Администрирование SC и поддержка сотрудников',
 'training':'Обучение и помощь новым сотрудникам',
}
ROLE_DUTIES={
 'reception':('intake','client_contact','issue'),
 'engineer':('diagnostics','repair','quality'),
 'buyer':('procurement','stock'),
 'director':('management','quality','training'),
 'finance':('finance',),
 'admin':('administration',),
}

def suggested(user):
    return list(dict.fromkeys(d for role in user.roles for d in ROLE_DUTIES.get(role,())))

def describe(user,profile):
    return {'id':user.id,'name':user.name,'active':user.active,
            'position':profile.position if profile else '',
            'duties':profile.duties if profile and profile.duties is not None else suggested(user),
            'suggested':not profile or profile.duties is None,
            'duty_note':profile.duty_note if profile else '',
            'avatar_version':profile.avatar_version if profile else None}

def lock_profile(db,uid):
    db.execute(update(User).where(User.id==uid).values(id=User.id))
    profile=db.get(StaffProfile,uid,populate_existing=True)
    if profile is None:
        profile=StaffProfile(user_id=uid,position='',duty_note='')
        db.add(profile);db.flush()
    return profile

@router.get('/me')
def mine(db:Session=Depends(db_session),u=Depends(current)):
    return {'profile':describe(u,db.get(StaffProfile,u.id)),'catalog':DUTIES}

@router.get('')
def directory(db:Session=Depends(db_session),u=Depends(require('staff_profiles'))):
    rows=db.execute(select(User,StaffProfile).outerjoin(StaffProfile,StaffProfile.user_id==User.id).order_by(User.active.desc(),User.name))
    return {'items':[describe(user,profile) for user,profile in rows],'catalog':DUTIES}

class DutiesIn(Strict):
    position:str=Field(default='',max_length=160)
    duties:list[str]=Field(default_factory=list,max_length=len(DUTIES))
    duty_note:str=Field(default='',max_length=4000)

@router.put('/{uid}/duties')
def set_duties(uid:int,body:DutiesIn,db:Session=Depends(db_session),u=Depends(require('staff_profiles'))):
    target=get(db,User,uid)
    if any(d not in DUTIES for d in body.duties) or len(set(body.duties))!=len(body.duties):
        raise HTTPException(422,'Проверьте список обязанностей')
    p=lock_profile(db,uid)
    p.position=body.position.strip();p.duties=body.duties;p.duty_note=body.duty_note.strip()
    event(db,u,'staff.duties_updated','user',uid)
    db.commit()
    return describe(target,p)

MAX_AVATAR=5*1024*1024

def normalize_avatar(raw):
    if len(raw)>MAX_AVATAR:raise HTTPException(413,'Фото не должно превышать 5 МБ')
    try:
        with Image.open(BytesIO(raw)) as source:
            if source.format not in ('JPEG','PNG','WEBP') or source.width*source.height>16000000 or getattr(source,'n_frames',1)!=1:
                raise ValueError('invalid image')
            image=ImageOps.exif_transpose(source).convert('RGBA')
            image=ImageOps.fit(image,(256,256),method=Image.Resampling.LANCZOS)
            background=Image.new('RGB',image.size,'white')
            background.paste(image,mask=image.getchannel('A'))
            out=BytesIO();background.save(out,format='JPEG',quality=85)
            return out.getvalue()
    except (UnidentifiedImageError,OSError,ValueError,Image.DecompressionBombError,Image.DecompressionBombWarning):
        raise HTTPException(422,'Выберите корректное фото JPEG, PNG или WebP (без анимации) до 16 мегапикселей')

@router.put('/me/avatar')
def upload_avatar(file:UploadFile=File(...),db:Session=Depends(db_session),u=Depends(current)):
    raw=file.file.read(MAX_AVATAR+1)
    image=normalize_avatar(raw)
    p=lock_profile(db,u.id);p.avatar=image;p.avatar_version=hashlib.sha256(image).hexdigest()
    event(db,u,'staff.avatar_updated','user',u.id)
    db.commit()
    return {'profile':describe(u,p),'catalog':DUTIES}

@router.delete('/me/avatar')
def remove_avatar(db:Session=Depends(db_session),u=Depends(current)):
    p=lock_profile(db,u.id);p.avatar=None;p.avatar_version=None
    event(db,u,'staff.avatar_removed','user',u.id);db.commit()
    return {'profile':describe(u,p),'catalog':DUTIES}

@router.get('/{uid}/avatar')
def avatar(uid:int,db:Session=Depends(db_session),u=Depends(current)):
    p=db.get(StaffProfile,uid)
    if not p or not p.avatar:raise HTTPException(404,'Фото не задано')
    return Response(content=p.avatar,media_type='image/jpeg',headers={'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff'})
