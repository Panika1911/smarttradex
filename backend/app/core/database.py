"""SQLAlchemy engine/session. Works with PostgreSQL (recommended) or SQLite (zero-setup default)."""
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import get_settings

settings = get_settings()
DB_URL = settings.DATABASE_URL
if DB_URL.startswith("postgres://"):  # cloud hosts (Render/Neon/Heroku) use this older scheme name
    DB_URL = "postgresql://" + DB_URL[len("postgres://"):]
connect_args = {"check_same_thread": False} if DB_URL.startswith("sqlite") else {}
engine = create_engine(DB_URL, connect_args=connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    from .. import models  # noqa: F401  (register tables)
    Base.metadata.create_all(bind=engine)
