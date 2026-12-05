"""Prospective wage timing and immutable calculation provenance."""
from alembic import op
import sqlalchemy as sa
revision='0014'
down_revision='0013'
branch_labels=None
depends_on=None
def upgrade():
    op.add_column('organization',sa.Column('wage_trigger',sa.String(20),nullable=False,server_default='paid_issued'))
    op.add_column('organization',sa.Column('wage_default_percent',sa.Integer(),nullable=True))
    op.add_column('orders',sa.Column('wage_trigger',sa.String(20),nullable=True))
    op.add_column('wage_entries',sa.Column('trigger',sa.String(20),nullable=True))
    # Finished/past work retains the prior timing. No ledger entries are updated.
    op.execute("UPDATE orders SET wage_trigger='paid_issued' WHERE status IN ('ready','issued','cancelled') OR id IN (SELECT order_id FROM wage_entries WHERE order_id IS NOT NULL)")
def downgrade():
    raise RuntimeError('Restore backup to preserve historical wage policy provenance.')
