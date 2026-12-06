import hashlib, secrets
from datetime import timedelta
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError
from .db import db_session
from .models import LoginSession, User, now

ph=PasswordHasher()
ROLES={'director','reception','engineer','buyer','admin','finance'}
PERMISSIONS={
 'orders':{'director','reception','engineer','admin'},
 'intake':{'director','reception','engineer','admin'},
 'pricing':{'director','admin'},
 'buy':{'director','buyer','admin'},
 'settings':{'admin'},
 'forms':{'admin','director'},
 'archive':{'admin'},
 'users':{'admin'},
 'reports':{'director','admin'},
 'wages':{'director','admin','finance'},
 'staff_access':{'director','admin'},
 'staff_profiles':{'director','admin'},
 'own_wages':{'engineer','director','admin','finance'},
}
COOKIE='sc_session'
DUMMY_HASH=ph.hash('not-a-real-account')
def sha(data): return hashlib.sha256(data if isinstance(data,bytes) else data.encode()).hexdigest()
def verify(password, hashed):
    try: return ph.verify(hashed,password)
    except (VerificationError,InvalidHashError): return False

def resolve(db, token):
    if not token: return None,None
    session=db.get(LoginSession,sha(token))
    if not session or session.expires_at<=now(): return None,None
    user=db.get(User,session.user_id)
    if not user or not user.active: return None,None
    return user,session

def current(request:Request,db:Session=Depends(db_session)):
    user,session=resolve(db,request.cookies.get(COOKIE))
    if not user: raise HTTPException(401,'Войдите в систему')
    if request.method not in ('GET','HEAD','OPTIONS'):
        if not secrets.compare_digest(request.headers.get('x-csrf-token',''),session.csrf): raise HTTPException(403,'Неверный CSRF-токен')
    return user

def can(user, perm): return bool(set(user.roles)&PERMISSIONS[perm])
def require(perm):
    def dep(user=Depends(current)):
        if not can(user,perm): raise HTTPException(403,'Недостаточно прав')
        return user
    return dep

def new_session(db,user,hours):
    token=secrets.token_urlsafe(32)
    s=LoginSession(token_hash=sha(token),user_id=user.id,csrf=secrets.token_urlsafe(32),expires_at=now()+timedelta(hours=hours))
    db.add(s)
    return token,s
