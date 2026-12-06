"""Internal toner ledger. Grams and kopecks are integers, not floats."""
from datetime import date, datetime, time, timedelta, timezone
from uuid import UUID
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import db_session
from .models import TonerMaterial, TonerNorm, TonerMovement, RefillCost, PriceItem, Order, WageEntry
from .domain import get, event, lines, business_date, org
from .operations import lock_org
from .schemas import Strict
from .security import require

router=APIRouter(prefix='/api/refill-economics')

class MaterialIn(Strict):
    title:str=Field(min_length=1,max_length=200)
    minimum:int=Field(default=0,ge=0,le=100000000)

class ReceiptIn(Strict):
    material_id:int=Field(ge=1)
    grams:int=Field(gt=0,le=100000000)
    cost:int=Field(gt=0,le=10000000000)
    supplier:str=Field(default='',max_length=200)
    note:str=Field(default='',max_length=2000)
    request_key:UUID

class CountIn(Strict):
    material_id:int=Field(ge=1)
    grams:int=Field(ge=0,le=100000000)
    added_cost:int=Field(default=0,ge=0,le=10000000000)
    note:str=Field(min_length=1,max_length=2000)
    request_key:UUID

class NormIn(Strict):
    material_id:int=Field(ge=1)
    grams:int=Field(gt=0,le=1000000)

def material_dict(m):
    return {'id':m.id,'title':m.title,'grams':m.grams,'stock_cost':m.stock_cost,'minimum':m.minimum}

def movement_dict(m):
    return {'id':m.id,'material_id':m.material_id,'order_id':m.order_id,'kind':m.kind,'grams':m.grams,
            'cost':m.cost,'supplier':m.supplier,'note':m.note,'created_at':m.created_at}

