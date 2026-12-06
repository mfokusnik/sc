"""Public app metadata only; no customer or session data in PWA assets."""
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import FileResponse, JSONResponse, Response
from PIL import Image, ImageDraw
from sqlalchemy.orm import Session
from .db import db_session
from .domain import org
from .security import sha
from .brand_assets import display_name

router=APIRouter()
STATIC=Path(__file__).parent/'static'

@router.get('/mobile.webmanifest',include_in_schema=False)
def mobile_manifest(db:Session=Depends(db_session)):
    o=org(db);name=display_name(o)
    version='?v='+sha(o.brand_icon) if o.brand_icon else ''
    return JSONResponse({
        'id':'/mobile','name':name+' — SC Mobile','short_name':name[:24],
        'description':'Рабочее пространство сотрудника сервисного центра',
        'lang':'ru','start_url':'/mobile','scope':'/mobile','display':'standalone',
        'theme_color':'#5359b8','background_color':'#f7f8fa',
        'icons':[{'src':f'/mobile-icon/{size}.png'+version,'sizes':f'{size}x{size}','type':'image/png','purpose':'any maskable'} for size in (192,512)]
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
def mobile_icon(size:int,db:Session=Depends(db_session)):
    if size not in (192,512):raise HTTPException(404,'Размер значка не поддерживается')
    data=org(db).brand_icon
    return Response(custom_icon(size,data) if data else icon_png(size),media_type='image/png')

@lru_cache(maxsize=8)
def custom_icon(size,data):
    # Keep uploaded marks inside the maskable safe area; use the corner color
    # of the logo when opaque, otherwise a neutral background.
    with Image.open(BytesIO(data)) as source:
        source=source.convert('RGBA')
        center=source.getpixel((source.width//2,source.height//2))
        bg='#282d36' if center[3]<255 else center[:3]
        # The approved icon has transparent rounded corners. A dark canvas
        # preserves the monogram, while uploaded artwork remains unchanged.
        if source.getpixel((0,0))[3]<255:bg='#282d36'
        source.thumbnail((round(size*.70),round(size*.70)),Image.Resampling.LANCZOS)
        image=Image.new('RGB',(size,size),bg)
        image.paste(source,((size-source.width)//2,(size-source.height)//2),source)
        out=BytesIO();image.save(out,format='PNG');return out.getvalue()

@router.get('/mobile-sw.js',include_in_schema=False)
def mobile_worker():
    return FileResponse(STATIC/'mobile-sw.js',media_type='text/javascript')
