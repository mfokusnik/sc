"""Separate the workshop brand from the legal organization name."""
from alembic import op
import sqlalchemy as sa
revision='0030'
down_revision='0029'
branch_labels=None
depends_on=None

def upgrade():
    op.add_column('organization',sa.Column('brand_name',sa.String(200),nullable=False,server_default=''))
    from app.brand_assets import ALFA_NAME, ALFA_INN, ALFA_OGRN, alfa_icon
    table=sa.table('organization',sa.column('inn',sa.String()),sa.column('ogrn',sa.String()),sa.column('brand_name',sa.String()),sa.column('brand_icon',sa.LargeBinary()))
    # Only the known Alfa-M organization receives the initial brand. Existing
    # custom uploaded icons and every other organization's settings are retained.
    match=sa.and_(table.c.inn==ALFA_INN,table.c.ogrn==ALFA_OGRN)
    connection=op.get_bind()
    connection.execute(table.update().where(match).values(brand_name=ALFA_NAME))
    connection.execute(table.update().where(match,table.c.brand_icon.is_(None)).values(brand_icon=alfa_icon()))

def downgrade():
    op.drop_column('organization','brand_name')
