"""Public customer identities, never staff identities.

A receipt plus phone proves one order, not ownership of a phone number or every
customer record. Each grant is tied to that specific order, its client and its
current tracking token; no lookup by phone is used to list repairs.
"""
from datetime import timedelta
from typing import Literal
import logging
import re
import secrets
from fastapi import APIRouter, BackgroundTasks, Depends, Form, Request, Query
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import select, update, delete, or_, case
from sqlalchemy.exc import IntegrityError
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session
from .db import db_session, customer_session
from .models import PortalAccount, PortalSession, PortalGrant, PortalChallenge, CustomerTracking, Order, now
from .security import sha, ph, verify, DUMMY_HASH
from .website_config import site_origin, TOKEN, normalize_tracking_phone
from .public_origin import request_is_secure
from .site_data import settings as website_settings, tracked_orders
from .access import mail_config, mail_ready, send_mail, email_valid

router=APIRouter()
COOKIE='sc_customer'
DAYS=30
log=logging.getLogger(__name__)

def enabled(db):
    return bool(site_origin() and website_settings(db).tracking)

def normalized_email(value):
    value=value.strip().lower()
    return value if value and value.isascii() and len(value)<=254 and email_valid(value) else None

def normalized_login(value):
    if not isinstance(value,str) or len(value)>254:return None,None
    email=normalized_email(value)
    if email:return 'email',email
    phone=normalize_tracking_phone(value)
    if phone:return 'phone',phone
    return None,None

def verified_account_phone(db,account_id):
    source=tracked_orders(db);c=source.c
    row=db.execute(
        select(c.phone).join(PortalGrant,PortalGrant.order_id==c.id).where(
            PortalGrant.account_id==account_id,
            PortalGrant.client_id==c.client_id,
            PortalGrant.tracking_token==c.token,
        ).order_by(PortalGrant.created_at.asc()).limit(1)
    ).first()
    return normalize_tracking_phone(row.phone) if row else None

def password_valid(value):
    return 12<=len(value)<=128 and len(value.encode('utf-8'))<=512 and '\x00' not in value

def current_portal(db,request):
    token=request.cookies.get(COOKIE,'')
    if not re.fullmatch(r'[A-Za-z0-9_-]{43}',token):return None,None
    session=db.get(PortalSession,sha(token))
    if not session or session.expires_at<=now():return None,None
    return db.get(PortalAccount,session.account_id),session

def valid_csrf(session,value):
    return bool(session and re.fullmatch(r'[A-Za-z0-9_-]{43}',value) and secrets.compare_digest(session.csrf,value))

def purge_expired_guests(db):
    cutoff=now()-timedelta(days=DAYS)
    db.execute(delete(PortalSession).where(PortalSession.expires_at<=now()))
    # Registered accounts and any guest with a still-valid session are retained.
    db.execute(delete(PortalAccount).where(
        PortalAccount.email==None,
        PortalAccount.created_at<=cutoff,
        ~select(PortalSession.account_id).where(PortalSession.account_id==PortalAccount.id).exists(),
    ))

def cleanup_expired_guests():
    # Use the same restricted database role as public customer requests.
    with customer_session() as db:
        purge_expired_guests(db)
        db.commit()

def new_session(db,account,request,response):
    # Rotation on login and email activation; guest sessions are also random.
    _,old=current_portal(db,request)
    if old:db.delete(old)
    purge_expired_guests(db)
    token=secrets.token_urlsafe(32)
    db.add(PortalSession(token_hash=sha(token),account_id=account.id,csrf=secrets.token_urlsafe(32),expires_at=now()+timedelta(days=DAYS)))
    db.commit()
    response.set_cookie(COOKIE,token,httponly=True,secure=request_is_secure(request),samesite='lax',max_age=DAYS*86400,path='/')
    response.delete_cookie(LOGIN_CSRF,path='/account')
    return response

def grant_query(db,account_id):
    source=tracked_orders(db);c=source.c
    return select(c.id,c.series,c.sequence,c.device,c.status,c.created_at,c.updated_at).join(PortalGrant,PortalGrant.order_id==c.id).where(PortalGrant.account_id==account_id,PortalGrant.client_id==c.client_id,PortalGrant.tracking_token==c.token),c

