"""Import factual, upstream-marked verified TechAPI records at image build time.

No upstream executable code, pictures, prices or raw descriptions are bundled.
Derived catalog data: Data from TechAPI (CC BY-SA 4.0); see TECHAPI-LICENSE.md.
The upstream verification flag is not a guarantee of parts compatibility.
"""
import gzip
import json
import math
from pathlib import Path
import re
import tarfile
from urllib.parse import urlsplit

REVISION='cbaa97f431417e44a9146547d8689aad1ab52455'
SOURCE='https://github.com/GetTechAPI/TechAPI'
ARCHIVE='https://codeload.github.com/GetTechAPI/TechAPI/tar.gz/'+REVISION
CATEGORIES={'smartphone':'phone','tablet':'tablet','laptop':'laptop','monitor':'monitor'}
FILENAME='tech-specs.jsonl.gz'

def text(v,limit=180):
    return ' '.join(v.split())[:limit] if isinstance(v,str) else ''

def number(v,low,high):
    return v if type(v) in (int,float) and math.isfinite(v) and low<=v<=high else None

def safe_url(v):
    try:
        p=urlsplit(v)
        return isinstance(v,str) and len(v)<=500 and p.scheme in ('https','http') and p.hostname and not p.username and not p.password
    except (ValueError,TypeError,AttributeError):return False

def identity(v):
    return ''.join(c for c in v.casefold() if c.isalnum())

def unique(values):
    return list(dict.fromkeys(x for x in values if x))

def platform_label(value):
    value=text(value)
    if not value:return ''
    value=value.replace('_',' ').replace('-',' ')
    value=re.sub(r'(?i)\b(kirin|snapdragon|exynos|dimensity|helio|tensor)(\d+[a-z]*)\b',r'\1 \2',value)
    value=re.sub(r'(?i)\b(mt)(\d{3,5})\b',r'\1 \2',value)
    names={'hisilicon':'HiSilicon','honor':'Honor','kirin':'Kirin','mediatek':'MediaTek','qualcomm':'Qualcomm','snapdragon':'Snapdragon','exynos':'Exynos','dimensity':'Dimensity','helio':'Helio','tensor':'Tensor','unisoc':'Unisoc','apple':'Apple','samsung':'Samsung','google':'Google','mt':'MT'}
    return ' '.join(names.get(part.casefold(),part.upper() if re.fullmatch(r'[a-z]{1,3}\d+[a-z]*',part,re.I) else part.title()) for part in value.split())

def normalize_record(category,r):
    if category not in CATEGORIES or not isinstance(r,dict) or r.get('verified') is not True:return None
    slug=text(r.get('slug'));brand=text(r.get('brand'));name=text(r.get('name'))
    sources=r.get('source_urls')
    if not isinstance(sources,list):return None
    sources=unique([v for v in sources if isinstance(v,str) and safe_url(v)])[:6]
    if not sources or not brand or not name or not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,179}',slug):return None
    brand_name={'hp':'HP','lg':'LG','asus':'ASUS','huawei':'Huawei','honor':'Honor','xiaomi':'Xiaomi','apple':'Apple','oppo':'OPPO','infinix':'Infinix','zte':'ZTE','tcl':'TCL','msi':'MSI'}.get(brand,brand.title())
    if not identity(name).startswith(identity(brand_name)):name=brand_name+' '+name
    specs={'Производитель':brand_name}
    def string(label,v):
        v=text(v)
        if v and v.casefold() not in ('unknown','n/a','none','null','-'):specs[label]=v
    def numeric(label,v,low,high,unit):
        v=number(v,low,high)
        if v is not None:specs[label]=f'{v:g} {unit}'.strip()
    string('Процессор',r.get('cpu_name'))
    if 'Процессор' not in specs:
        string('Платформа (SoC)',platform_label(r.get('soc')))
        if category=='laptop' and 'Платформа (SoC)' not in specs:string('Процессор',r.get('cpu'))
    string('Графика',r.get('gpu_name'))
    numeric('ОЗУ',r.get('ram_gb'),0.015,1024,'ГБ')
    storage=r.get('storage_options_gb')
    if isinstance(storage,list):
        vals=sorted(set(v for v in storage if number(v,0.015,16384) is not None))
        if vals:specs['Накопитель (варианты)']=' / '.join(f'{v:g}' for v in vals[:12])+' ГБ'
    numeric('Накопитель',r.get('storage_gb'),0.015,65536,'ГБ')
    display=r.get('display') if isinstance(r.get('display'),dict) else r if category=='monitor' else {}
    numeric('Диагональ',display.get('size_inch'),0.5,150,'дюйма')
    string('Разрешение',display.get('resolution'))
    string('Тип дисплея',display.get('type'))
    numeric('Частота экрана',display.get('refresh_hz'),1,1000,'Гц')
    numeric('Аккумулятор',r.get('battery_mah'),50,100000,'мА·ч')
    numeric('Проводная зарядка',r.get('charging_wired_w'),1,500,'Вт')
    numeric('Беспроводная зарядка',r.get('charging_wireless_w'),1,500,'Вт')
    numeric('Масса',r.get('weight_g'),1,50000,'г')
    string('ОС при выпуске',r.get('os'))
    string('Версия ОС при выпуске',r.get('os_version'))
    string('Защита',r.get('ip_rating'))
    conn=r.get('connectivity')
    if isinstance(conn,dict):
        for key,label in [('usb','USB-разъём'),('bluetooth','Bluetooth'),('wifi','Wi-Fi'),('wlan','Wi-Fi'),('nfc','NFC'),('sim','SIM')]:
            if label not in specs:string(label,conn.get(key))
    features=r.get('features')
    if isinstance(features,dict) and isinstance(features.get('ports'),list):
        string('Разъёмы',', '.join(text(v,40) for v in features['ports'][:12] if isinstance(v,str)))
    cameras=r.get('cameras')
    if isinstance(cameras,list):
        for camera in cameras:
            if isinstance(camera,dict) and camera.get('type') in ('main','selfie'):
                numeric('Основная камера' if camera['type']=='main' else 'Фронтальная камера',camera.get('mp'),0.1,300,'Мп')
    date=text(r.get('release_date'),12)
    if date and re.fullmatch(r'\d{4}(?:-\d{2}){0,2}',date):
        # Most datasets synthesize day/month; the year is the safer display.
        specs['Год выпуска']=date[:4]
    if sum(k not in ('Производитель','Год выпуска') for k in specs)<2:return None
    codes=r.get('model_numbers')
    codes=unique([text(v,80) for v in codes if isinstance(v,str)])[:24] if isinstance(codes,list) else []
    base=text(r.get('base_model_slug'))
    family=[]
    if base and re.fullmatch(r'[a-z0-9][a-z0-9-]{0,179}',base):
        alias=base.replace('-',' ')
        if not identity(alias).startswith(identity(brand_name)):alias=brand_name+' '+alias
        if identity(alias)!=identity(name):family.append(alias)
    return {'id':'techapi:'+category+':'+slug,'category':CATEGORIES[category],'name':name,
            'aliases':unique(codes+family),'identifiers':codes,'family_aliases':family,'specs':specs,'consumables':[],
            'source':'Data from TechAPI','source_url':SOURCE,'source_urls':sources,'license':'CC BY-SA 4.0',
            'upstream_verified':True}

