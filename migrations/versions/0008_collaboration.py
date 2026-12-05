"""Durable alternative proposals and personal inbox."""
from alembic import op
import sqlalchemy as sa
revision='0008'
down_revision='0007'
branch_labels=None
depends_on=None
def upgrade():
    op.create_table('part_alternatives',
        sa.Column('id',sa.Integer(),primary_key=True),
        sa.Column('part_id',sa.Integer(),sa.ForeignKey('part_requests.id'),nullable=False),
        sa.Column('proposed_by',sa.Integer(),sa.ForeignKey('users.id'),nullable=False),
        sa.Column('original',sa.JSON(),nullable=False),
        sa.Column('title',sa.String(240),nullable=False),
        sa.Column('estimated',sa.BigInteger(),nullable=False),
        sa.Column('supplier',sa.String(200),nullable=False),
        sa.Column('note',sa.Text(),nullable=False),
        sa.Column('state',sa.String(20),nullable=False),
        sa.Column('decision_note',sa.Text(),nullable=False),
        sa.Column('decided_by',sa.Integer(),sa.ForeignKey('users.id'),nullable=True),
        sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.Column('decided_at',sa.DateTime(),nullable=True))
    op.create_index('ix_part_alternatives_part_id','part_alternatives',['part_id'])
    op.create_table('staff_notifications',
        sa.Column('id',sa.Integer(),primary_key=True),
        sa.Column('recipient_id',sa.Integer(),sa.ForeignKey('users.id'),nullable=False),
        sa.Column('actor_id',sa.Integer(),sa.ForeignKey('users.id'),nullable=False),
        sa.Column('order_id',sa.Integer(),sa.ForeignKey('orders.id'),nullable=False),
        sa.Column('part_id',sa.Integer(),sa.ForeignKey('part_requests.id'),nullable=True),
        sa.Column('kind',sa.String(40),nullable=False),
        sa.Column('message',sa.String(500),nullable=False),
        sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.Column('read_at',sa.DateTime(),nullable=True))
    op.create_index('ix_staff_notifications_recipient_id','staff_notifications',['recipient_id'])
    op.create_table('retail_sales',
        sa.Column('id',sa.Integer(),primary_key=True),
        sa.Column('product_id',sa.Integer(),sa.ForeignKey('catalog_products.id'),nullable=False),
        sa.Column('client_id',sa.Integer(),sa.ForeignKey('clients.id'),nullable=False),
        sa.Column('created_by',sa.Integer(),sa.ForeignKey('users.id'),nullable=False),
        sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.Column('sold_on',sa.Date(),nullable=False),
        sa.Column('serial',sa.String(160),nullable=False),
        sa.Column('quantity',sa.Integer(),nullable=False),
        sa.Column('unit_price',sa.BigInteger(),nullable=False),
        sa.Column('warranty_months',sa.Integer(),nullable=True),
        sa.Column('snapshot',sa.JSON(),nullable=False),
        sa.Column('request_key',sa.String(36),nullable=False,unique=True))
    for col in ('product_id','client_id','serial'):
        op.create_index('ix_retail_sales_'+col,'retail_sales',[col])
def downgrade():
    raise RuntimeError('Restore backup to retain collaboration history.')
