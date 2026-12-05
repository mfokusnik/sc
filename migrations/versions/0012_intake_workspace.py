"""Configurable intake and addressable equipment storage."""
from alembic import op
import sqlalchemy as sa
revision='0012'
down_revision='0011'
branch_labels=None
depends_on=None
def upgrade():
    op.add_column('organization',sa.Column('intake_policy',sa.JSON(),nullable=False,server_default='{}'))
    op.add_column('organization',sa.Column('storage_locations',sa.JSON(),nullable=False,server_default='[]'))
    op.add_column('orders',sa.Column('storage_key',sa.String(36),nullable=False,server_default=''))
    op.create_index('ix_orders_storage_key','orders',['storage_key'])
    op.add_column('orders',sa.Column('intake_details',sa.JSON(),nullable=False,server_default='[]'))
    # SQLite supports adding a nullable REFERENCES column without rebuilding
    # the populated parent table (which has dependent documents and lines).
    if op.get_bind().dialect.name=='sqlite':
        op.execute('ALTER TABLE orders ADD COLUMN diagnosis_price_id INTEGER REFERENCES price_items(id)')
    else:
        op.add_column('orders',sa.Column('diagnosis_price_id',sa.Integer(),sa.ForeignKey('price_items.id',name='fk_orders_diagnosis_price'),nullable=True))
    op.add_column('orders',sa.Column('diagnosis_title',sa.String(200),nullable=False,server_default=''))
    op.add_column('order_lines',sa.Column('is_diagnosis',sa.Boolean(),nullable=False,server_default=sa.false()))
def downgrade():
    raise RuntimeError('Restore backup to preserve intake and equipment history.')
