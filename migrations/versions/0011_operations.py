"""Independent order series, archive, follow-up and wage policy."""
from alembic import op
import sqlalchemy as sa
revision='0011'
down_revision='0010'
branch_labels=None
depends_on=None
def upgrade():
    op.add_column('orders',sa.Column('series',sa.String(24),nullable=True))
    op.add_column('orders',sa.Column('sequence',sa.Integer(),nullable=True))
    op.create_index('uq_order_series_sequence','orders',['series','sequence'],unique=True)
    op.add_column('orders',sa.Column('archived',sa.Boolean(),nullable=False,server_default=sa.false()))
    op.create_index('ix_orders_archived','orders',['archived'])
    op.add_column('orders',sa.Column('callback_on',sa.Date(),nullable=True))
    op.create_index('ix_orders_callback_on','orders',['callback_on'])
    op.add_column('orders',sa.Column('ready_since',sa.DateTime(),nullable=True))
    op.add_column('organization',sa.Column('order_series',sa.String(24),nullable=False,server_default=''))
    op.add_column('organization',sa.Column('next_sequence',sa.Integer(),nullable=False,server_default='1'))
    op.add_column('organization',sa.Column('unclaimed_days',sa.Integer(),nullable=False,server_default='180'))
    op.add_column('organization',sa.Column('callback_days',sa.Integer(),nullable=False,server_default='1'))
    op.add_column('organization',sa.Column('review_rules',sa.JSON(),nullable=False,server_default='[]'))
    op.add_column('organization',sa.Column('wage_rules',sa.JSON(),nullable=False,server_default='{}'))
    op.add_column('price_items',sa.Column('wage_mode',sa.String(16),nullable=False,server_default='inherit'))
    op.add_column('price_items',sa.Column('wage_value',sa.BigInteger(),nullable=False,server_default='0'))
    op.add_column('wage_entries',sa.Column('breakdown',sa.JSON(),nullable=True))
def downgrade():
    raise RuntimeError('Restore backup to preserve archive and wage history.')
