"""Safe API diagnostics: no request bodies, passwords, filenames or tokens."""
from contextvars import ContextVar
import logging
from pathlib import Path
import secrets
import time
import traceback
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler, http_exception_handler
from starlette.exceptions import HTTPException
from fastapi.responses import JSONResponse

request_id=ContextVar('sc_request_id',default='startup')
logger=logging.getLogger('uvicorn.error')
SETUP_ROUTES={'/api/setup','/api/setup/status','/api/setup/seed/inspect','/api/setup/seed/restore'}
SETUP_FIELDS={'login','password','restore','seed_token','completed_status','timezone','wage_trigger','wage_default_percent','file','config'}

def log_event(event,**fields):
    logger.info('SC %s request_id=%s %s',event,request_id.get(),
                ' '.join(f'{key}={value}' for key,value in fields.items()))

def route_label(request):
    route=getattr(request.scope.get('route'),'path',None)
    return route or (request.url.path if request.url.path in SETUP_ROUTES else '/api/<unresolved>')

def install_diagnostics(app):
    @app.exception_handler(HTTPException)
    async def http_error(request,exc):
        if request.url.path.startswith('/api/'):
            frames=traceback.extract_tb(exc.__traceback__)
            source=frames[-1] if frames else None
            log_event('http_error',route=route_label(request),status=exc.status_code,
                      source=f'{Path(source.filename).name}:{source.lineno}:{source.name}' if source else '-')
        return await http_exception_handler(request,exc)

    @app.exception_handler(RequestValidationError)
    async def validation(request,exc):
        errors=exc.errors()
        fields=sorted({str(e['loc'][-1]) for e in errors if e.get('loc') and e['loc'][-1] in SETUP_FIELDS})
        log_event('validation_failed',route=route_label(request),fields=','.join(fields) or '-',count=len(errors))
        if request.url.path in SETUP_ROUTES:
            return JSONResponse({'detail':'Проверьте поля: '+(', '.join(fields) or 'параметры установки')},422)
        return await request_validation_exception_handler(request,exc)

    @app.middleware('http')
    async def diagnostics(request,call_next):
        # Assign an ID even on non-API requests so the origin middleware always has one.
        rid=secrets.token_hex(8)
        request.state.request_id=rid
        if not request.url.path.startswith('/api/'):
            return await call_next(request)
        marker=request_id.set(rid)
        started=time.monotonic()
        try:
            try:
                response=await call_next(request)
            except Exception as exc:
                frames=traceback.extract_tb(exc.__traceback__)
                trace=' > '.join(f'{Path(f.filename).name}:{f.lineno}:{f.name}' for f in frames[-12:])
                logger.error('SC unexpected_error request_id=%s route=%s type=%s trace=%s',
                             rid,route_label(request),type(exc).__name__,trace)
                response=JSONResponse({'detail':'Внутренняя ошибка сервера'},500)
            response.headers['X-Request-ID']=rid
            if response.status_code>=400 or request.url.path in SETUP_ROUTES:
                logger.log(logging.WARNING if response.status_code>=400 else logging.INFO,
                           'SC request request_id=%s method=%s route=%s status=%s duration_ms=%d',
                           rid,request.method,route_label(request),response.status_code,
                           int((time.monotonic()-started)*1000))
            return response
        finally:
            request_id.reset(marker)