def tech_rows(path):
    with gzip.open(path,'rt',encoding='utf-8') as file:
        for line in file:
            row=json.loads(line)
            if isinstance(row,dict) and row.get('source')=='Data from TechAPI':yield row

class Limited:
    """Bound network input; no archive is extracted to the filesystem."""
    def __init__(self,stream,limit=512*1024*1024):self.stream=stream;self.left=limit
    def read(self,n):
        if self.left<=0:raise ValueError('TechAPI archive exceeds compressed input limit')
        data=self.stream.read(min(n,self.left));self.left-=len(data);return data

def build_snapshot(stream,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    counts={k:0 for k in CATEGORIES};honor=False;license_text=None
    seen=set()
    with (out/FILENAME).open('wb') as raw, gzip.GzipFile(fileobj=raw,mode='wb',mtime=0) as dest, tarfile.open(fileobj=Limited(stream),mode='r|gz') as tar:
        for i,member in enumerate(tar):
            if i>600000:raise ValueError('TechAPI archive member limit exceeded')
            parts=member.name.split('/')
            if not member.isfile() or len(parts)<3 or parts[1]!='data' or member.size>65536:continue
            if parts[2]=='LICENSE.md':
                license_text=tar.extractfile(member).read().decode('utf-8')
                continue
            category=parts[2]
            if category not in CATEGORIES or not parts[-1].endswith('.json'):continue
            row=normalize_record(category,json.load(tar.extractfile(member)))
            if not row or row['id'] in seen:continue
            seen.add(row['id']);counts[category]+=1
            if 'NEM-L21' in row['identifiers'] and row['specs'].get('Аккумулятор')=='3000 мА·ч':honor=True
            dest.write((json.dumps(row,ensure_ascii=False,separators=(',',':'))+'\n').encode('utf-8'))
    if not license_text or 'CC BY-SA 4.0' not in license_text or not honor or counts['smartphone']<1000:
        raise ValueError('TechAPI source failed coverage/licensing sanity checks')
    (out/'TECHAPI-LICENSE.md').write_text(license_text+'\n\nSC snapshot: '+REVISION+'\nDerived factual fields; filtered and translated by SC, CC BY-SA 4.0.\n',encoding='utf-8')
    print('TechAPI local snapshot:',counts)

if __name__=='__main__':
    import sys
    from urllib.request import Request,urlopen
    with urlopen(Request(ARCHIVE,headers={'User-Agent':'SC-catalog-build/1.0'}),timeout=90) as stream:
        build_snapshot(stream,sys.argv[1])
