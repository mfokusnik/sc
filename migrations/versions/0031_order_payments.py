"""Append-only customer payment operations."""
from alembic import op
import sqlalchemy as sa
revision='0031'
down_revision='0030'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('order_payments',
        sa.Column('id',sa.Integer(),primary_key=True),
        sa.Column('order_id',sa.Integer(),sa.ForeignKey('orders.id'),nullable=False),
        sa.Column('actor_id',sa.Integer(),sa.ForeignKey('users.id'),nullable=True),
        sa.Column('amount',sa.BigInteger(),nullable=False),
        sa.Column('kind',sa.String(20),nullable=False),
        sa.Column('method',sa.String(20),nullable=False),
        sa.Column('note',sa.String(1000),nullable=False),
        sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.CheckConstraint('amount != 0'))
    op.create_index('ix_order_payments_order_id','order_payments',['order_id'])
    op.create_index('ix_order_payments_created_at','order_payments',['created_at'])

def downgrade():
    # Partial payments cannot be represented in the old schema.
    if op.get_bind().execute(sa.text('SELECT COUNT(*) FROM order_payments')).scalar():
        raise RuntimeError('Payment history exists; restore a pre-upgrade backup instead.')
    op.drop_table('order_payments')
