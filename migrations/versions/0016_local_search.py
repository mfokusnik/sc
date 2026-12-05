"""Local indexed repair search: PostgreSQL only; SQLite keeps portable search."""
from alembic import op
revision='0016'
down_revision='0015'
branch_labels=None
depends_on=None

def upgrade():
    if op.get_context().dialect.name!='postgresql':return
    op.execute('CREATE EXTENSION IF NOT EXISTS pg_trgm')
    op.execute('CREATE INDEX ix_sc_device_trgm ON orders USING gin (lower(trim(device)) gin_trgm_ops)')
    op.execute("CREATE INDEX ix_sc_model_trgm ON orders USING gin (replace(lower(trim(device)), 'ё', 'е') gin_trgm_ops)")
    op.execute("CREATE INDEX ix_sc_issue_trgm ON orders USING gin (replace(lower(trim(issue)), 'ё', 'е') gin_trgm_ops)")
    op.execute("CREATE INDEX ix_sc_issue_fts ON orders USING gin (to_tsvector('russian'::regconfig, replace(lower(trim(issue)), 'ё', 'е')))")
    op.execute("CREATE INDEX ix_sc_serial_exact ON orders (category, lower(trim(attributes->>'serial_number')))")

def downgrade():
    if op.get_context().dialect.name!='postgresql':return
    for index in ('ix_sc_serial_exact','ix_sc_issue_fts','ix_sc_issue_trgm','ix_sc_model_trgm','ix_sc_device_trgm'):
        op.execute('DROP INDEX IF EXISTS '+index)
    # The extension might be shared with other application features.
