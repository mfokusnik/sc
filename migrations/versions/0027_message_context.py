"""Direct-message replies and explicit acknowledgment."""
from alembic import op
import sqlalchemy as sa
revision='0027'
down_revision='0026'
branch_labels=None
depends_on=None

def upgrade():
    with op.batch_alter_table('direct_messages') as batch:
        batch.add_column(sa.Column('reply_to_id',sa.Integer(),nullable=True))
        batch.add_column(sa.Column('accepted_at',sa.DateTime(),nullable=True))
        batch.create_foreign_key('fk_direct_message_reply','direct_messages',['reply_to_id'],['id'])

def downgrade():
    raise RuntimeError('Restore a backup to retain message context.')
