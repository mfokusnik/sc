"""Default piecework per paid refill."""
from alembic import op
import sqlalchemy as sa

revision='0025'
down_revision='0024'
branch_labels=None
depends_on=None

def upgrade():
    op.add_column('organization',sa.Column('wage_refill_fixed',sa.BigInteger(),nullable=True))

def downgrade():
    raise RuntimeError('Restore a backup to retain refill rates.')
