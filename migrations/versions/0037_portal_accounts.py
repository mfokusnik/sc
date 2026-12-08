"""Independent customer accounts, sessions and explicitly proven order grants."""
from alembic import op
import sqlalchemy as sa
revision='0037'
down_revision='0036'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('portal_accounts',sa.Column('id',sa.Integer(),primary_key=True),sa.Column('email',sa.String(254),unique=True),sa.Column('password_hash',sa.Text()),sa.Column('created_at',sa.DateTime(),nullable=False),sa.Column('failed_at',sa.DateTime()),sa.Column('failures',sa.Integer(),nullable=False,server_default='0'),sa.Column('mail_started',sa.DateTime()),sa.Column('mail_count',sa.Integer(),nullable=False,server_default='0'))
    op.create_table('portal_sessions',sa.Column('token_hash',sa.String(64),primary_key=True),sa.Column('account_id',sa.Integer(),sa.ForeignKey('portal_accounts.id',ondelete='CASCADE'),nullable=False),sa.Column('csrf',sa.String(64),nullable=False),sa.Column('expires_at',sa.DateTime(),nullable=False))
    op.create_index('ix_portal_sessions_account_id','portal_sessions',['account_id'])
    op.create_index('ix_portal_sessions_expires_at','portal_sessions',['expires_at'])
    op.create_table('portal_grants',sa.Column('account_id',sa.Integer(),sa.ForeignKey('portal_accounts.id',ondelete='CASCADE'),primary_key=True),sa.Column('order_id',sa.Integer(),sa.ForeignKey('orders.id',ondelete='CASCADE'),primary_key=True),sa.Column('client_id',sa.Integer(),sa.ForeignKey('clients.id',ondelete='CASCADE'),nullable=False),sa.Column('tracking_token',sa.String(22),nullable=False),sa.Column('created_at',sa.DateTime(),nullable=False))
    op.create_table('portal_challenges',sa.Column('email',sa.String(254),primary_key=True),sa.Column('purpose',sa.String(12),primary_key=True),sa.Column('account_id',sa.Integer(),sa.ForeignKey('portal_accounts.id',ondelete='CASCADE'),nullable=False),sa.Column('token_hash',sa.String(64),nullable=False),sa.Column('sent_at',sa.DateTime(),nullable=False),sa.Column('expires_at',sa.DateTime(),nullable=False))
    op.create_index('ix_portal_challenges_account_id','portal_challenges',['account_id'])
    op.create_index('ix_portal_challenges_expires_at','portal_challenges',['expires_at'])
    if op.get_bind().dialect.name!='postgresql':return
    op.execute("""CREATE VIEW sc_site_organization AS
        SELECT id, name, brand_name, brand_icon, accent, inn, ogrn, address, phone,
          json_build_object('_website',coalesce(intake_policy->'_website','{}'::json),
                            '_equipment_catalog',intake_policy->'_equipment_catalog') AS intake_policy
        FROM organization WHERE id=1""")
    op.execute("""CREATE VIEW sc_site_prices AS
        SELECT p.id,p.category,p.title,p.model,p.price FROM price_items p
        JOIN organization o ON o.id=1
        WHERE p.active AND coalesce((o.intake_policy->'_website'->'price_ids')::jsonb,'[]'::jsonb) @> to_jsonb(ARRAY[p.id])""")
    op.execute("""CREATE VIEW sc_site_orders AS
        SELECT o.id,o.series,o.sequence,o.device,o.status,o.client_id,o.created_at,o.updated_at,
            c.phone,t.token FROM orders o JOIN customer_tracking t ON t.order_id=o.id
            JOIN clients c ON c.id=o.client_id""")
def downgrade():
    raise RuntimeError('Restore a pre-upgrade backup to preserve customer accounts.')
