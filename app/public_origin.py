"""Explicit external origin for reverse proxies; never trust forwarded headers."""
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
    explicit=os.getenv('SC_PUBLIC_ORIGIN','').strip()
    if explicit:
        result=normalize_origin(explicit)
        if result is None:raise ValueError('SC_PUBLIC_ORIGIN must be an HTTP(S) origin without a path')
        return result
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
    # Browser-controlled Fetch Metadata must attest same-origin; explicit or
    # discovered public origin remains authoritative when configured.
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
    # If the proxy kept the exact public Host but terminated TLS, an HTTP
    # base URL is expected. Do not trust arbitrary X-Forwarded-* headers.
    if base=='http://'+urlsplit(value).netloc:return fetch_site in (None,'same-origin')
    return fetch_site=='same-origin'

def public_origin(request):
    return configured_origin() or str(request.base_url).rstrip('/')
