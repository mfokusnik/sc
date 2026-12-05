"""Explicit estimate types, outsource, and immutable staff balance."""
from alembic import op
import sqlalchemy as sa
revision='0009'
down_revision='0008'
branch_labels=None
depends_on=None

def upgrade():
    op.add_column('users',sa.Column('commission_percent',sa.Integer(),nullable=True))
    for table in ('price_items','order_lines'):
        op.add_column(table,sa.Column('line_kind',sa.String(20),nullable=False,server_default='unclassified'))
    op.add_column('orders',sa.Column('outsource_vendor',sa.String(240),nullable=False,server_default=''))
    op.add_column('orders',sa.Column('outsource_note',sa.Text(),nullable=False,server_default=''))
    op.add_column('orders',sa.Column('outsource_cost',sa.BigInteger(),nullable=True))
    op.add_column('orders',sa.Column('outsource_paid_at',sa.DateTime(),nullable=True))
    op.add_column('part_requests',sa.Column('paid_at',sa.DateTime(),nullable=True))
    op.create_table('wage_entries',
        sa.Column('id',sa.Integer(),primary_key=True),
        sa.Column('user_id',sa.Integer(),sa.ForeignKey('users.id'),nullable=False),
        sa.Column('actor_id',sa.Integer(),sa.ForeignKey('users.id'),nullable=False),
        sa.Column('order_id',sa.Integer(),sa.ForeignKey('orders.id'),nullable=True),
        sa.Column('kind',sa.String(20),nullable=False),
        sa.Column('amount',sa.BigInteger(),nullable=False),
        sa.Column('basis',sa.BigInteger(),nullable=True),
        sa.Column('percent',sa.Integer(),nullable=True),
        sa.Column('note',sa.Text(),nullable=False),
        sa.Column('reverses_id',sa.Integer(),sa.ForeignKey('wage_entries.id'),nullable=True,unique=True),
        sa.Column('request_key',sa.String(36),nullable=True,unique=True),
        sa.Column('created_at',sa.DateTime(),nullable=False))
    for col in ('user_id','order_id','created_at'):op.create_index('ix_wage_entries_'+col,'wage_entries',[col])
    op.create_table('wage_requests',
        sa.Column('id',sa.Integer(),primary_key=True),
        sa.Column('user_id',sa.Integer(),sa.ForeignKey('users.id'),nullable=False),
        sa.Column('amount',sa.BigInteger(),nullable=False),
        sa.Column('note',sa.Text(),nullable=False),
        sa.Column('state',sa.String(20),nullable=False),
        sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.Column('decided_at',sa.DateTime(),nullable=True),
        sa.Column('decided_by',sa.Integer(),sa.ForeignKey('users.id'),nullable=True),
        sa.Column('entry_id',sa.Integer(),sa.ForeignKey('wage_entries.id'),nullable=True))
    op.create_index('ix_wage_requests_user_id','wage_requests',['user_id'])

def downgrade():
    raise RuntimeError('Restore backup to preserve wage history.')