def saved_order(db,request,token):
    account,_=current_portal(db,request)
    if not account:return None
    query,c=grant_query(db,account.id)
    return db.execute(query.where(c.token==token)).first()

def remember_order(db,request,response,order_id,client_id,token):
    account,session=current_portal(db,request)
    if not account:
        account=PortalAccount()
        db.add(account);db.flush()
    insert=pg_insert if db.bind.dialect.name=='postgresql' else sqlite_insert
    if not account.phone:
        source=tracked_orders(db);c=source.c
        row=db.execute(select(c.phone).where(c.id==order_id,c.client_id==client_id,c.token==token)).first()
        account.phone=normalize_tracking_phone(row.phone) if row else None
    db.execute(insert(PortalGrant).values(account_id=account.id,order_id=order_id,client_id=client_id,tracking_token=token,created_at=now()).on_conflict_do_update(index_elements=['account_id','order_id'],set_={'client_id':client_id,'tracking_token':token}))
    if not session:return new_session(db,account,request,response)
    db.commit()
    return response

def page(db,body,title,status=200):
    from .public_site import shell,organization
    return HTMLResponse(shell(organization(db),body,title,enabled(db),body_class='site-portal'),status_code=status)

def unavailable(db):
    return page(db,'<section class="status-card"><h1>Личный кабинет недоступен</h1><p>Свяжитесь с сервисным центром.</p></section>','Личный кабинет',404)

def form(action,fields,button,session=None):
    from .public_site import e
    hidden=f'<input type="hidden" name="csrf" value="{e(session.csrf)}">' if session else ''
    return f'<form class="form" method="post" action="{action}">{hidden}{fields}<button type="submit">{button}</button></form>'

EMAIL='<label for="email">Электронная почта</label><input id="email" name="email" type="email" autocomplete="email" maxlength="254" required>'
LOGIN='<label for="login">Электронная почта или телефон</label><input id="login" name="login" type="text" inputmode="text" autocomplete="username" autocapitalize="none" spellcheck="false" placeholder="Почта или +7 900 123-45-67" maxlength="254" required>'
PASSWORD='<label for="password">Пароль</label><input id="password" name="password" type="password" autocomplete="new-password" minlength="12" maxlength="128" required><p class="muted">Не менее 12 символов.</p>'
CODE='<label for="code">Код из письма</label><input id="code" name="code" autocomplete="one-time-code" maxlength="22" required spellcheck="false">'
def panel(title,body,error=''):
    from .public_site import e
    msg=f'<div class="error" role="alert">{e(error)}</div>' if error else ''
    return f'<section class="status-card"><h1>{e(title)}</h1>{msg}{body}</section>'
LOGIN_CSRF='sc_login_csrf'

def login_view(db,error='',status=200,csrf=''):
    from .public_site import e
    fields=f'<input type="hidden" name="csrf" value="{e(csrf)}">'+LOGIN+PASSWORD.replace('new-password','current-password').replace(' minlength="12"','').replace('<p class="muted">Не менее 12 символов.</p>','')
    fields+='<label class="remember"><input type="checkbox" name="transfer" value="1"> Добавить ремонты, сохранённые на этом устройстве</label>'
    return page(db,panel('Вход в кабинет','<p>Входите по подтверждённой почте или по телефону из сохранённой квитанции.</p>'+form('/account/login',fields,'Войти')+'<p><a href="/account/recovery">Забыли пароль?</a></p><p>Первый визит? <a href="/#track">Проверьте заявку по квитанции</a>.</p>',error),'Вход',status)

def login_form(db,request,error='',status=200,token=''):
    token=token if re.fullmatch(r'[A-Za-z0-9_-]{43}',token or '') else secrets.token_urlsafe(32)
    response=login_view(db,error,status,token)
    response.set_cookie(LOGIN_CSRF,token,httponly=True,secure=request_is_secure(request),samesite='lax',max_age=600,path='/account')
    return response
