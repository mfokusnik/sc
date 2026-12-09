"""Enable the automatic engineer-facing equipment brief by default."""
from alembic import op
import sqlalchemy as sa

revision='0041'
down_revision='0040'
branch_labels=None
depends_on=None

def upgrade():
    with op.batch_alter_table('organization') as batch:
        batch.alter_column('device_library_enabled',existing_type=sa.Boolean(),existing_nullable=False,server_default=sa.true())
    op.execute(sa.text('UPDATE organization SET device_library_enabled = TRUE WHERE device_library_enabled = FALSE'))

def downgrade():
    op.execute(sa.text('UPDATE organization SET device_library_enabled = FALSE'))
    with op.batch_alter_table('organization') as batch:
        batch.alter_column('device_library_enabled',existing_type=sa.Boolean(),existing_nullable=False,server_default=sa.false())
