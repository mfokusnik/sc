from pathlib import Path
from pydantic import BaseModel
import os
from urllib.parse import quote

class Config(BaseModel):
    database_url: str = os.getenv('DATABASE_URL') or ('postgresql+psycopg://service:'+quote(os.environ['POSTGRES_PASSWORD'],safe='')+'@db:5432/service' if os.getenv('POSTGRES_PASSWORD') else 'sqlite:///./service.db')
    data_dir: Path = Path(os.getenv('DATA_DIR', './data'))
    cookie_secure: bool = os.getenv('COOKIE_SECURE','0') == '1'
    session_hours: int = 12
    bootstrap_login: str = os.getenv('BOOTSTRAP_LOGIN','admin')
    bootstrap_password: str = os.getenv('BOOTSTRAP_PASSWORD','')

settings = Config()
