"""Private message photos and exact record suggestions."""
from alembic import op
import sqlalchemy as sa
revision='0028'
down_revision='0027'
branch_labels=None
depends_on=None

def upgrade():
    op.add_column('direct_messages',sa.Column('detected_refs',sa.JSON(),nullable=False,server_default=sa.text("'[]'")))
    op.create_table('direct_message_photos',
        sa.Column('id',sa.Integer(),primary_key=True),
        sa.Column('message_id',sa.Integer(),sa.ForeignKey('direct_messages.id',ondelete='CASCADE'),nullable=False),
        sa.Column('digest',sa.String(64),nullable=False),
        sa.Column('mime',sa.String(60),nullable=False),
        sa.Column('data',sa.LargeBinary(),nullable=False))
    op.create_index('ix_direct_message_photos_message_id','direct_message_photos',['message_id'])

def downgrade():
    raise RuntimeError('Restore a backup to retain private message photos.')
