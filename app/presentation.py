from sqlalchemy import select,func
from .models import *
from .domain import *
from .security import can
from . import order_payments as payments

def fields(obj,*names): return {n:getattr(obj,n) for n in names}
def user_dict(u): return fields(u,'id','login','name','roles','active','email')
def client_dict(c): return fields(c,'id','name','phone')
def price_dict(p,user):
    d=fields(p,'id','category','model','aliases','title','price','active','line_kind')
    if can(user,'pricing'):
        from .starter_prices import price_evidence
        d.update(cost=p.cost,wage_mode=p.wage_mode,wage_value=p.wage_value)
        evidence=price_evidence(p)
        if evidence:d['price_evidence']=evidence
    return d
def rule_dict(r): return fields(r,'id','name','category','message','starts','ends','min_total','priority','active','revision','item_id','discount')
def part_dict(p): return fields(p,'id','order_id','title','qty','note','status','payment','estimated','actual','supplier','version','created_at')
def doc_dict(d): return fields(d,'id','order_id','kind','revision','digest','created_at')
def attachment_dict(a): return fields(a,'id','order_id','document_id','kind','digest','mime','created_at')
def line_dict(x,u):
    d=fields(x,'id','price_item_id','title','qty','unit_price','discount','rule_id','rule_revision','warranty_months','line_kind','is_diagnosis'); d['total']=x.qty*x.unit_price-x.discount
    if can(u,'pricing'): d['unit_cost']=x.unit_cost
    return d

