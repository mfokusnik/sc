"""Read-only local package adapters. Only data, never execute upstream drivers/code."""
import json
import re
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
import xml.etree.ElementTree as ET
from urllib.parse import urlsplit
from .device_matching import norm, query_keys, descriptive_matches
from .device_techapi import tech_rows, FILENAME, SOURCE

FOOMATIC=Path('/usr/share/foomatic/db/source/printer')
ANDROID=Path('/opt/sc-device-data/devices.json')
TECH=ANDROID.parent/FILENAME
SOURCES={
    'foomatic':{'name':'OpenPrinting Foomatic','url':'https://github.com/OpenPrinting/foomatic-db','license':'Лицензии пакета Debian: /usr/share/doc/foomatic-db/copyright'},
    'android':{'name':'DeviceFarmer STF Device DB 2.0.2','url':'https://github.com/DeviceFarmer/stf-device-db','license':'CC BY-SA 4.0; DeviceFarmer and contributors, LineageOS Wiki, Wikidata'},
    'techapi':{'name':'Data from TechAPI','url':SOURCE,'license':'CC BY-SA 4.0; /opt/sc-device-data/TECHAPI-LICENSE.md'},
}
def printer_rows(path):
    for file in sorted(path.glob('*.xml')):
        try:root=ET.parse(file).getroot()
        except (ET.ParseError,OSError):continue
        make=(root.findtext('make') or '').strip()
        model=(root.findtext('model') or '').strip()
        if not make or not model or not norm(model):continue
        name=model if model.lower().startswith(make.lower()+' ') else make+' '+model
        specs={'Производитель':make}
        mechanism=root.find('mechanism')
        if mechanism is not None:
            for key,label in [('laser','Лазерная'),('inkjet','Струйная'),('dotmatrix','Матричная'),('thermal','Термопечать')]:
                if mechanism.find(key) is not None:specs['Технология печати']=label;break
            x,y=mechanism.findtext('resolution/dpi/x'),mechanism.findtext('resolution/dpi/y')
            if x and y and x.isdigit() and y.isdigit():specs['Разрешение из каталога']=x+' × '+y+' dpi'
            if mechanism.find('color') is not None:specs['Цветная печать']='Да'
        driver=(root.findtext('driver') or '').strip()
        if driver:specs['Драйвер OpenPrinting']=driver
        langs=root.find('lang')
        if langs is not None and len(langs):specs['Языки печати']=', '.join(x.tag for x in langs)[:300]
        url=(root.findtext('url') or '').strip()
        try:
            parsed=urlsplit(url)
            if parsed.scheme not in ('http','https') or not parsed.hostname or parsed.username or parsed.password:url=''
        except ValueError:url=''
        yield {'manufacturer_url':url,'id':'foomatic:'+file.stem,'category':'printer','name':name,'aliases':[model,file.stem],
               'specs':specs,'consumables':[],'source':SOURCES['foomatic']['name'],'source_url':SOURCES['foomatic']['url'],'license':SOURCES['foomatic']['license']}

def android_rows(path):
    raw=json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(raw,dict) or not isinstance(raw.get('models'),dict):raise ValueError('Unexpected STF database format')
    # Model codes and codenames are identifiers, not serial numbers. Keep different
    # variants separate; combine only identical names AND identical known specs.
    groups={}
    for section in ('models','codenames'):
        for code,e in raw.get(section,{}).items():
            if not isinstance(e,dict) or e.get('a'):continue # upstream ambiguous identifier
            brand=str(e.get('b') or '').strip()
            market=str(e.get('m') or '').strip()
            if not brand or not market or not norm(code):continue
            name=market if market.lower().startswith(brand.lower()+' ') else brand+' '+market
            specs={'Производитель':brand}
            cpu=e.get('c') or {};mem=e.get('y') or {}
            if cpu.get('name'):specs['Процессор']=str(cpu['name'])
            if cpu.get('cores'):specs['Ядра']=str(cpu['cores'])
            if cpu.get('freq'):specs['Частота']=str(cpu['freq'])+' ГГц'
            if mem.get('ram'):specs['ОЗУ']=str(mem['ram'])+' МБ'
            if mem.get('rom'):specs['Накопитель']=str(mem['rom'])+' ГБ'
            if e.get('d'):specs['Дата выпуска']=str(e['d'])
            key=(norm(name),tuple(sorted(specs.items())))
            if key not in groups:groups[key]={'id':'android:'+section+':'+code,'category':'phone','name':name,'aliases':[market], 'specs':specs,'consumables':[],'source':SOURCES['android']['name'],'source_url':SOURCES['android']['url'],'license':SOURCES['android']['license']}
            aliases=groups[key]['aliases']
            if code not in aliases:aliases.append(code)
            # Some STF identifiers include the manufacturer (infinix-x6860).
            # A bare factory code is useful, but never strip arbitrary words.
            short=re.sub(r'^'+re.escape(brand)+r'[\s_-]+','',code,flags=re.I)
            if short!=code and re.fullmatch(r'[a-z]{1,8}[-_]?\d[a-z0-9_-]{1,20}',short,re.I) and short not in aliases:aliases.append(short)
    yield from groups.values()

