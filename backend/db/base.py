"""
Database base configuration.
"""
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

# For MVP, we'll use SQLite. Change to PostgreSQL for production.
# SQLALCHEMY_DATABASE_URL = "postgresql://user:password@localhost/hotlava"
SQLALCHEMY_DATABASE_URL = "sqlite:///./hotlava.db"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in SQLALCHEMY_DATABASE_URL else {}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    """Dependency for FastAPI routes."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Initialize database tables."""
    # Import all models here to ensure they're registered
    from app.models.session import Session, KeystrokeEvent
    from app.models.report import SessionReport
    
    Base.metadata.create_all(bind=engine)