def order_dict(db,o,u,full=False,prepared=None):
    d=fields(o,'id','category','device','issue','kit','condition','attributes','status','diagnosis_fee','diagnosis_conditional','diagnosis','internal_note','assignee_id','created_by','created_at','updated_at','version','paid_at','paid_by','paid_total','issued_on','return_order_id','warranty_decision','outsource_vendor','outsource_note','outsource_cost','outsource_paid_at')
    if prepared is not None and 'legacy_raw' in o.attributes:
        d['attributes']={k:v for k,v in o.attributes.items() if k!='legacy_raw'}
    from .intake_config import location_label
    storage_label=location_label(db,o.storage_key) if prepared is None else (prepared['locations'].get(o.storage_key,o.storage_key) if o.storage_key else '')
    d.update(storage_key=o.storage_key,storage_label=storage_label,intake_details=o.intake_details,diagnosis_price_id=o.diagnosis_price_id,diagnosis_title=o.diagnosis_title)
    from .status_settings import order_variant
    d['status_variant']=order_variant(db,o,prepared['variants'] if prepared is not None else None)
    saved_type=o.attributes.get('_equipment_type') or {}
    if saved_type:
        policy=prepared['policy'] if prepared is not None else org(db).intake_policy
        current_type=next((x for x in policy.get(o.category,{}).get('equipment_types',[]) if x['key']==saved_type.get('key')),None)
        d['equipment_type']={'key':saved_type['key'],'label':current_type['label'] if current_type else saved_type['label']}
    else:d['equipment_type']=None
    d.update(number=order_number(o),archived=o.archived,callback_on=o.callback_on,ready_since=o.ready_since)
    if prepared is None:
        c=get(db,Client,o.client_id);ll=lines(db,o.id)
        assignee=db.get(User,o.assignee_id) if o.assignee_id else None
    else:
        c=prepared['clients'][o.client_id];ll=prepared['lines'].get(o.id,[]);assignee=prepared['users'].get(o.assignee_id)
    d['client']=client_dict(c);d['total']=total_for(ll)
    d['discussion_unread']=(prepared['discussion_unread'].get(o.id,0) if prepared is not None else db.scalar(select(func.count()).select_from(StaffNotification).where(StaffNotification.order_id==o.id,StaffNotification.recipient_id==u.id,StaffNotification.comment_id.is_not(None),StaffNotification.read_at.is_(None)))) or 0
    d['has_estimate']=bool(ll)
    d['payment']=payments.summary(db,o,d['total'],bool(ll),prepared['payments'] if prepared is not None else None)
    d['assignee_name']=assignee.name if assignee else None
    d['assignee_active']=assignee.active if assignee else None
    d['warranty_summary']=[{'title':x.title,'months':x.warranty_months,'until':warranty_until(o.issued_on,x.warranty_months)} for x in ll if x.warranty_months is not None]
    if full:
        d['payments']=payments.history(db,o)
        d['return_evidence']=o.return_evidence
        d['warranty_returns']=[fields(x,'id','status','warranty_decision','created_at') for x in db.scalars(select(Order).where(Order.return_order_id==o.id).order_by(Order.id.desc()))]
        from .wages import has_accrual
        d['line_performers_locked']=o.status in ('issued','cancelled') or has_accrual(db,o.id)
        performers={x.performed_by_id for x in ll if x.line_kind=='labor' and x.performed_by_id is not None}
        names={x.id:x.name for x in db.scalars(select(User).where(User.id.in_(performers)))} if performers else {}
        d['lines']=[{**line_dict(x,u),'warranty_until':warranty_until(o.issued_on,x.warranty_months),
                     'performed_by_id':x.performed_by_id if x.line_kind=='labor' else None,
                     'performer_id':(x.performed_by_id or o.assignee_id) if x.line_kind=='labor' else None,
                     'performer_name':(names.get(x.performed_by_id) if x.performed_by_id is not None else d['assignee_name']) if x.line_kind=='labor' else None} for x in ll]
        d['paid_by_name']=db.get(User,o.paid_by).name if o.paid_by else ('Импорт из прежней базы' if o.paid_at and o.attributes.get('legacy_source') else None)
        d['documents']=[doc_dict(x) for x in db.scalars(select(Document).where(Document.order_id==o.id).order_by(Document.id.desc()))]
        d['attachments']=[attachment_dict(x) for x in db.scalars(select(Attachment).where(Attachment.order_id==o.id,Attachment.kind!='comment').order_by(Attachment.id.desc()))]
        waiting=set(db.scalars(select(PartAlternative.part_id).join(PartRequest).where(PartRequest.order_id==o.id,PartAlternative.state=='pending')))
        d['parts']=[{**part_dict(x),'alternative_pending':x.id in waiting} for x in db.scalars(select(PartRequest).where(PartRequest.order_id==o.id).order_by(PartRequest.id.desc()))]
        used={x.rule_id for x in ll}; date=business_date(db)
        d['suggestions']=[rule_dict(r) for r in db.scalars(select(CommercialRule).order_by(CommercialRule.priority.desc(),CommercialRule.id)) if r.id not in used and applicable(r,o.category,d['total'],date) and (r.item_id is None or (db.get(PriceItem,r.item_id) and db.get(PriceItem,r.item_id).active))]
        d['next_statuses']=order_transitions(o)
        latest_archive=db.scalar(select(AuditEvent).where(AuditEvent.entity=='order',AuditEvent.entity_id==o.id,AuditEvent.kind.in_(['order.archived','order.restored'])).order_by(AuditEvent.id.desc()).limit(1))
        d['archive_event']=fields(latest_archive,'kind','detail','created_at','user_id') if latest_archive else None
        d['history']=[fields(a,'id','kind','detail','created_at','user_id') for a in db.scalars(select(AuditEvent).where(AuditEvent.entity=='order',AuditEvent.entity_id==o.id).order_by(AuditEvent.id.desc()).limit(100))]
    return d


def order_list(db,orders,u):
    """Serialize a page in a bounded number of queries."""
    rows=list(orders)
    if not rows:return []
    ids=[o.id for o in rows]
    grouped={}
    for line in db.scalars(select(OrderLine).where(OrderLine.order_id.in_(ids)).order_by(OrderLine.order_id,OrderLine.id)):
        grouped.setdefault(line.order_id,[]).append(line)
    clients={c.id:c for c in db.scalars(select(Client).where(Client.id.in_({o.client_id for o in rows})))}
    uids={o.assignee_id for o in rows if o.assignee_id is not None}
    users={x.id:x for x in db.scalars(select(User).where(User.id.in_(uids)))} if uids else {}
    organization=org(db)
    locations={r['key']:r['label'] for r in organization.storage_locations}
    unread=dict(db.execute(select(StaffNotification.order_id,func.count()).where(StaffNotification.order_id.in_(ids),StaffNotification.recipient_id==u.id,StaffNotification.comment_id.is_not(None),StaffNotification.read_at.is_(None)).group_by(StaffNotification.order_id)).all())
    prepared={'policy':organization.intake_policy,'variants':organization.status_labels.get('_variants',[]),'lines':grouped,'clients':clients,'users':users,'locations':locations,'discussion_unread':unread,'payments':payments.ledger_totals(db,ids)}
    return [order_dict(db,o,u,prepared=prepared) for o in rows]
