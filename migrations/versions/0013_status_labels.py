"""Editable display names for stable workflow states."""
from alembic import op
import sqlalchemy as sa
revision='0013'
down_revision='0012'
branch_labels=None
depends_on=None
def upgrade():op.add_column('organization',sa.Column('status_labels',sa.JSON(),nullable=False,server_default='{}'))
def downgrade():op.drop_column('organization','status_labels')
