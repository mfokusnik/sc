"""Scheduled encrypted backup configuration and execution history."""
from alembic import op
import sqlalchemy as sa

revision='0024'
down_revision='0023'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('backup_schedule',
        sa.Column('id',sa.Integer(),primary_key=True),
        sa.Column('enabled',sa.Boolean(),nullable=False),
        sa.Column('frequency',sa.String(16),nullable=False),
        sa.Column('hour',sa.Integer(),nullable=False),
        sa.Column('minute',sa.Integer(),nullable=False),
        sa.Column('weekday',sa.Integer(),nullable=False),
        sa.Column('month_days',sa.JSON(),nullable=False),
        sa.Column('recipient',sa.String(254),nullable=False),
        sa.Column('password_token',sa.Text(),nullable=False),
        sa.Column('retain',sa.Integer(),nullable=False),
        sa.Column('last_slot',sa.String(16),nullable=False),
        sa.Column('configured_at',sa.DateTime(),nullable=False))
    op.create_table('backup_runs',
        sa.Column('id',sa.Integer(),primary_key=True),
        sa.Column('started_at',sa.DateTime(),nullable=False),
        sa.Column('finished_at',sa.DateTime(),nullable=True),
        sa.Column('status',sa.String(24),nullable=False),
        sa.Column('filename',sa.String(100),nullable=False),
        sa.Column('size',sa.BigInteger(),nullable=False),
        sa.Column('mail_status',sa.String(24),nullable=False),
        sa.Column('message',sa.String(300),nullable=False))

def downgrade():
    raise RuntimeError('Restore a backup to retain backup settings and history.')
