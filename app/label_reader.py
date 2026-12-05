"""On-demand label OCR. No external calls, files retained, or background worker."""
import io
import json
import sys
from importlib.util import find_spec
import os
import re
import shutil
import subprocess
from threading import BoundedSemaphore

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError

from .security import require
from .intake_suggestions import safe_model, usable_serial

router = APIRouter()
MAX_BYTES = 6 * 1024 * 1024
MAX_PIXELS = 12_000_000
MAX_SIDE = 1800
OCR_TIMEOUT = 8
BARCODE_TIMEOUT = 2
_gate = BoundedSemaphore(1)
MODEL = re.compile(r'^\s*(?:model(?:\s*(?:no\.?|number))?|модель)\s*[:#]?\s+(.+?)\s*$', re.I)
SERIAL = re.compile(r'^\s*(?:s\s*/\s*n|serial(?:\s*(?:no\.?|number))?|service\s+tag|серийный\s+номер|imei(?:\s*[12])?)\s*[:#]?\s+(.+?)\s*$', re.I)
# Accept only labelled candidates. Multiple distinct values remain choices.
def extract_candidates(text):
    result = {'models': [], 'serials': []}
    for line in text.splitlines()[:100]:
        line = line.strip().replace('：', ':')
        # Normalise adjacent colon for labels like Model:M404.
        line = re.sub(r':\s*', ': ', line, count=1)
        for pattern, key in ((MODEL, 'models'), (SERIAL, 'serials')):
            match = pattern.fullmatch(line)
            if not match:
                continue
            value = match.group(1).strip(' :')
            if key == 'models':
                valid = len(value) <= 80 and safe_model(value) and re.fullmatch(r'[\w .()/+-]+', value) and not re.search(r'\b(?:serial|imei|service tag|s/n)\b', value, re.I)
            else:
                valid = len(value) <= 64 and re.fullmatch(r'[A-Za-z0-9._/-]+', value) and usable_serial(value)
            if valid and value.casefold() not in {v.casefold() for v in result[key]} and len(result[key]) < 5:
                result[key].append(value)
    return result

def prepare_image(data):
    try:
        with Image.open(io.BytesIO(data)) as im:
            if im.format not in ('JPEG','PNG','WEBP') or im.width * im.height > MAX_PIXELS:
                raise ValueError()
            im = ImageOps.exif_transpose(im)
            im.thumbnail((MAX_SIDE, MAX_SIDE))
            im = ImageOps.autocontrast(im.convert('L'))
            out = io.BytesIO()
            im.save(out, format='PNG')
            return out.getvalue()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError, SyntaxError):
        raise HTTPException(422, 'Нужна фотография JPEG, PNG или WebP до 12 мегапикселей') from None

def recognize_text(image):
    binary = shutil.which('tesseract')
    if not binary:
        raise HTTPException(503, 'Локальный OCR не установлен')
    try:
        r = subprocess.run([binary,'stdin','stdout','-l','eng+rus','--psm','6'],
            input=image, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            env={**os.environ,'OMP_THREAD_LIMIT':'1'}, timeout=OCR_TIMEOUT, check=True)
    except subprocess.TimeoutExpired:
        raise HTTPException(503, 'Не удалось быстро прочитать наклейку. Попробуйте крупный снимок') from None
    except (OSError, subprocess.CalledProcessError):
        raise HTTPException(503, 'Локальный OCR недоступен') from None
    return extract_candidates(r.stdout.decode('utf-8', errors='replace')[:12000])

def barcode_candidates(values):
    result=[]
    for item in values[:30]:
        if not isinstance(item,dict):continue
        value=item.get('value')
        fmt=item.get('format')
        if not isinstance(value,str) or not isinstance(fmt,str):continue
        # Only simple identifiers. Never open a URL, execute a payload, or
        # mistake a retail product identifier for a unique device serial.
        if not re.fullmatch(r'[A-Za-z0-9._/-]{5,64}',value) or not usable_serial(value):continue
        format_key=re.sub(r'[^A-Z0-9]','',fmt.upper())
        if format_key.startswith(('EAN','UPC','ISBN','ITF','GS1')):continue
        if value.casefold() in {r['value'].casefold() for r in result}:continue
        result.append({'value':value,'format':fmt[:40]})
        if len(result)>=5:break
    return result

def recognize_codes(image):
    if find_spec('zxingcpp') is None:return []
    try:
        process=subprocess.run([sys.executable,'-m','app.barcode_reader'],
            input=image,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
            timeout=BARCODE_TIMEOUT,check=True)
        values=json.loads(process.stdout)
        return barcode_candidates(values) if isinstance(values,list) else []
    except (OSError,subprocess.SubprocessError,ValueError):
        return []

def recognize(image):
    codes=recognize_codes(image)
    warning=None
    try:
        result=recognize_text(image)
    except HTTPException:
        if not codes:raise
        result={'models':[],'serials':[]}
        warning='Текст наклейки не прочитан. Проверьте назначение найденных кодов.'
    return {**result,'codes':codes,'warning':warning}

@router.get('/api/intake/label-reader')
def label_reader_available(u=Depends(require('intake'))):
    return {'available': bool(shutil.which('tesseract'))}

@router.post('/api/intake/label-reader')
def label_reader(file:UploadFile=File(...),u=Depends(require('intake'))):
    if not _gate.acquire(blocking=False):
        raise HTTPException(429, 'Распознавание занято. Повторите попытку')
    try:
        data = file.file.read(MAX_BYTES+1)
        if len(data)>MAX_BYTES:
            raise HTTPException(413,'Максимум 6 МБ')
        return recognize(prepare_image(data))
    finally:
        _gate.release()
