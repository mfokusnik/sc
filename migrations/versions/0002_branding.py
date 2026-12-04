"""Organization appearance and icon."""
from alembic import op
import sqlalchemy as sa
revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None

def upgrade():
    op.add_column('organization', sa.Column('accent', sa.String(16), nullable=False, server_default='teal'))
    op.add_column('organization', sa.Column('brand_icon', sa.LargeBinary(), nullable=True))

def downgrade():
    op.drop_column('organization', 'brand_icon')
    op.drop_column('organization', 'accent')
