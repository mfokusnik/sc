"""Personal workspace settings and bounded anonymous-of-client activity counters."""
from alembic import op
import sqlalchemy as sa
revision='0015'
down_revision='0014'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('user_workspaces',
        sa.Column('user_id',sa.Integer(),sa.ForeignKey('users.id',ondelete='CASCADE'),primary_key=True),
        sa.Column('preferences',sa.JSON(),nullable=False),
        sa.Column('activity',sa.JSON(),nullable=False))

def downgrade():
    op.drop_table('user_workspaces')
