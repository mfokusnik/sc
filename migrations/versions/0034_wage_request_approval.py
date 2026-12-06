"""Separate wage approval, actual disbursement and remaining amount."""
from alembic import op
import sqlalchemy as sa

revision='0034'
down_revision='0033'
branch_labels=None
depends_on=None

def upgrade():
    with op.batch_alter_table('wage_requests') as batch:
        batch.add_column(sa.Column('approved_amount',sa.BigInteger(),nullable=True))
        batch.add_column(sa.Column('approved_at',sa.DateTime(),nullable=True))
        batch.add_column(sa.Column('approved_by',sa.Integer(),nullable=True))
        batch.create_foreign_key('fk_wage_requests_approved_by','users',['approved_by'],['id'])
        batch.add_column(sa.Column('decision_note',sa.Text(),nullable=False,server_default=''))
        batch.add_column(sa.Column('paid_amount',sa.BigInteger(),nullable=False,server_default='0'))
        batch.add_column(sa.Column('closed_note',sa.Text(),nullable=False,server_default=''))
    with op.batch_alter_table('wage_entries') as batch:
        batch.add_column(sa.Column('wage_request_id',sa.Integer(),nullable=True))
        batch.create_foreign_key('fk_wage_entries_request','wage_requests',['wage_request_id'],['id'])
        batch.create_index('ix_wage_entries_wage_request_id',['wage_request_id'])
    conn=op.get_bind()
    metadata=sa.MetaData()
    requests=sa.Table('wage_requests',metadata,autoload_with=conn)
    entries=sa.Table('wage_entries',metadata,autoload_with=conn)
    # Preserve old closed decisions, never reopen or change a historical ledger row's amount.
    rows=conn.execute(sa.select(requests.c.id,requests.c.entry_id,entries.c.amount).join(entries,requests.c.entry_id==entries.c.id).where(entries.c.kind=='payout')).all()
    for row in rows:
        conn.execute(requests.update().where(requests.c.id==row.id).values(paid_amount=max(0,-row.amount)))
        conn.execute(entries.update().where(entries.c.id==row.entry_id).values(wage_request_id=row.id))

def downgrade():
    raise RuntimeError('Restore a pre-upgrade backup to preserve financial approvals.')
