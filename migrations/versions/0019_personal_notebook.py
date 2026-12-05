"""Private bookmarks and notebook, independent of order history."""
from alembic import op
import sqlalchemy as sa

revision='0019'
down_revision='0018'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('personal_bookmarks',
        sa.Column('user_id',sa.Integer(),sa.ForeignKey('users.id',ondelete='CASCADE'),primary_key=True),
        sa.Column('order_id',sa.Integer(),sa.ForeignKey('orders.id',ondelete='CASCADE'),primary_key=True),
        sa.Column('created_at',sa.DateTime(),nullable=False))
    op.create_table('personal_notes',
        sa.Column('id',sa.Integer(),primary_key=True),
        sa.Column('user_id',sa.Integer(),sa.ForeignKey('users.id',ondelete='CASCADE'),nullable=False),
        sa.Column('title',sa.String(200),nullable=False),
        sa.Column('body',sa.Text(),nullable=False),
        sa.Column('refs',sa.JSON(),nullable=False),
        sa.Column('pinned',sa.Boolean(),nullable=False),
        sa.Column('done',sa.Boolean(),nullable=False),
        sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.Column('updated_at',sa.DateTime(),nullable=False),
        sa.Column('version',sa.Integer(),nullable=False))
    op.create_index('ix_personal_notes_user_id','personal_notes',['user_id'])

def downgrade():
    raise RuntimeError('Restore a backup to retain personal notes.')
