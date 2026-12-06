"""Private staff messages and expiring links to journal filters."""
from alembic import op
import sqlalchemy as sa

revision='0023'
down_revision='0022'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('shared_journals',
        sa.Column('token',sa.String(64),primary_key=True),
        sa.Column('owner_id',sa.Integer(),sa.ForeignKey('users.id'),nullable=False),
        sa.Column('filters',sa.JSON(),nullable=False),
        sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.Column('expires_at',sa.DateTime(),nullable=False))
    op.create_index('ix_shared_journals_expires_at','shared_journals',['expires_at'])
    op.create_table('direct_messages',
        sa.Column('id',sa.Integer(),primary_key=True),
        sa.Column('sender_id',sa.Integer(),sa.ForeignKey('users.id'),nullable=False),
        sa.Column('recipient_id',sa.Integer(),sa.ForeignKey('users.id'),nullable=False),
        sa.Column('body',sa.Text(),nullable=False),sa.Column('refs',sa.JSON(),nullable=False),
        sa.Column('request_key',sa.String(36),nullable=False),
        sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.Column('read_at',sa.DateTime(),nullable=True),
        sa.UniqueConstraint('sender_id','request_key'),sa.CheckConstraint('sender_id != recipient_id'))
    for col in ('sender_id','recipient_id'):
        op.create_index('ix_direct_messages_'+col,'direct_messages',[col])

def downgrade():
    raise RuntimeError('Restore a backup to retain private messages.')
