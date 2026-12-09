"""Managed VPS routing. Only the administrator can change a fixed set of routes."""
import ipaddress
import json
import os
import re
import shutil
import socket
import ssl
import threading
from pathlib import Path
from urllib.request import Request as HttpRequest, build_opener, ProxyHandler
from urllib.error import URLError
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from pydantic import Field
from typing import Literal
from .db import db_session
from .security import require
from .schemas import Strict
from .operations import lock_org
from .domain import org, event
from .website_config import website_settings

router=APIRouter()
ADMIN=os.getenv('SC_PROXY_ADMIN','')
LOCK=threading.Lock()
OPENER=build_opener(ProxyHandler({}))

class Routes(Strict):
    ip:str=Field(default='',max_length=64)
    site_mode:Literal['domain','ip','off']='off'
    site_domain:str=Field(default='',max_length=253)
    www:bool=False
    staff_mode:Literal['domain','ip','private']='private'
    staff_domain:str=Field(default='',max_length=253)

def public_ip(value):
    try:
        ip=ipaddress.IPv4Address(value.strip())
        if not ip.is_global:raise ValueError()
        return str(ip)
    except (ValueError,AttributeError):
        raise HTTPException(422,'Укажите публичный IPv4-адрес сервера')

def domain(value):
    try:
        host=value.strip().rstrip('.').encode('idna').decode('ascii').lower()
    except (ValueError,UnicodeError):
        raise HTTPException(422,'Некорректное доменное имя')
    if len(host)>253 or '.' not in host or not re.fullmatch(r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?',host):
        raise HTTPException(422,'Введите домен без протокола, порта и пути')
    return host

def normalize(body):
    b=body.model_copy()
    b.ip=public_ip(b.ip) if b.ip else ''
    if b.site_mode=='domain':b.site_domain=domain(b.site_domain)
    else:b.site_domain='';b.www=False
    if b.staff_mode=='domain':b.staff_domain=domain(b.staff_domain)
    else:b.staff_domain=''
    if b.site_mode=='ip' or b.staff_mode=='ip':
        b.ip=public_ip(b.ip)
    hosts=[x for x in (b.site_domain,'www.'+b.site_domain if b.www else '',b.staff_domain) if x]
    if len(hosts)!=len(set(hosts)):raise HTTPException(422,'Адреса рабочего интерфейса и сайта должны различаться')
    return b

def addresses(b):
    site=('https://'+b.site_domain if b.site_mode=='domain' else 'https://'+b.ip+':8443' if b.site_mode=='ip' else '')
    staff=('https://'+b.staff_domain if b.staff_mode=='domain' else 'https://'+b.ip if b.staff_mode=='ip' else '')
    return {'site':site,'staff':staff}

def caddyfile(b):
    # User values are validated as individual domain names / public IPv4.
    # Upstreams, admin address, ports and directives are never user-controlled.
    lines=['{',' admin 172.31.93.2:2019']
    if b.site_mode=='ip' or b.staff_mode=='ip':lines.append(' default_sni '+b.ip)
    lines.extend(['}','','http://:80 {',' respond "SC: configure domains in the administration interface" 404','}'])
    def add(host,upstream,ip=False,redirect=None):
        lines.extend(['',host+' {'])
        if ip:
            lines.extend([' tls {','  issuer acme {','   profile shortlived','  }',' }'])
        if redirect:lines.append(' redir '+redirect+'{uri} permanent')
        else:lines.append(' reverse_proxy '+upstream)
        lines.append('}')
    a=addresses(b)
    if b.staff_mode=='ip':add('http://'+b.ip,'web:9232',redirect=a['staff'])
    if a['site']:add(a['site'],'site:9233',b.site_mode=='ip')
    if b.www:add('https://www.'+b.site_domain,'site:9233',redirect=a['site'])
    if a['staff']:add(a['staff'],'web:9232',b.staff_mode=='ip')
    return '\n'.join(lines)+'\n'

def proxy(method,path,body=None,content_type='application/json'):
    if ADMIN!='http://172.31.93.2:2019':
        raise HTTPException(409,'Установка использует внешний прокси или локальный режим')
    req=HttpRequest(ADMIN+path,data=body,method=method,headers={'Content-Type':content_type})
    try:
        with OPENER.open(req,timeout=12) as res:return res.read(2_000_000)
    except (OSError,URLError) as e:
        raise HTTPException(502,'Caddy не принял конфигурацию или недоступен. Проверьте журнал proxy.') from e

def check_dns(b):
    result=[]
    for host in [b.site_domain,'www.'+b.site_domain if b.www else '',b.staff_domain]:
        if not host:continue
        try:ips=sorted({r[4][0] for r in socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)})
        except OSError:ips=[]
        result.append({'host':host,'addresses':ips,'matches':bool(ips and b.ip and set(ips)=={b.ip}) if b.ip else None})
    return result