def order_cards(rows):
    from .public_site import e,STEPS
    from .domain import order_number
    return ''.join(f'<article class="card repair-card"><div class="muted">Заявка № {e(order_number(r))}</div><h3>{e(r.device)}</h3><div class="status"><strong>{e(STEPS.get(r.status,("В обработке",""))[0])}</strong><p>{e(STEPS.get(r.status,("","Уточните подробности в сервисном центре."))[1])}</p></div></article>' for r in rows)

@router.get('/account',response_class=HTMLResponse)
def account_page(request:Request,section:Literal['active','completed']='active',page_no:int=Query(default=1,ge=1,le=1000000),db:Session=Depends(db_session)):
    if not enabled(db):return unavailable(db)
    account,session=current_portal(db,request)
    if not account:return login_form(db,request,token=request.cookies.get(LOGIN_CSRF,''))
    from .public_site import e
    query,c=grant_query(db,account.id)
    query=query.where(c.status.in_(('issued','cancelled')) if section=='completed' else c.status.not_in(('issued','cancelled')))
    rows=list(db.execute(query.order_by(c.updated_at.desc(),c.id.desc()).offset((page_no-1)*50).limit(51)))
    more=len(rows)>50;rows=rows[:50]
    body='<section class="account-head"><div><div class="eyebrow">Личный кабинет</div><h1>Мои ремонты</h1></div>'+form('/account/logout','', 'Выйти',session)+'</section>'
    if account.email:body+=f'<p class="muted">Вход: {e(account.email)}</p>'
    else:
        body+='<div class="card account-note"><h3>Ремонты сохранены на этом устройстве</h3><p>Гостевой доступ на этом устройстве действует 30 дней. Чтобы открыть ремонты на других устройствах и сохранить кабинет надолго, подтвердите почту и задайте пароль.</p>'
        if mail_ready(mail_config(db)):body+='<a class="button" href="/account/register">Создать личный кабинет</a>'
        else:body+='<p class="muted">Привязка почты пока недоступна. Гостевой доступ на этом устройстве действует 30 дней.</p>'
        body+='</div>'
    body+='<nav class="account-tabs" aria-label="Ремонты">'+''.join(f'<a href="/account?section={key}"'+(' aria-current="page"' if section==key else '')+f'>{label}</a>' for key,label in (('active','Активные'),('completed','Завершённые')))+'</nav>'
    body+='<section class="section"><h2>'+('Завершённые ремонты' if section=='completed' else 'Активные ремонты')+'</h2>'+('<div class="grid">'+order_cards(rows)+'</div>' if rows else '<p class="muted">Здесь пока нет подтверждённых заявок.</p>')
    if page_no>1 or more:
        body+='<div class="account-pager">'
        if page_no>1:body+=f'<a href="/account?section={section}&amp;page_no={page_no-1}">← Назад</a>'
        body+=f'<span>Страница {page_no}</span>'
        if more:body+=f'<a href="/account?section={section}&amp;page_no={page_no+1}">Далее →</a>'
        body+='</div>'
    body+='</section>'
    body+='<div class="card"><h3>Добавить ремонт</h3><p>Откройте ссылку или отсканируйте QR с новой квитанции и подтвердите телефон. Заявка появится здесь.</p><a class="button" href="/?add=1#track">Добавить по квитанции</a></div>'
    if not account.email:body+='<p><a href="/account/login">Уже есть кабинет? Войти по почте или телефону</a> · При входе можно перенести сохранённые здесь ремонты в свой кабинет.</p>'
    return page(db,body,'Мои ремонты')

@router.get('/account/login',response_class=HTMLResponse)
def login_get(request:Request,db:Session=Depends(db_session)):
    return login_form(db,request,token=request.cookies.get(LOGIN_CSRF,'')) if enabled(db) else unavailable(db)

