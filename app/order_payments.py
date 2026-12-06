"""Customer payment ledger. Full-payment flags remain the existing wage/estimate gate."""
from typing import Literal
from fastapi import HTTPException
from pydantic import Field, model_validator
from sqlalchemy import select,func
from .models import Order,OrderPayment,User,now
from .schemas import Version

class PaymentEntryIn(Version):
    kind:Literal['receipt','refund','correction']='receipt'
    amount:int=Field(gt=0,le=10000000000)
    method:Literal['cash','card','transfer','unspecified']='unspecified'
    note:str=Field(default='',max_length=1000)
    @model_validator(mode='after')
    def reason(self):
        if self.kind!='receipt' and not self.note.strip():raise ValueError('Укажите причину')
        return self

def historical_unknown(o):
    return (o.attributes.get('legacy_payment_state')=='paid' and o.paid_at is None) or (o.paid_at is not None and o.paid_total is None)

def ledger_totals(db,ids):
    if not ids:return {}
    return dict(db.execute(select(OrderPayment.order_id,func.sum(OrderPayment.amount)).where(OrderPayment.order_id.in_(ids)).group_by(OrderPayment.order_id)).all())

def received(db,o,totals=None):
    values=ledger_totals(db,[o.id]) if totals is None else totals
    return int(values.get(o.id,o.paid_total or 0))

def summary(db,o,total,has_estimate,totals=None):
    unknown=historical_unknown(o)
    amount=None if unknown else received(db,o,totals)
    return {'received':amount,'remaining':max(0,total-amount) if has_estimate and amount is not None else None,'overpayment':max(0,amount-total) if has_estimate and amount is not None else None,'historical':unknown}

def ensure_ledger(db,o):
    # Dated old full payments are represented exactly once, with their original date.
    if o.paid_at and o.paid_total and not db.scalar(select(OrderPayment.id).where(OrderPayment.order_id==o.id).limit(1)):
        db.add(OrderPayment(order_id=o.id,actor_id=o.paid_by,amount=o.paid_total,kind='receipt',method='unspecified',note='',created_at=o.paid_at))
        db.flush()

def append(db,o,u,amount,kind,method='unspecified',note=''):
    ensure_ledger(db,o)
    db.add(OrderPayment(order_id=o.id,actor_id=u.id,amount=amount,kind=kind,method=method,note=note.strip(),created_at=now()))

def history(db,o):
    rows=db.execute(select(OrderPayment,User.name).outerjoin(User,User.id==OrderPayment.actor_id).where(OrderPayment.order_id==o.id).order_by(OrderPayment.id.desc())).all()
    if not rows and o.paid_at and o.paid_total:
        actor=db.get(User,o.paid_by) if o.paid_by else None
        return [{'id':None,'amount':o.paid_total,'kind':'receipt','method':'unspecified','note':'','created_at':o.paid_at,'actor':actor.name if actor else None}]
    return [{'id':p.id,'amount':p.amount,'kind':p.kind,'method':p.method,'note':p.note,'created_at':p.created_at,'actor':name} for p,name in rows]

def cash_events(db,lo,hi,filters=()):
    """Yield order, operation timestamp, signed amount, kind, without double count."""
    for p,o in db.execute(select(OrderPayment,Order).join(Order,Order.id==OrderPayment.order_id).where(OrderPayment.created_at>=lo,OrderPayment.created_at<hi,*filters)):
        yield o,p.created_at,p.amount,p.kind
    has_entries=select(OrderPayment.id).where(OrderPayment.order_id==Order.id).exists()
    for o in db.scalars(select(Order).where(Order.paid_at>=lo,Order.paid_at<hi,Order.paid_total.is_not(None),~has_entries,*filters)):
        yield o,o.paid_at,o.paid_total,'receipt'
