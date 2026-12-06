"""Allow durable financial notifications without a repair order."""
from datetime import datetime, timezone
from alembic import op
import sqlalchemy as sa

revision='0033'
down_revision='0032'
branch_labels=None
depends_on=None

def upgrade():
    with op.batch_alter_table('staff_notifications') as batch:
        batch.alter_column('order_id',existing_type=sa.Integer(),nullable=True)
        batch.add_column(sa.Column('wage_request_id',sa.Integer(),nullable=True))
        batch.create_foreign_key('fk_staff_notifications_wage_request','wage_requests',['wage_request_id'],['id'])
    # Existing pending requests must not disappear during the upgrade.
    conn=op.get_bind()
    metadata=sa.MetaData()
    users=sa.Table('users',metadata,autoload_with=conn)
    requests=sa.Table('wage_requests',metadata,autoload_with=conn)
    notifications=sa.Table('staff_notifications',metadata,autoload_with=conn)
    managers=[r.id for r in conn.execute(sa.select(users.c.id,users.c.roles).where(users.c.active==True)) if set(r.roles or [])&{'director','admin'}]
    now=datetime.now(timezone.utc).replace(tzinfo=None)
    for req in conn.execute(sa.select(requests.c.id,requests.c.user_id).where(requests.c.state=='pending')):
        if managers:
            conn.execute(notifications.insert(),[dict(recipient_id=uid,actor_id=req.user_id,order_id=None,wage_request_id=req.id,kind='wage_requested',message='Запрос на выплату / аванс ожидает рассмотрения',created_at=now) for uid in managers])

def downgrade():
    raise RuntimeError('Restore a pre-upgrade backup to preserve financial notifications.')