@router.post('/account/login',response_class=HTMLResponse)
def login_post(request:Request,login:str=Form('',max_length=254),email:str=Form('',max_length=254),password:str=Form(...,max_length=128),transfer:str=Form('',max_length=1),csrf:str=Form(...,max_length=64),db:Session=Depends(db_session)):
    from .public_site import allow_ip
    if not enabled(db):return unavailable(db)
    cookie=request.cookies.get(LOGIN_CSRF,'')
    if not re.fullmatch(r'[A-Za-z0-9_-]{43}',cookie) or not re.fullmatch(r'[A-Za-z0-9_-]{43}',csrf) or not secrets.compare_digest(cookie,csrf):
        return login_form(db,request,'Форма входа устарела. Обновите страницу и попробуйте снова.',403)
    if not allow_ip(request):return login_form(db,request,'Попробуйте позже.',429,cookie)
    kind,value=normalized_login(login or email)
    error='Не удалось войти. Проверьте почту или телефон и пароль либо попробуйте позже.'
    account=None
    if kind=='email':
        account=db.scalar(select(PortalAccount).where(PortalAccount.email==value))
    elif kind=='phone':
        matches=list(db.scalars(select(PortalAccount).where(PortalAccount.phone==value,PortalAccount.password_hash!=None).limit(2)))
        if len(matches)==1:account=matches[0]
    if account and account.password_hash:
        t=now();expired=or_(PortalAccount.failed_at==None,PortalAccount.failed_at<=t-timedelta(minutes=15))
        reserved=db.execute(update(PortalAccount).where(PortalAccount.id==account.id,or_(expired,PortalAccount.failures<8)).values(failed_at=case((expired,t),else_=PortalAccount.failed_at),failures=case((expired,1),else_=PortalAccount.failures+1))).rowcount
        if reserved!=1:db.rollback();return login_form(db,request,error,400,cookie)
        db.refresh(account)
        if not account.password_hash or not verify(password,account.password_hash):db.commit();return login_form(db,request,error,400,cookie)
        account.failures=0;account.failed_at=None
        if not account.phone:
            account.phone=verified_account_phone(db,account.id)
        # Merge only explicitly proven grants in this browser, and only on opt-in.
        guest,_=current_portal(db,request)
        if transfer=='1' and guest and not guest.email and guest.id!=account.id:
            source=tracked_orders(db);c=source.c
            grants=list(db.execute(select(PortalGrant.order_id,PortalGrant.client_id,PortalGrant.tracking_token).join(source,c.id==PortalGrant.order_id).where(PortalGrant.account_id==guest.id,PortalGrant.client_id==c.client_id,PortalGrant.tracking_token==c.token)))
            insert=pg_insert if db.bind.dialect.name=='postgresql' else sqlite_insert
            for grant in grants:
                db.execute(insert(PortalGrant).values(account_id=account.id,order_id=grant.order_id,client_id=grant.client_id,tracking_token=grant.tracking_token,created_at=now()).on_conflict_do_update(index_elements=['account_id','order_id'],set_={'client_id':grant.client_id,'tracking_token':grant.tracking_token}))
        return new_session(db,account,request,RedirectResponse('/account',303))
    verify(password,DUMMY_HASH)
    return login_form(db,request,error,400,cookie)

@router.post('/account/logout')
def logout(request:Request,csrf:str=Form(...,max_length=64),db:Session=Depends(db_session)):
    account,session=current_portal(db,request)
    if not valid_csrf(session,csrf):return page(db,panel('Выйдите повторно','<a href="/account">Открыть кабинет</a>'),'Выход',403)
    db.delete(session);db.commit()
    response=RedirectResponse('/',303);response.delete_cookie(COOKIE,path='/');return response

def registration_view(db,session,error='',status=200,confirm=False,email=''):
    from .public_site import e
    email_field=EMAIL.replace('name="email"','name="email" value="'+e(email)+'"')
    body='<p>Подтвердите почту, чтобы сохранить доступ к своим заявкам.</p>'
    body+=form('/account/register/confirm' if confirm else '/account/register',email_field+(CODE+PASSWORD if confirm else ''),'Создать кабинет' if confirm else 'Получить код',session)
    if confirm:body+='<p><a href="/account/register">Отправить код повторно</a></p>'
    return page(db,panel('Создание кабинета',body,error),'Создание кабинета',status)