def stored(db):
    return Routes.model_validate((org(db).intake_policy or {}).get('_infrastructure') or {})

def tls_status(url):
    if not url or not ADMIN:return None
    from urllib.parse import urlsplit
    p=urlsplit(url)
    try:
        # Connect only to the managed Caddy container, never to arbitrary user URLs.
        with socket.create_connection(('172.31.93.2',p.port or 443),timeout=2) as sock:
            with ssl.create_default_context().wrap_socket(sock,server_hostname=p.hostname) as tls:
                return {'ready':True,'expires':tls.getpeercert().get('notAfter')}
    except (OSError,ValueError):
        return {'ready':False,'expires':None}

def stats():
    disk=shutil.disk_usage('/app/backups' if Path('/app/backups').is_dir() else '.')
    memory={}
    try:
        for line in Path('/proc/meminfo').read_text().splitlines():
            key,_,v=line.partition(':')
            if key in ('MemTotal','MemAvailable'):memory[key]=int(v.split()[0])*1024
    except (OSError,ValueError):pass
    try:load=list(os.getloadavg())
    except (OSError,AttributeError):load=None
    return {'disk_total':disk.total,'disk_free':disk.free,'memory_total':memory.get('MemTotal'),
            'memory_available':memory.get('MemAvailable'),'load':load,'cpu_count':os.cpu_count()}

def site_ready():
    try:
        with OPENER.open('http://site:9233/healthz',timeout=2) as res:return res.status==200
    except OSError:return False

def status(db):
    b=stored(db);a=addresses(b)
    proxy_ok=False
    if ADMIN:
        try:proxy('GET','/config/');proxy_ok=True
        except HTTPException:pass
    return {'managed':bool(ADMIN),'proxy_ok':proxy_ok,'settings':b.model_dump(),'urls':a,
            'tls':{k:tls_status(v) for k,v in a.items()} if proxy_ok else {},
            'stats':stats(),'services':{'web':True,'db':True,'site':site_ready() if ADMIN else None},'ports':{'staff':9232,'site':9233,'http':80,'https':443,'site_ip':8443}}

@router.get('/api/infrastructure')
def read_infrastructure(db:Session=Depends(db_session),u=Depends(require('settings'))):
    return status(db)

@router.post('/api/infrastructure/detect-ip')
def detect_ip(u=Depends(require('settings'))):
    if not ADMIN:raise HTTPException(409,'Доступно в профиле VPS')
    try:
        with OPENER.open('https://api.ipify.org',timeout=5) as res:
            ip=public_ip(res.read(64).decode('ascii'))
    except (OSError,ValueError,HTTPException) as e:
        raise HTTPException(502,'Не удалось определить IP. Введите адрес из панели VPS.') from e
    return {'ip':ip}

@router.post('/api/infrastructure/check')
def check(body:Routes,u=Depends(require('settings'))):
    b=normalize(body)
    return {'settings':b.model_dump(),'dns':check_dns(b),'urls':addresses(b)}

@router.put('/api/infrastructure')
def apply(body:Routes,db:Session=Depends(db_session),u=Depends(require('settings'))):
    b=normalize(body)
    if not ADMIN:raise HTTPException(409,'Для управления доменами запустите профиль VPS')
    if (b.site_domain or b.staff_domain) and not b.ip:
        raise HTTPException(422,'Для проверки домена введите публичный IPv4 сервера или нажмите «Определить IP».')
    dns=check_dns(b)
    if any(not r['addresses'] or r['matches'] is False for r in dns):
        raise HTTPException(422,'DNS ещё не указывает на этот сервер. Проверьте A/AAAA записи.')
    with LOCK:
        o=lock_org(db)
        previous=proxy('GET','/config/')
        old=stored(db)
        w=website_settings(db)
        new_site=addresses(b)['site']
        if new_site:w.public_url=new_site
        elif w.public_url==addresses(old)['site']:w.public_url=''
        proxy('POST','/load',caddyfile(b).encode(),'text/caddyfile')
        try:
            o.intake_policy={**(o.intake_policy or {}),'_infrastructure':b.model_dump(),'_website':w.model_dump()}
            event(db,u,'infrastructure.routes','organization',o.id,{'site':new_site,'staff':addresses(b)['staff']})
            db.commit()
        except Exception:
            db.rollback()
            proxy('POST','/load',previous)
            raise
    return status(db)