def debit(material,grams):
    # Round once for the entire movement and preserve the exact residual value.
    if grams<=0 or grams>material.grams:raise ValueError('Insufficient stock')
    cost=(material.stock_cost*grams+material.grams//2)//material.grams
    material.grams-=grams;material.stock_cost-=cost
    return cost

def is_refill_price(p):
    return p.category=='cartridge' and p.line_kind=='labor' and p.title.casefold().startswith('заправка')

def snapshot_refill(db,actor,order):
    if order.category!='cartridge' or order.attributes.get('legacy_no_accrual'):return
    candidates=[x for x in lines(db,order.id) if x.title.casefold().startswith('заправка') or
                (x.price_item_id and db.get(TonerNorm,x.price_item_id))]
    if not candidates:return
    # A common lock serializes receipts, counts, recipe edits and automatic consumption,
    # including SQLite. The order snapshot is unique, independent of status reversals.
    lock_org(db)
    if db.get(RefillCost,order.id):return
    details=[];total=0;complete=True
    for x in candidates:
        norm=db.get(TonerNorm,x.price_item_id,populate_existing=True) if x.price_item_id else None
        row={'title':x.title,'qty':x.qty,'line_id':x.id,'price_item_id':x.price_item_id}
        if not norm:
            complete=False;details.append({**row,'problem':'missing_norm'});continue
        m=db.get(TonerMaterial,norm.material_id,populate_existing=True)
        grams=norm.grams*x.qty
        if not m or m.grams<grams:
            complete=False;details.append({**row,'material_id':norm.material_id,'grams':grams,'problem':'insufficient_stock'});continue
        cost=debit(m,grams);total+=cost
        db.add(TonerMovement(material_id=m.id,order_id=order.id,actor_id=actor.id,kind='usage',grams=-grams,cost=-cost))
        details.append({**row,'material_id':m.id,'grams':grams,'cost':cost})
    db.add(RefillCost(order_id=order.id,cost=total,complete=complete,details=details))
    event(db,actor,'toner.consumed','toner',order.id,{'complete':complete})

@router.post('/materials',status_code=201)
def create_material(body:MaterialIn,db:Session=Depends(db_session),u=Depends(require('reports'))):
    title=body.title.strip()
    if not title:raise HTTPException(422,'Укажите название тонера')
    lock_org(db)
    m=TonerMaterial(title=title,minimum=body.minimum)
    db.add(m);db.flush();event(db,u,'toner.material','toner',m.id);db.commit()
    return material_dict(m)

@router.post('/receipts',status_code=201)
def receipt(body:ReceiptIn,db:Session=Depends(db_session),u=Depends(require('reports'))):
    lock_org(db)
    old=db.scalar(select(TonerMovement).where(TonerMovement.request_key==str(body.request_key)))
    if old:
        if (old.kind,old.material_id,old.grams,old.cost,old.supplier,old.note)!=('receipt',body.material_id,body.grams,body.cost,body.supplier,body.note):
            raise HTTPException(409,'Ключ уже использован')
        return movement_dict(old)
    m=get(db,TonerMaterial,body.material_id)
    m.grams+=body.grams;m.stock_cost+=body.cost
    e=TonerMovement(material_id=m.id,actor_id=u.id,kind='receipt',grams=body.grams,cost=body.cost,
                    supplier=body.supplier,note=body.note,request_key=str(body.request_key))
    db.add(e);db.flush();event(db,u,'toner.receipt','toner',m.id);db.commit()
    return movement_dict(e)

@router.post('/counts',status_code=201)
def count(body:CountIn,db:Session=Depends(db_session),u=Depends(require('reports'))):
    lock_org(db)
    old=db.scalar(select(TonerMovement).where(TonerMovement.request_key==str(body.request_key)))
    if old:raise HTTPException(409,'Ревизия уже проведена. Обновите остатки.')
    m=get(db,TonerMaterial,body.material_id)
    delta=body.grams-m.grams
    if delta==0 or not body.note.strip():raise HTTPException(422,'Укажите новый остаток и причину')
    if delta>0 and body.added_cost<=0:raise HTTPException(422,'Укажите стоимость добавленного остатка')
    if delta<0 and body.added_cost:raise HTTPException(422,'При уменьшении стоимость рассчитывается автоматически')
    if delta<0:cost=-debit(m,-delta)
    else:cost=body.added_cost;m.grams+=delta;m.stock_cost+=cost
    e=TonerMovement(material_id=m.id,actor_id=u.id,kind='count',grams=delta,cost=cost,
                    note=body.note,request_key=str(body.request_key))
    db.add(e);db.flush();event(db,u,'toner.count','toner',m.id);db.commit()
    return movement_dict(e)

@router.put('/norms/{pid}')
def norm_set(pid:int,body:NormIn,db:Session=Depends(db_session),u=Depends(require('reports'))):
    lock_org(db)
    p=get(db,PriceItem,pid);get(db,TonerMaterial,body.material_id)
    if not is_refill_price(p):raise HTTPException(422,'Выберите работу по заправке из прайса')
    n=db.get(TonerNorm,pid)
    if n:n.material_id=body.material_id;n.grams=body.grams
    else:db.add(TonerNorm(price_item_id=pid,material_id=body.material_id,grams=body.grams))
    event(db,u,'toner.norm','toner',pid);db.commit()
    return {'ok':True}

@router.delete('/norms/{pid}')
def norm_delete(pid:int,db:Session=Depends(db_session),u=Depends(require('reports'))):
    lock_org(db)
    n=db.get(TonerNorm,pid)
    if n:db.delete(n);event(db,u,'toner.norm_removed','toner',pid);db.commit()
    return {'ok':True}

@router.get('')
def overview(start:date|None=None,end:date|None=None,db:Session=Depends(db_session),u=Depends(require('reports'))):
    today=date.fromisoformat(business_date(db));end=end or today;start=start or end-timedelta(days=29)
    if not start<=end<=today or (end-start).days>365:raise HTTPException(422,'Выберите период до 366 дней')
    tz=ZoneInfo(org(db).timezone)
    lo=datetime.combine(start,time.min,tzinfo=tz).astimezone(timezone.utc).replace(tzinfo=None)
    hi=datetime.combine(end+timedelta(days=1),time.min,tzinfo=tz).astimezone(timezone.utc).replace(tzinfo=None)
    materials=list(db.scalars(select(TonerMaterial).order_by(TonerMaterial.title)))
    norms={n.price_item_id:n for n in db.scalars(select(TonerNorm))}
    price_rows=[{'id':p.id,'title':p.title,'model':p.model,
                 'material_id':norms[p.id].material_id if p.id in norms else None,
                 'grams':norms[p.id].grams if p.id in norms else None}
                for p in db.scalars(select(PriceItem).where(PriceItem.category=='cartridge',PriceItem.active==True).order_by(PriceItem.model,PriceItem.id)) if is_refill_price(p)]
    moves=list(db.scalars(select(TonerMovement).where(TonerMovement.created_at>=lo,TonerMovement.created_at<hi).order_by(TonerMovement.id.desc()).limit(100)))
    sums=dict(db.execute(select(TonerMovement.kind,func.sum(TonerMovement.cost)).where(
        TonerMovement.created_at>=lo,TonerMovement.created_at<hi).group_by(TonerMovement.kind)).all())
    paid_ids=select(Order.id).where(Order.category=='cartridge',Order.paid_at>=lo,Order.paid_at<hi)
    wages=dict(db.execute(select(WageEntry.order_id,func.sum(WageEntry.amount)).where(
        WageEntry.order_id.in_(paid_ids),WageEntry.kind.in_(('accrual','reversal'))).group_by(WageEntry.order_id)).all())
    result={'paid_count':0,'revenue':0,'known_toner':0,'accrued':0,'covered_count':0,'covered_revenue':0,
            'covered_toner':0,'covered_wages':0,'contribution':0,'missing_cost_count':0,'missing_wage_count':0}
    by_model={}
    for o,snap in db.execute(select(Order,RefillCost).outerjoin(RefillCost,RefillCost.order_id==Order.id).where(Order.id.in_(paid_ids))):
        result['paid_count']+=1;revenue=o.paid_total or 0
        model=by_model.setdefault(o.device,{'model':o.device,'paid_count':0,'revenue':0,'toner':0,'wages':0,'covered_count':0,'contribution':0,'other_direct':0})
        model['paid_count']+=1;model['revenue']+=revenue
        result['revenue']+=revenue;result['known_toner']+=snap.cost if snap else 0
        result['accrued']+=wages.get(o.id,0)
        if not snap or not snap.complete:result['missing_cost_count']+=1
        if o.id not in wages or wages[o.id]<=0:result['missing_wage_count']+=1
        if snap and snap.complete and wages.get(o.id,0)>0:
            result['covered_count']+=1;result['covered_revenue']+=revenue
            accounted={x['line_id'] for x in snap.details}
            other=sum(x.qty*x.unit_cost for x in lines(db,o.id) if x.id not in accounted)+(o.outsource_cost or 0)
            model['covered_count']+=1;model['toner']+=snap.cost;model['wages']+=wages[o.id];model['other_direct']+=other
            model['contribution']+=revenue-snap.cost-wages[o.id]-other
            result['covered_toner']+=snap.cost;result['covered_wages']+=wages[o.id]
    result['contribution']=result['covered_revenue']-result['covered_toner']-result['covered_wages']
    exceptions=[{'order_id':s.order_id,'details':[d for d in s.details if 'problem' in d]}
                for s in db.scalars(select(RefillCost).where(RefillCost.complete==False).order_by(RefillCost.created_at.desc()).limit(100))]
    return {'start':start,'end':end,'materials':[material_dict(m) for m in materials],'norms':price_rows,
            'movements':[movement_dict(m) for m in moves],'exceptions':exceptions,'purchases':sums.get('receipt',0),
            'used_cost':-sums.get('usage',0),'stock_cost':sum(m.stock_cost for m in materials),
            'models':sorted(by_model.values(),key=lambda r:(-r['revenue'],r['model'])),**result}
