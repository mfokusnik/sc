"""Optional account recovery contact."""
from alembic import op
import sqlalchemy as sa
revision='0010'
down_revision='0009'
branch_labels=None
depends_on=None
def upgrade():
    op.add_column('users',sa.Column('email',sa.String(254),nullable=False,server_default=''))
    op.create_table('mail_settings',sa.Column('id',sa.Integer(),primary_key=True),
        sa.Column('host',sa.String(254),nullable=False),sa.Column('port',sa.Integer(),nullable=False),
        sa.Column('sender',sa.String(254),nullable=False),sa.Column('username',sa.String(254),nullable=False))
    op.create_table('password_recovery',
        sa.Column('user_id',sa.Integer(),sa.ForeignKey('users.id',ondelete='CASCADE'),primary_key=True),
        sa.Column('token_hash',sa.String(64),nullable=False),
        sa.Column('created_at',sa.DateTime(),nullable=False),sa.Column('expires_at',sa.DateTime(),nullable=False))
def downgrade():
    op.drop_table('password_recovery')
    op.drop_table('mail_settings')
    op.drop_column('users','email')
