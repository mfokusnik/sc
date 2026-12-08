"""Make the public tariff list useful on first launch and expose safe price labels."""
from alembic import op

revision='0038'
down_revision='0037'
branch_labels=None
depends_on=None


def upgrade():
    if op.get_bind().dialect.name!='postgresql':
        return
    # CREATE OR REPLACE keeps the existing sc_site SELECT grant and appends the
    # line_kind column without exposing costs, aliases, wage rules or evidence.
    op.execute("""CREATE OR REPLACE VIEW sc_site_prices AS
        SELECT p.id,p.category,p.title,p.model,p.price,p.line_kind
        FROM price_items p
        JOIN organization o ON o.id=1
        WHERE p.active AND p.price>0
          AND (
            COALESCE((o.intake_policy->'_website')::jsonb,'{}'::jsonb)='{}'::jsonb
            OR (
              COALESCE(o.intake_policy->'_website'->>'price_mode', CASE WHEN COALESCE((o.intake_policy->'_website'->'price_ids')::jsonb,'[]'::jsonb)='[]'::jsonb AND COALESCE((o.intake_policy->'_website'->'categories')::jsonb,'[]'::jsonb)='[]'::jsonb AND COALESCE(o.intake_policy->'_website'->>'headline','')='' AND COALESCE(o.intake_policy->'_website'->>'description','')='' AND COALESCE(o.intake_policy->'_website'->>'hours','')='' AND COALESCE(o.intake_policy->'_website'->>'tracking','false')='false' THEN 'all' ELSE 'selected' END)='all'
              AND NOT (COALESCE((o.intake_policy->'_website'->'excluded_price_ids')::jsonb,'[]'::jsonb)
                       @> to_jsonb(ARRAY[p.id]))
            )
            OR (
              COALESCE(o.intake_policy->'_website'->>'price_mode', CASE WHEN COALESCE((o.intake_policy->'_website'->'price_ids')::jsonb,'[]'::jsonb)='[]'::jsonb AND COALESCE((o.intake_policy->'_website'->'categories')::jsonb,'[]'::jsonb)='[]'::jsonb AND COALESCE(o.intake_policy->'_website'->>'headline','')='' AND COALESCE(o.intake_policy->'_website'->>'description','')='' AND COALESCE(o.intake_policy->'_website'->>'hours','')='' AND COALESCE(o.intake_policy->'_website'->>'tracking','false')='false' THEN 'all' ELSE 'selected' END)='selected'
              AND COALESCE((o.intake_policy->'_website'->'price_ids')::jsonb,'[]'::jsonb)
                      @> to_jsonb(ARRAY[p.id])
            )
          )""")


def downgrade():
    if op.get_bind().dialect.name!='postgresql':
        return
    op.execute("DROP VIEW sc_site_prices")
    op.execute("""CREATE VIEW sc_site_prices AS
        SELECT p.id,p.category,p.title,p.model,p.price FROM price_items p
        JOIN organization o ON o.id=1
        WHERE p.active AND coalesce((o.intake_policy->'_website'->'price_ids')::jsonb,'[]'::jsonb)
              @> to_jsonb(ARRAY[p.id])""")
    op.execute("""DO $$ BEGIN
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='sc_site') THEN
            GRANT SELECT ON sc_site_prices TO sc_site;
        END IF;
    END $$""")
