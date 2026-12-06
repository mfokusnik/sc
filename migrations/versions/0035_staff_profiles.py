"""Informational profiles and avatars stored locally."""
from alembic import op
import sqlalchemy as sa

revision='0035'
down_revision='0034'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('staff_profiles',
        sa.Column('user_id',sa.Integer(),sa.ForeignKey('users.id',ondelete='CASCADE'),primary_key=True),
        sa.Column('position',sa.String(160),nullable=False,server_default=''),
        sa.Column('duties',sa.JSON(),nullable=True),
        sa.Column('duty_note',sa.Text(),nullable=False,server_default=''),
        sa.Column('avatar',sa.LargeBinary(),nullable=True),
        sa.Column('avatar_version',sa.String(64),nullable=True))

def downgrade():
    raise RuntimeError('Restore a pre-upgrade backup to preserve staff profiles.')
