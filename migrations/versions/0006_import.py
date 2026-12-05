"""Track legacy imports for safe repeat runs."""
from alembic import op
import sqlalchemy as sa
revision='0006'
down_revision='0005'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('legacy_imports',
        sa.Column('id',sa.Integer(),primary_key=True),
        sa.Column('source',sa.String(100),nullable=False),
        sa.Column('kind',sa.String(20),nullable=False),
        sa.Column('external_id',sa.String(200),nullable=False),
        sa.Column('fingerprint',sa.String(64),nullable=False),
        sa.Column('entity_id',sa.Integer(),nullable=False),
        sa.Column('imported_by',sa.Integer(),sa.ForeignKey('users.id'),nullable=False),
        sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.UniqueConstraint('source','kind','external_id'))

def downgrade():
    raise RuntimeError('Restore pre-upgrade backup to retain import history.')
