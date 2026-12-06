"""Refill consumables and immutable consumption snapshots."""
from alembic import op
import sqlalchemy as sa

revision='0022'
down_revision='0021'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('toner_materials',
        sa.Column('id',sa.Integer(),primary_key=True),
        sa.Column('title',sa.String(200),nullable=False,unique=True),
        sa.Column('grams',sa.BigInteger(),nullable=False),
        sa.Column('stock_cost',sa.BigInteger(),nullable=False),
        sa.Column('minimum',sa.BigInteger(),nullable=False),
        sa.CheckConstraint('grams >= 0'),sa.CheckConstraint('stock_cost >= 0'),sa.CheckConstraint('minimum >= 0'))
    op.create_table('toner_norms',
        sa.Column('price_item_id',sa.Integer(),sa.ForeignKey('price_items.id'),primary_key=True),
        sa.Column('material_id',sa.Integer(),sa.ForeignKey('toner_materials.id'),nullable=False),
        sa.Column('grams',sa.BigInteger(),nullable=False),sa.CheckConstraint('grams > 0'))
    op.create_table('toner_movements',
        sa.Column('id',sa.Integer(),primary_key=True),
        sa.Column('material_id',sa.Integer(),sa.ForeignKey('toner_materials.id'),nullable=False),
        sa.Column('order_id',sa.Integer(),sa.ForeignKey('orders.id'),nullable=True),
        sa.Column('actor_id',sa.Integer(),sa.ForeignKey('users.id'),nullable=False),
        sa.Column('kind',sa.String(20),nullable=False),
        sa.Column('grams',sa.BigInteger(),nullable=False),
        sa.Column('cost',sa.BigInteger(),nullable=False),
        sa.Column('supplier',sa.String(200),nullable=False),
        sa.Column('note',sa.Text(),nullable=False),
        sa.Column('request_key',sa.String(36),nullable=True,unique=True),
        sa.Column('created_at',sa.DateTime(),nullable=False))
    for col in ('material_id','order_id','created_at'):
        op.create_index('ix_toner_movements_'+col,'toner_movements',[col])
    op.create_table('refill_costs',
        sa.Column('order_id',sa.Integer(),sa.ForeignKey('orders.id'),primary_key=True),
        sa.Column('cost',sa.BigInteger(),nullable=False),
        sa.Column('complete',sa.Boolean(),nullable=False),
        sa.Column('details',sa.JSON(),nullable=False),
        sa.Column('created_at',sa.DateTime(),nullable=False))
    op.create_index('ix_refill_costs_created_at','refill_costs',['created_at'])

def downgrade():
    raise RuntimeError('Restore a backup to retain consumables history.')
