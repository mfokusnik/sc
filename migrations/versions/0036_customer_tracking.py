"""Opaque customer tracking identifiers."""
from alembic import op
import sqlalchemy as sa
revision='0036'
down_revision='0035'
branch_labels=None
depends_on=None
def upgrade():
    op.create_table('customer_tracking',sa.Column('order_id',sa.Integer(),sa.ForeignKey('orders.id',ondelete='CASCADE'),primary_key=True),sa.Column('token',sa.String(22),nullable=False,unique=True),sa.Column('window_started',sa.DateTime(),nullable=True),sa.Column('attempts',sa.Integer(),nullable=False,server_default='0'))
def downgrade():
    raise RuntimeError('Restore a pre-upgrade backup to preserve tracking links.')
