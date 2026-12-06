"""Bounded, exact order identity recognition; no LLM or external service."""
import re
from sqlalchemy import select, or_, func
from .models import Order
from .security import can
from .domain import order_number
from .personal_notes import resolve_ref

# Skip URLs, dates/phone-like punctuation, and purely alphabetic words.
TOKEN=re.compile(r'(?<![\w./:+-])#?[\w-]{3,64}(?![\w/:+-]|\.\w)',re.UNICODE)
NOISE=re.compile(r'https?://\S+|www\.\S+|(?<!\w)(?:\+?\d[\s()-]*){10,15}(?!\w)|\b\d{1,4}[./-]\d{1,2}[./-]\d{1,4}\b',re.IGNORECASE)
def candidates(text):
    seen=set()
    for match in TOKEN.finditer(NOISE.sub(' ',text[:12000])):
        token=match.group().lstrip('#')
        if not any(c.isdigit() for c in token) or not token.strip('-'):continue
        if token.isdigit() and not re.fullmatch(r'[0-9]{3,9}',token):continue
        if not any(c.isalpha() for c in token) and not token.isdigit():continue
        if token.casefold() in seen:continue
        seen.add(token.casefold());yield token
        if len(seen)>=8:return

def detect(db,sender,recipient,text):
    if not can(sender,'orders') or not can(recipient,'orders'):return []
    groups=[]
    for token in candidates(text):
        lower=token.lower()
        serial=func.lower(Order.attributes['serial_number'].as_string())
        legacy=func.lower(Order.attributes['legacy_number'].as_string())
        conditions=[serial==lower,legacy==lower]
        if re.fullmatch(r'[0-9]{3,9}',token):
            n=int(token)
            if n:conditions.extend([Order.id==n,Order.sequence==n,legacy==str(n)])
        elif re.fullmatch(r'[A-Za-z0-9]+-[0-9]{1,9}',token):
            prefix,num=token.rsplit('-',1)
            conditions.append((func.lower(Order.series)==prefix.lower()) & (Order.sequence==int(num)))
        rows=list(db.scalars(select(Order).where(or_(*conditions)).order_by(Order.id.desc()).limit(6)))
        if rows:groups.append({'token':token,'ids':[o.id for o in rows[:5]],'more':len(rows)>5})
    return groups

def visible_matches(db,user,groups,refs=()):
    attached={(r['kind'],r['id']) for r in refs}
    result=[]
    for group in groups or []:
        matches=[]
        for oid in group['ids']:
            if ('order',oid) in attached:continue
            ref=resolve_ref(db,user,'order',oid)
            if not ref:continue
            o=db.get(Order,oid)
            token=group['token'].casefold()
            attrs=o.attributes or {}
            reasons=[]
            if str(attrs.get('serial_number','')).casefold()==token:reasons.append('серийный номер')
            if str(attrs.get('legacy_number','')).casefold()==token or (re.fullmatch(r'[0-9]{3,9}',token) and str(attrs.get('legacy_number',''))==str(int(token))):reasons.append('старый номер заявки')
            if order_number(o).casefold()==token or re.fullmatch(r'[0-9]{3,9}',token) and int(token) in (o.id,o.sequence):reasons.append('номер заявки')
            matches.append({**ref,'reason':', '.join(reasons) or 'точное совпадение при отправке'})
        if matches:result.append({'token':group['token'],'matches':matches,'more':group['more'],'ambiguous':len(group['ids'])>1 or group['more']})
    return result
