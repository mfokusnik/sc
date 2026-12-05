"""Scope purchase discussions separately; persist subscriptions and reactions."""
from alembic import op
import sqlalchemy as sa
revision='0018'
down_revision='0017'
branch_labels=None
depends_on=None

def upgrade():
    with op.batch_alter_table('order_comments') as batch:
        batch.add_column(sa.Column('part_id',sa.Integer(),nullable=True))
        batch.create_foreign_key('fk_order_comments_part_id','part_requests',['part_id'],['id'])
        batch.create_index('ix_order_comments_part_id',['part_id'])
    op.create_table('discussion_subscriptions',
        sa.Column('user_id',sa.Integer(),sa.ForeignKey('users.id'),primary_key=True),
        sa.Column('scope',sa.String(60),primary_key=True),
        sa.Column('enabled',sa.Boolean(),nullable=False))
    op.create_table('comment_reactions',
        sa.Column('comment_id',sa.Integer(),sa.ForeignKey('order_comments.id'),primary_key=True),
        sa.Column('user_id',sa.Integer(),sa.ForeignKey('users.id'),primary_key=True),
        sa.Column('reaction',sa.String(12),primary_key=True))

def downgrade():
    raise RuntimeError('Restore backup to retain discussion history.')
