"""Linked warranty returns; preserve original repairs and evidence."""
from alembic import op
import sqlalchemy as sa
revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None

def upgrade():
    if op.get_bind().dialect.name == 'sqlite':
        op.execute('ALTER TABLE orders ADD COLUMN return_order_id INTEGER REFERENCES orders(id)')
    else:
        op.add_column('orders', sa.Column('return_order_id', sa.Integer(), sa.ForeignKey('orders.id'), nullable=True))
    op.create_index('ix_orders_return_order_id', 'orders', ['return_order_id'])
    op.add_column('orders', sa.Column('return_evidence', sa.JSON(), nullable=True))
    op.add_column('orders', sa.Column('warranty_decision', sa.String(20), nullable=True))

def downgrade():
    raise RuntimeError('Restore the pre-upgrade backup to downgrade; warranty return history would be lost.')
