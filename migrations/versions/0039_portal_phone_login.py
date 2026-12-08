"""Add a verified repair phone as an optional customer login alias."""
from alembic import op
import sqlalchemy as sa

revision='0039'
down_revision='0038'
branch_labels=None
depends_on=None


def upgrade():
    op.add_column('portal_accounts',sa.Column('phone',sa.String(length=16),nullable=True))
    op.create_index('ix_portal_accounts_phone','portal_accounts',['phone'],unique=False)


def downgrade():
    op.drop_index('ix_portal_accounts_phone',table_name='portal_accounts')
    op.drop_column('portal_accounts','phone')
