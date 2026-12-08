"""Provision a dedicated non-owner PostgreSQL role for the public site.

Run only in the staff container after migrations. Do not print secrets.
"""
import os
from .db import engine

def provision():
    password=os.getenv('SC_SITE_DB_PASSWORD','')
    if not password:return
    if len(password)<32 or password==os.getenv('POSTGRES_PASSWORD'):raise RuntimeError('SC_SITE_DB_PASSWORD must be an independent random secret of at least 32 characters')
    if engine.dialect.name!='postgresql':raise RuntimeError('Separate customer site role requires PostgreSQL')
    from psycopg import sql
    connection=engine.raw_connection()
    try:
        with connection.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_roles WHERE rolname='sc_site'")
            if not cur.fetchone():cur.execute("CREATE ROLE sc_site NOLOGIN")
            cur.execute("SELECT 1 FROM pg_auth_members m JOIN pg_roles r ON r.oid=m.member WHERE r.rolname='sc_site'")
            if cur.fetchone():raise RuntimeError('sc_site must not have other role memberships')
            cur.execute(sql.SQL("ALTER ROLE sc_site LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS PASSWORD {}").format(sql.Literal(password)))
            cur.execute("REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA public FROM sc_site")
            cur.execute("REVOKE ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public FROM sc_site")
            cur.execute("GRANT USAGE ON SCHEMA public TO sc_site")
            cur.execute("GRANT SELECT ON sc_site_organization,sc_site_prices,sc_site_orders,mail_settings,customer_tracking TO sc_site")
            cur.execute("GRANT UPDATE (window_started,attempts) ON customer_tracking TO sc_site")
            cur.execute("GRANT SELECT,INSERT,UPDATE,DELETE ON portal_accounts,portal_sessions,portal_grants,portal_challenges TO sc_site")
            cur.execute("GRANT USAGE,SELECT ON SEQUENCE portal_accounts_id_seq TO sc_site")
            # Refuse a pre-existing role with inherited/public privileges on private tables.
            cur.execute("""SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                WHERE n.nspname='public' AND c.relkind IN ('r','p')
                AND c.relname NOT IN ('portal_accounts','portal_sessions','portal_grants','portal_challenges','mail_settings','customer_tracking')
                AND (has_table_privilege('sc_site',c.oid,'SELECT,INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER')
                     OR has_any_column_privilege('sc_site',c.oid,'SELECT,INSERT,UPDATE,REFERENCES'))
                LIMIT 1""")
            if cur.fetchone():raise RuntimeError('Unexpected private table privilege')
            cur.execute("SELECT has_schema_privilege('sc_site','public','CREATE')")
            if cur.fetchone()[0]:raise RuntimeError('Unexpected schema creation privilege')
        connection.commit()
    except Exception:
        connection.rollback()
        raise RuntimeError('Could not configure the dedicated customer site database role') from None
    finally:
        connection.close()

if __name__=='__main__':provision()
