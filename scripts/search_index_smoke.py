"""Real PostgreSQL search checks on CI's synthetic database; roll back all rows."""
from sqlalchemy import select,text
from app.db import SessionLocal
from app.models import Client,User,Order
from app.knowledge import knowledge
from app.intake_suggestions import models

with SessionLocal() as db:
    cid=db.scalar(select(Client.id).limit(1))
    uid=db.scalar(select(User.id).limit(1))
    assert cid and uid
    order=Order(client_id=cid,created_by=uid,category='laptop',device='SCZZ Lenovo ThinkPad T480',
                issue='Повреждение разъёма',status='issued',diagnosis='Проверено')
    db.add(order);db.flush()
    indexes=set(db.scalars(text("SELECT indexname FROM pg_indexes WHERE tablename='orders'")))
    assert {'ix_sc_device_trgm','ix_sc_issue_fts','ix_sc_serial_exact'}<=indexes
    data=knowledge(category='laptop',symptom='повреждения разъёмов',device='',exclude=None,db=db,u=None)
    assert order.id in {r['id'] for r in data['cases']},data
    options=models(category='laptop',q='sczz lenvo thinkpad t480',db=db,u=None)
    assert any(r['value']==order.device for r in options),options
    wrong=models(category='laptop',q='sczz lenvo thinkpad t481',db=db,u=None)
    assert all(r['value']!=order.device for r in wrong),wrong
    db.rollback()
print('PASS: PostgreSQL indexed FTS and typo fallback')
