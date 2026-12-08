from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker, Session
from .config import settings

class Base(DeclarativeBase): pass

def make_engine(url):
    engine = create_engine(url, pool_pre_ping=True, connect_args={'check_same_thread':False} if url.startswith('sqlite') else {})
    if url.startswith('sqlite'):
        @event.listens_for(engine, 'connect')
        def pragmas(conn, _):
            # SQLite's built-in lower() does not handle Cyrillic; match PostgreSQL search semantics.
            conn.create_function('lower', 1, lambda x: x.lower() if isinstance(x,str) else x, deterministic=True)
            conn.execute('PRAGMA foreign_keys=ON')
            conn.execute('PRAGMA busy_timeout=5000')
    return engine

engine = make_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

@event.listens_for(Session, 'after_begin')
def _restrict_customer_session(session, transaction, connection):
    if session.info.get('sc_customer_role') and connection.dialect.name=='postgresql' and not transaction.nested:
        connection.exec_driver_sql('SET LOCAL ROLE sc_site')

def customer_session():
    session=SessionLocal()
    session.info['sc_customer_role']=True
    return session

def customer_db_session():
    with customer_session() as db:
        yield db

def db_session():
    with SessionLocal() as db:
        yield db
