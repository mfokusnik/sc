"""Separate wage approval, actual disbursement and remaining amount."""
from alembic import op
import sqlalchemy as sa

revision='0034'
down_revision='0033'
branch_labels=None
depends_on=None

def upgrade():
    conn=op.get_bind()
    op.add_column('wage_requests',sa.Column('approved_amount',sa.BigInteger(),nullable=True))
    op.add_column('wage_requests',sa.Column('approved_at',sa.DateTime(),nullable=True))
    op.add_column('wage_requests',sa.Column('decision_note',sa.Text(),nullable=False,server_default=''))
    op.add_column('wage_requests',sa.Column('paid_amount',sa.BigInteger(),nullable=False,server_default='0'))
    op.add_column('wage_requests',sa.Column('closed_note',sa.Text(),nullable=False,server_default=''))
    # Avoid rebuilding populated tables referenced by other tables, particularly in SQLite with FK enforcement.
    if conn.dialect.name=='sqlite':
        op.execute('ALTER TABLE wage_requests ADD COLUMN approved_by INTEGER REFERENCES users(id)')
        op.execute('ALTER TABLE wage_entries ADD COLUMN wage_request_id INTEGER REFERENCES wage_requests(id)')
    else:
        op.add_column('wage_requests',sa.Column('approved_by',sa.Integer(),nullable=True))
        op.create_foreign_key('fk_wage_requests_approved_by','wage_requests','users',['approved_by'],['id'])
        op.add_column('wage_entries',sa.Column('wage_request_id',sa.Integer(),nullable=True))
        op.create_foreign_key('fk_wage_entries_request','wage_entries','wage_requests',['wage_request_id'],['id'])
    op.create_index('ix_wage_entries_wage_request_id','wage_entries',['wage_request_id'])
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
