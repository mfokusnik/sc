"""Derive public links from the current request; detect Codespaces origins automatically."""
import os
import re
from urllib.parse import urlsplit

def normalize_origin(value):
    if not value or any(c.isspace() or ord(c)<32 for c in value):
        return None
    try:
        p=urlsplit(value)
        port=p.port
        if p.scheme not in ('http','https') or not p.hostname or p.username is not None or p.password is not None or p.path not in ('','/') or p.query or p.fragment:
            return None
        host=p.hostname.lower()
        if not re.fullmatch(r'[a-z0-9.-]+|[0-9a-f:]+',host):return None
        if ':' in host:host='['+host+']'
        suffix=':'+str(port) if port is not None and port!=(443 if p.scheme=='https' else 80) else ''
        return p.scheme+'://'+host+suffix
    except ValueError:
        return None

def configured_origin():
    name=os.getenv('CODESPACE_NAME','').strip().lower()
    domain=os.getenv('GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN','').strip() or 'app.github.dev'
    port=os.getenv('APP_PORT','9232')
    if (re.fullmatch(r'[a-z0-9-]+',name) and re.fullmatch(r'[a-z0-9-]+(?:\.[a-z0-9-]+)+',domain) and port.isascii() and port.isdigit() and 1<=int(port)<=65535):
        return normalize_origin(f'https://{name}-{port}.{domain}')
    return None

def origin_allowed(origin,base_url,fetch_site=None):
    if fetch_site=='cross-site':return False
    if origin is None:return True
    value=normalize_origin(origin)
    if value is None:return False
    configured=configured_origin()
    if value==normalize_origin(base_url) or value==configured:return True
    # Codespaces HTTPS proxy may rewrite Host/scheme and omit environment vars.
    # Browser-controlled Fetch Metadata must attest same-origin; the only
    # preconfigured public origin is the automatically detected Codespaces URL.
    port=os.getenv('APP_PORT','9232')
    base=normalize_origin(base_url)
    # Codespaces can rewrite the browser Origin to HTTPS localhost while
    # forwarding the request to HTTP localhost. Only accept this exact pair
    # on the configured Codespaces port and with browser same-origin metadata.
    if (configured and re.fullmatch(r'https://[a-z0-9-]+-'+re.escape(port)+r'\.app\.github\.dev',configured)
            and fetch_site=='same-origin' and value=='https://localhost:'+port
            and base=='http://localhost:'+port):
        return True
    if configured is not None:return False
    if not re.fullmatch(r'https://[a-z0-9-]+-'+re.escape(port)+r'\.app\.github\.dev',value):return False
    # A proxy may terminate TLS and forward the request over HTTP. The current
    # request origin helper uses only the proxy-overwritten scheme and Host.
    if base=='http://'+urlsplit(value).netloc:return fetch_site in (None,'same-origin')
    return fetch_site=='same-origin'

def request_origin(request):
    host=(request.headers.get('host') or '').lower()
    for candidate in (request.headers.get('origin'),request.headers.get('referer')):
        if not candidate:continue
        try:
            parsed=urlsplit(candidate)
            value=normalize_origin(f'{parsed.scheme}://{parsed.netloc}')
            same_host=normalize_origin(f'{parsed.scheme}://{host}')
            if value and value==same_host:return value
        except ValueError:
            pass
    forwarded_scheme=(request.headers.get('x-forwarded-proto') or '').split(',',1)[0].strip().lower()
    scheme=forwarded_scheme if forwarded_scheme in ('http','https') else request.url.scheme
    current=normalize_origin(f'{scheme}://{host}') if host else None
    return current or normalize_origin(str(request.base_url).rstrip('/')) or str(request.base_url).rstrip('/')

def public_origin(request):
    return configured_origin() or request_origin(request)

def request_is_secure(request):
    return public_origin(request).startswith('https://')


CUSTOMER_PORT=9233

def customer_origin(request, override=''):
    """Resolve the public port from the staff address; optional override is saved in SC."""
    explicit=normalize_origin(override)
    if explicit:return explicit
    if os.getenv('SC_PROXY_ADMIN'):return ''
    configured=configured_origin()
    if configured:
        p=urlsplit(configured)
        staff_port=os.getenv('APP_PORT','9232')
        host=re.sub(r'-'+re.escape(staff_port)+r'(?=\.)','-'+str(CUSTOMER_PORT),p.hostname,count=1)
        return 'https://'+host
    p=urlsplit(request_origin(request))
    host=p.hostname or 'localhost'
    # Codespaces can omit injected env variables while still forwarding the external Host.
    if re.fullmatch(r'[a-z0-9-]+-[0-9]+\.app\.github\.dev',host):
        return 'https://'+re.sub(r'-[0-9]+(?=\.app\.github\.dev$)','-9233',host)
    if ':' in host:host='['+host+']'
    return f'{p.scheme}://{host}:{CUSTOMER_PORT}'
