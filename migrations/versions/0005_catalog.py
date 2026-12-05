"""Internal retail display catalogue; no financial or inventory transactions."""
from alembic import op
import sqlalchemy as sa
revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None

def upgrade():
    op.create_table('catalog_products',
        sa.Column('id',sa.Integer(),primary_key=True),
        sa.Column('title',sa.String(240),nullable=False),
        sa.Column('category',sa.String(100),nullable=False),
        sa.Column('sku',sa.String(100),nullable=False),
        sa.Column('condition',sa.String(16),nullable=False),
        sa.Column('description',sa.Text(),nullable=False),
        sa.Column('location',sa.String(100),nullable=False),
        sa.Column('price',sa.BigInteger(),nullable=False),
        sa.Column('quantity',sa.Integer(),nullable=False),
        sa.Column('active',sa.Boolean(),nullable=False),
        sa.Column('search_key',sa.Text(),nullable=False),
        sa.Column('version',sa.Integer(),nullable=False),
        sa.CheckConstraint('price >= 0'),sa.CheckConstraint('quantity >= 0'),
        sa.CheckConstraint("condition IN ('new','used')"))

def downgrade():
    raise RuntimeError('Restore pre-upgrade backup; catalogue data would be lost.')
