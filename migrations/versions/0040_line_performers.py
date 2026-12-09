"""Optional performer of individual labor lines."""
from alembic import op
import sqlalchemy as sa

revision='0040'
down_revision='0039'
branch_labels=None
depends_on=None

def upgrade():
    with op.batch_alter_table('order_lines') as batch:
        batch.add_column(sa.Column('performed_by_id',sa.Integer(),nullable=True))
        batch.create_foreign_key('fk_order_lines_performed_by','users',['performed_by_id'],['id'])

def downgrade():
    with op.batch_alter_table('order_lines') as batch:
        batch.drop_constraint('fk_order_lines_performed_by',type_='foreignkey')
        batch.drop_column('performed_by_id')
