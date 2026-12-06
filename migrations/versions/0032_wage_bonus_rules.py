"""Optional monthly salary and incentive rules."""
from alembic import op
import sqlalchemy as sa
revision='0032'
down_revision='0031'
branch_labels=None
depends_on=None

def upgrade():
    op.add_column('organization',sa.Column('wage_bonus_rules',sa.JSON(),nullable=True))

def downgrade():
    raise RuntimeError('Restore a pre-upgrade backup to preserve compensation rules.')