class Catalog:
    def __init__(self,printer_path,android_path,tech_path=None):
        self.rows=[];self.exact=defaultdict(list);self.sources=[]
        readers=[('foomatic',printer_path,printer_rows),('android',android_path,android_rows)]
        if tech_path is not None:readers.append(('techapi',tech_path,tech_rows))
        for key,path,reader in readers:
            try:rows=list(reader(path))
            except (OSError,ValueError,TypeError,AttributeError):rows=[]
            detailed=sum(any(k not in ('Производитель','Дата выпуска') for k in row['specs']) for row in rows)
            self.sources.append({'key':key,**SOURCES[key],'count':len(rows),'technical_count':detailed,'available':bool(rows)})
            for row in rows:
                if key=='techapi' and row['category'] in ('phone','tablet'):
                    # Add the marketing name only when an explicit factory code and brand agree.
                    # Do not transfer specs or collapse different regional variants.
                    brand=norm(row['specs'].get('Производитель'))
                    for code in row.get('identifiers',[]):
                        for identity_row in self.exact.get(norm(code),()):
                            if not identity_row['id'].startswith('android:') or norm(identity_row['specs'].get('Производитель'))!=brand:continue
                            for alias in (identity_row['name'],identity_row['aliases'][0]):
                                if norm(alias)!=norm(row['name']) and alias not in row['aliases']:
                                    row['aliases'].append(alias);row['family_aliases'].append(alias)
                tokens={norm(x) for x in [row['name'],*row['aliases']] if norm(x)}
                self.rows.append((row,tokens))
                for token in tokens:self.exact[token].append(row)
    @staticmethod
    def matches_category(row,category):
        # STF is a mobile-device database (including tablets/wearables); it does not
        # certify the category. Never auto-change the order's category.
        return row['category']==category or row['id'].startswith('android:') and row['category']=='phone' and category=='tablet'
    def find(self,category,q,exact=False,limit=8):
        tokens=query_keys(q)
        if not tokens or max(map(len,tokens))<2:return []
        matched={row['id']:{**row,'match_kind':kind} for row,kind in descriptive_matches(q,self.exact,lambda r:self.matches_category(r,category))}
        if not exact and not matched:
            for row,keys in self.rows:
                if self.matches_category(row,category) and any(t in k for t in tokens for k in keys):matched.setdefault(row['id'],row)
                if len(matched)>=limit:break
        def rank(row):
            detailed=sum(k not in ('Производитель','Дата выпуска','Год выпуска') for k in row['specs'])
            return (-int(row.get('match_kind')=='exact'),-int(detailed>0),-int(row.get('upstream_verified',False)),-detailed,row['id'])
        for row in matched.values():
            if row.get('match_kind')=='exact' and tokens.intersection(norm(x) for x in row.get('family_aliases',[])):
                row['match_kind']='possible'
        # Put informative candidates first, without silently selecting a variant.
        return sorted(matched.values(),key=lambda row:(-int(bool(row.get('upstream_verified'))),*rank(row)))[:limit]

@lru_cache(maxsize=1)
def catalog():
    return Catalog(FOOMATIC,ANDROID,TECH)
