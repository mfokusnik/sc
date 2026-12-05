"""Persist per-user journal filters and named views."""
from alembic import op
import sqlalchemy as sa
revision='0020'
down_revision='0019'
branch_labels=None
depends_on=None

def upgrade():
    with op.batch_alter_table('user_workspaces') as batch:
        batch.add_column(sa.Column('journal',sa.JSON(),nullable=False,server_default=sa.text("'{}'")))

def downgrade():
    raise RuntimeError('Restore a backup to retain personal journal settings.')
