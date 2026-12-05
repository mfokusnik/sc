"""One-time installation authorization; existing accounts are never modified."""
from alembic import op
import sqlalchemy as sa

revision='0007'
down_revision='0006'
branch_labels=None
depends_on=None

def upgrade():
    t=op.create_table('setup_state',
        sa.Column('id',sa.Integer(),primary_key=True),
        sa.Column('token_hash',sa.String(64),nullable=True),
        sa.Column('expires_at',sa.DateTime(),nullable=True))
    op.bulk_insert(t,[{'id':1,'token_hash':None,'expires_at':None}])

def downgrade():
    op.drop_table('setup_state')
