"""Order discussion, replies, photo references and idempotent submission."""
from alembic import op
import sqlalchemy as sa
revision='0017'
down_revision='0016'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('order_comments',
        sa.Column('id',sa.Integer(),primary_key=True),
        sa.Column('order_id',sa.Integer(),sa.ForeignKey('orders.id'),nullable=False),
        sa.Column('author_id',sa.Integer(),sa.ForeignKey('users.id'),nullable=False),
        sa.Column('reply_to_id',sa.Integer(),sa.ForeignKey('order_comments.id'),nullable=True),
        sa.Column('body',sa.Text(),nullable=False),
        sa.Column('refs',sa.JSON(),nullable=False),
        sa.Column('photo_ids',sa.JSON(),nullable=False),
        sa.Column('request_key',sa.String(36),nullable=False),
        sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.Column('edited_at',sa.DateTime(),nullable=True),
        sa.Column('deleted_at',sa.DateTime(),nullable=True),
        sa.Column('pinned',sa.Boolean(),nullable=False),
        sa.Column('version',sa.Integer(),nullable=False),
        sa.UniqueConstraint('order_id','author_id','request_key',name='uq_comment_request'))
    op.create_index('ix_order_comments_order_id','order_comments',['order_id'])
    with op.batch_alter_table('staff_notifications') as batch:
        batch.add_column(sa.Column('comment_id',sa.Integer(),nullable=True))
        batch.create_foreign_key('fk_staff_notifications_comment_id','order_comments',['comment_id'],['id'])

def downgrade():
    raise RuntimeError('Restore backup to retain discussion history.')
