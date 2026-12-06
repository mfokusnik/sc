"""Organization order journal column defaults."""
from alembic import op
import sqlalchemy as sa

revision='0021'
down_revision='0020'
branch_labels=None
depends_on=None

def upgrade():
    with op.batch_alter_table('organization') as batch:
        batch.add_column(sa.Column('journal_layout',sa.JSON(),nullable=False,server_default=sa.text("'[]'")))

def downgrade():
    raise RuntimeError('Restore a backup to retain journal layout settings.')
