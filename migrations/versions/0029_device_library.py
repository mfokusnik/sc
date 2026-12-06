"""Optional offline equipment library."""
from alembic import op
import sqlalchemy as sa
revision='0029'
down_revision='0028'
branch_labels=None
depends_on=None

def upgrade():
    op.add_column('organization',sa.Column('device_library_enabled',sa.Boolean(),nullable=False,server_default=sa.false()))
    op.create_table('device_models',
        sa.Column('id',sa.Integer(),primary_key=True),
        sa.Column('category',sa.String(40),nullable=False),
        sa.Column('identity',sa.String(240),nullable=False),
        sa.Column('name',sa.String(240),nullable=False),
        sa.Column('aliases',sa.JSON(),nullable=False),
        sa.Column('exact_keys',sa.Text(),nullable=False),
        sa.Column('search_text',sa.Text(),nullable=False),
        sa.Column('specs',sa.JSON(),nullable=False),
        sa.Column('consumables',sa.JSON(),nullable=False),
        sa.Column('source',sa.String(200),nullable=False),
        sa.Column('source_url',sa.String(1000),nullable=False),
        sa.Column('active',sa.Boolean(),nullable=False),
        sa.UniqueConstraint('category','identity'))
    op.create_index('ix_device_models_category','device_models',['category'])

def downgrade():
    raise RuntimeError('Restore a backup to retain the equipment library.')
