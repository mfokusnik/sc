"""Optional small hashed character TF-IDF centroid classifier.

Standard library only. No raw training examples in the model, no pickle,
no automatic training, no network. Disabled unless an accepted local model
is explicitly configured.
"""
import argparse
import csv
import hashlib
import json
import math
import os
import re
from collections import Counter,defaultdict
from functools import lru_cache
from pathlib import Path
from tempfile import NamedTemporaryFile

CLASSES=('pc','laptop','phone','tablet','printer','cartridge')
SIZE=4096
MAX_FILE=2_000_000
MIN_SCORE=0.45
MIN_MARGIN=0.12

def clean(value):
    return ' '.join(value.lower().replace('ё','е').split())

def features(value):
    text=' '+clean(value)[:160]+' '
    counts=Counter()
    for n in (3,4,5):
        for i in range(len(text)-n+1):
            gram=text[i:i+n]
            h=hashlib.blake2s(gram.encode(),digest_size=4).digest()
            counts[int.from_bytes(h,'little')%SIZE]+=1
    return counts

def unit(values):
    length=math.sqrt(sum(v*v for v in values.values()))
    return {k:v/length for k,v in values.items()} if length else {}

def vector(text,idf):
    return unit({i:(1+math.log(n))*idf[i] for i,n in features(text).items() if idf[i]})

def fit(rows):
    df=Counter()
    for text,_ in rows:df.update(features(text).keys())
    idf=[round(math.log((1+len(rows))/(1+df[i]))+1,6) if df[i]>=2 else 0.0 for i in range(SIZE)]
    sums=defaultdict(Counter)
    counts=Counter()
    for text,category in rows:
        sums[category].update(vector(text,idf))
        counts[category]+=1
    centroids={c:[round(v.get(i,0.0),7) for i in range(SIZE)] for c,s in sums.items() if counts[c]>=5 for v in [unit(s)]}
    return {'version':1,'idf':idf,'centroids':centroids}

def predict(model,text):
    query=vector(text,model['idf'])
    if len(query)<4:return None
    scores=sorted(((sum(v*weights[i] for i,v in query.items()),c) for c,weights in model['centroids'].items()),reverse=True)
    if len(scores)<2:return None
    score,category=scores[0]
    if score<MIN_SCORE or score-scores[1][0]<MIN_MARGIN:return None
    return category

def evaluate(model,rows):
    predicted=correct=0
    per=defaultdict(lambda:[0,0])
    for text,category in rows:
        guess=predict(model,text)
        if guess:
            predicted+=1
            correct+=guess==category
            per[guess][0]+=1
            per[guess][1]+=guess==category
    return {'test':len(rows),'predicted':predicted,'correct':correct,
            'precision':correct/predicted if predicted else 0,
            'coverage':predicted/len(rows) if rows else 0,
            'per_class':dict(per)}

def accepted(metrics):
    return (metrics['test']>=40 and metrics['predicted']>=30 and metrics['precision']>=0.95
            and metrics['coverage']>=0.2 and len(metrics['per_class'])>=2
            and all(n>=5 and correct/n>=0.9 for n,correct in metrics['per_class'].values()))

def read_rows(path):
    # Input must already be manually de-identified; hashes are not anonymization.
    # Order rows chronologically, oldest first. Deduplicate entire descriptions,
    # discard conflicts, so a duplicated device cannot leak into the holdout.
    seen={}
    conflicts=set()
    with Path(path).open(encoding='utf-8-sig',newline='') as f:
        for row in csv.DictReader(f):
            text=clean(row['device'])
            category=row['category'].strip()
            if category not in CLASSES or not 3<=len(text)<=160:continue
            if re.search(r'@|\d{7,}|парол|password|imei|серийный номер',text,re.I):continue
            if text in seen and seen[text]!=category:conflicts.add(text)
            seen.setdefault(text,category)
    return [(t,c) for t,c in seen.items() if t not in conflicts]

def train(input_path,output_path):
    rows=read_rows(input_path)
    if len(rows)<160:raise ValueError('Нужно не менее 160 уникальных размеченных описаний')
    cut=int(len(rows)*0.75)
    model=fit(rows[:cut])
    metrics=evaluate(model,rows[cut:])
    print(json.dumps(metrics,ensure_ascii=False))
    if not accepted(metrics):raise ValueError('Модель не прошла порог качества; файл не создан')
    # Keep the actual validated weights, not a new untested refit.
    model['metrics']=metrics
    path=Path(output_path)
    path.parent.mkdir(parents=True,exist_ok=True)
    temporary=None
    try:
        with NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,prefix='.sc-model-',delete=False) as f:
            temporary=Path(f.name)
            json.dump(model,f,separators=(',',':'),allow_nan=False)
        os.replace(temporary,path)
    finally:
        if temporary:temporary.unlink(missing_ok=True)

@lru_cache(maxsize=1)
def load(path):
    try:
        with Path(path).open('rb') as f:
            raw=f.read(MAX_FILE+1)
        if len(raw)>MAX_FILE:return None
        data=json.loads(raw)
        if data['version']!=1 or not accepted(data['metrics']):return None
        if not 2<=len(data['centroids'])<=len(CLASSES) or set(data['centroids'])-set(CLASSES):return None
        arrays=[data['idf'],*data['centroids'].values()]
        if any(not isinstance(a,list) or len(a)!=SIZE or any(type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=30 for v in a) for a in arrays):return None
        return data
    except (OSError,ValueError,TypeError,KeyError,AttributeError,ZeroDivisionError):
        return None

def configured_prediction(text):
    path=os.environ.get('SC_CATEGORY_MODEL','').strip()
    if not path:return None
    model=load(path)
    return predict(model,text) if model else None

def main():
    parser=argparse.ArgumentParser(description='Train and validate a local device category classifier')
    parser.add_argument('csv',help='De-identified CSV: device,category; oldest first')
    parser.add_argument('output',help='JSON model path')
    args=parser.parse_args()
    train(args.csv,args.output)

if __name__=='__main__':
    main()