def recovery_view(db,error='',status=200,confirm=False,email=''):
    from .public_site import e
    email_field=EMAIL.replace('name="email"','name="email" value="'+e(email)+'"')
    body='<p>Укажите подтверждённую почту кабинета.</p>'+form('/account/recovery/confirm' if confirm else '/account/recovery',email_field+(CODE+PASSWORD if confirm else ''),'Установить новый пароль' if confirm else 'Получить код')
    if confirm:body+='<p><a href="/account/recovery">Отправить код повторно</a></p>'
    if not mail_ready(mail_config(db)):body='<p>Восстановление по почте сейчас недоступно. Свяжитесь с сервисным центром.</p><p><a href="/account/login">Вернуться ко входу</a></p>'
    return page(db,panel('Восстановление доступа',body,error),'Восстановление доступа',status)

def eligible_guest(db,request):
    account,session=current_portal(db,request)
    if not account or account.email or not db.execute(grant_query(db,account.id)[0].limit(1)).first():return None,None
    return account,session

def send_code(config,email,code):
    try:send_mail(config,email,'Сервисный центр: подтверждение кабинета','Код: '+code+'\nДействует 20 минут. Не сообщайте его другим людям. Если вы не запрашивали код, проигнорируйте письмо.')
    except Exception:log.warning('Customer portal email delivery failed')

def issue_code(db,account,email,purpose,tasks):
    config=mail_config(db)
    if not mail_ready(config):return
    t=now();code=secrets.token_urlsafe(16)
    expired=or_(PortalAccount.mail_started==None,PortalAccount.mail_started<=t-timedelta(hours=1))
    quota=db.execute(update(PortalAccount).where(PortalAccount.id==account.id,or_(expired,PortalAccount.mail_count<3)).values(mail_started=case((expired,t),else_=PortalAccount.mail_started),mail_count=case((expired,1),else_=PortalAccount.mail_count+1))).rowcount
    if quota!=1:db.rollback();return
    insert=pg_insert if db.bind.dialect.name=='postgresql' else sqlite_insert
    # At most one delivery per email/purpose in a minute, across workers.
    vals={'account_id':account.id,'token_hash':sha(code),'sent_at':t,'expires_at':t+timedelta(minutes=20)}
    sent=db.execute(insert(PortalChallenge).values(email=email,purpose=purpose,**vals).on_conflict_do_update(index_elements=['email','purpose'],set_=vals,where=PortalChallenge.sent_at<=t-timedelta(minutes=1))).rowcount
    if not sent:db.rollback();return
    db.commit()
    tasks.add_task(send_code,config,email,code)

def consume_code(db,account,email,purpose,code):
    if not TOKEN.fullmatch(code):return False
    # DELETE is atomic: the same email proof cannot be redeemed twice.
    removed=db.execute(delete(PortalChallenge).where(PortalChallenge.email==email,PortalChallenge.purpose==purpose,PortalChallenge.account_id==account.id,PortalChallenge.token_hash==sha(code),PortalChallenge.expires_at>now())).rowcount
    return removed==1

@router.get('/account/register',response_class=HTMLResponse)
def register_get(request:Request,db:Session=Depends(db_session)):
    if not enabled(db):return unavailable(db)
    account,session=eligible_guest(db,request)
    if not account:return RedirectResponse('/account',303)
    if not mail_ready(mail_config(db)):return page(db,panel('Почта пока недоступна','<a href="/account">Вернуться к ремонтам</a>'),'Кабинет',503)
    return registration_view(db,session)

@router.post('/account/register',response_class=HTMLResponse)
def register_post(request:Request,tasks:BackgroundTasks,email:str=Form(...,max_length=254),csrf:str=Form(...,max_length=64),db:Session=Depends(db_session)):
    from .public_site import allow_ip
    if not enabled(db):return unavailable(db)
    account,session=eligible_guest(db,request)
    if not account or not valid_csrf(session,csrf):return RedirectResponse('/account',303)
    if not allow_ip(request):return registration_view(db,session,'Попробуйте позже.',429)
    email=normalized_email(email)
    if not email:return registration_view(db,session,'Проверьте адрес почты.',400)
    if not mail_ready(mail_config(db)):return registration_view(db,session,'Почта пока недоступна.',503)
    if not db.scalar(select(PortalAccount.id).where(PortalAccount.email==email)):
        issue_code(db,account,email,'register',tasks)
    return registration_view(db,session,'Если адрес доступен, письмо с кодом отправлено. Если кабинет уже существует, войдите в него.',confirm=True,email=email)

