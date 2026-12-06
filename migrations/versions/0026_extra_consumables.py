"""Additional refill consumables in grams or pieces."""
from alembic import op
import sqlalchemy as sa
revision='0026'
down_revision='0025'
branch_labels=None
depends_on=None

def upgrade():
    op.add_column('toner_materials',sa.Column('unit',sa.String(8),nullable=False,server_default='g'))
    op.create_table('refill_extra_norms',
        sa.Column('price_item_id',sa.Integer(),sa.ForeignKey('price_items.id'),primary_key=True),
        sa.Column('material_id',sa.Integer(),sa.ForeignKey('toner_materials.id'),primary_key=True),
        sa.Column('grams',sa.BigInteger(),nullable=False),
        sa.CheckConstraint('grams > 0'))

def downgrade():
    raise RuntimeError('Restore a backup to retain consumable recipes.')
