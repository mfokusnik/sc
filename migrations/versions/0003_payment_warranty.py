"""Staff payment confirmation and individual warranty; old records stay unknown."""
from alembic import op
import sqlalchemy as sa
revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None

def upgrade():
    # SQLite requires inline FK when adding a column. Avoid copying the orders table.
    if op.get_bind().dialect.name == 'sqlite':
        op.execute('ALTER TABLE orders ADD COLUMN paid_by INTEGER REFERENCES users(id)')
    else:
        op.add_column('orders', sa.Column('paid_by', sa.Integer(), sa.ForeignKey('users.id'), nullable=True))
    op.add_column('orders', sa.Column('paid_at', sa.DateTime(), nullable=True))
    op.add_column('orders', sa.Column('paid_total', sa.BigInteger(), nullable=True))
    op.add_column('orders', sa.Column('issued_on', sa.Date(), nullable=True))
    op.add_column('order_lines', sa.Column('warranty_months', sa.Integer(), nullable=True))

def downgrade():
    raise RuntimeError('Restore the pre-upgrade backup to downgrade; payment and warranty data would be lost.')