@router.post('/account/register/confirm',response_class=HTMLResponse)
def register_confirm(request:Request,email:str=Form(...,max_length=254),code:str=Form(...,max_length=22),password:str=Form(...,max_length=128),csrf:str=Form(...,max_length=64),db:Session=Depends(db_session)):
    from .public_site import allow_ip
    if not enabled(db):return unavailable(db)
    account,session=eligible_guest(db,request)
    if not account or not valid_csrf(session,csrf):return RedirectResponse('/account',303)
    if not allow_ip(request):return registration_view(db,session,'Попробуйте позже.',429,True)
    email=normalized_email(email)
    if not email or not password_valid(password):return registration_view(db,session,'Проверьте почту и пароль.',400,True)
    db.execute(update(PortalAccount).where(PortalAccount.id==account.id).values(mail_count=PortalAccount.mail_count))
    db.refresh(account)
    if account.email or not consume_code(db,account,email,'register',code):
        db.rollback();return registration_view(db,session,'Код недействителен. Запросите новый.',400,True,email=email)
    # Lock guest account; the same guest cannot be converted twice.
    try:
        changed=db.execute(update(PortalAccount).where(PortalAccount.id==account.id,PortalAccount.email==None).values(email=email,password_hash=ph.hash(password))).rowcount
        if changed!=1:db.rollback();return RedirectResponse('/account',303)
        db.flush()
        db.refresh(account)
        if not account.phone:
            account.phone=verified_account_phone(db,account.id)
        db.flush()
        db.execute(delete(PortalSession).where(PortalSession.account_id==account.id,PortalSession.token_hash!=session.token_hash))
        db.execute(delete(PortalChallenge).where(PortalChallenge.account_id==account.id))
        return new_session(db,account,request,RedirectResponse('/account',303))
    except IntegrityError:
        db.rollback();return registration_view(db,session,'Не удалось создать кабинет. Попробуйте войти.',400)

@router.get('/account/recovery',response_class=HTMLResponse)
def recovery_get(db:Session=Depends(db_session)):
    return recovery_view(db) if enabled(db) else unavailable(db)

@router.post('/account/recovery',response_class=HTMLResponse)
def recovery_post(request:Request,tasks:BackgroundTasks,email:str=Form(...,max_length=254),db:Session=Depends(db_session)):
    from .public_site import allow_ip
    if not enabled(db):return unavailable(db)
    if not allow_ip(request):return recovery_view(db,'Попробуйте позже.',429)
    email=normalized_email(email)
    account=db.scalar(select(PortalAccount).where(PortalAccount.email==email)) if email else None
    if account and account.password_hash:issue_code(db,account,email,'reset',tasks)
    return recovery_view(db,'Если кабинет существует, письмо с кодом отправлено.',confirm=True,email=email or '')

@router.post('/account/recovery/confirm',response_class=HTMLResponse)
def recovery_confirm(request:Request,email:str=Form(...,max_length=254),code:str=Form(...,max_length=22),password:str=Form(...,max_length=128),db:Session=Depends(db_session)):
    from .public_site import allow_ip
    if not enabled(db):return unavailable(db)
    if not allow_ip(request):return recovery_view(db,'Попробуйте позже.',429,True)
    email=normalized_email(email)
    if not email or not password_valid(password):return recovery_view(db,'Проверьте почту и пароль.',400,True)
    account=db.scalar(select(PortalAccount).where(PortalAccount.email==email))
    if account:db.execute(update(PortalAccount).where(PortalAccount.id==account.id).values(mail_count=PortalAccount.mail_count))
    if not account or not consume_code(db,account,email,'reset',code):
        db.rollback();return recovery_view(db,'Код недействителен. Запросите новый.',400,True,email=email)
    account.password_hash=ph.hash(password);account.failed_at=None;account.failures=0
    db.execute(delete(PortalSession).where(PortalSession.account_id==account.id))
    db.execute(delete(PortalChallenge).where(PortalChallenge.account_id==account.id))
    db.commit()
    response=RedirectResponse('/account/login',303)
    response.delete_cookie(COOKIE,path='/')
    return response
