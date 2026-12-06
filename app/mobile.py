"""Public app metadata only; no customer or session data in PWA assets."""
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, JSONResponse, Response
from PIL import Image, ImageDraw

router=APIRouter()
STATIC=Path(__file__).parent/'static'

@router.get('/mobile.webmanifest',include_in_schema=False)
def mobile_manifest():
    return JSONResponse({
        'id':'/mobile','name':'SC Mobile — Сервисный центр','short_name':'SC Mobile',
        'description':'Рабочее пространство сотрудника сервисного центра',
        'lang':'ru','start_url':'/mobile','scope':'/mobile','display':'standalone',
        'theme_color':'#5359b8','background_color':'#f7f8fa',
        'icons':[{'src':f'/mobile-icon/{size}.png','sizes':f'{size}x{size}','type':'image/png','purpose':'any maskable'} for size in (192,512)]
    },media_type='application/manifest+json')

@lru_cache(maxsize=2)
def icon_png(size:int):
    # Maskable artwork: all foreground geometry within the safe central circle.
    img=Image.new('RGB',(size,size),'#5359b8');d=ImageDraw.Draw(img)
    def xy(v):return round(v*size/512)
    d.rounded_rectangle(tuple(map(xy,(119,140,393,372))),radius=xy(44),fill='#ffffff')
    d.rounded_rectangle(tuple(map(xy,(141,162,371,350))),radius=xy(26),fill='#5359b8')
    d.line([(xy(177),xy(259)),(xy(236),xy(318)),(xy(335),xy(207))],fill='#ffffff',width=xy(35),joint='curve')
    out=BytesIO();img.save(out,format='PNG');return out.getvalue()

@router.get('/mobile-icon/{size}.png',include_in_schema=False)
def mobile_icon(size:int):
    if size not in (192,512):raise HTTPException(404,'Размер значка не поддерживается')
    return Response(icon_png(size),media_type='image/png')

@router.get('/mobile-sw.js',include_in_schema=False)
def mobile_worker():
    return FileResponse(STATIC/'mobile-sw.js',media_type='text/javascript')
