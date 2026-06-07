from sqlalchemy import (
    Column, Integer, String, DateTime, Text, BigInteger,
    Index, func, create_engine
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime

from config import DATABASE_URL

engine = create_engine(
    DATABASE_URL,
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True,
    echo=False
)

Base = declarative_base()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

class Transaction(Base):
    """Модель транзакции"""
    __tablename__ = "transactions"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    description = Column(Text, nullable=True)
    ai_model = Column(String(255), nullable=True)
    user = Column(String(255), nullable=True, index=True)
    balance_withdraw = Column(Integer, default=0)
    requested_at = Column(DateTime, nullable=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    hash = Column(String(64), unique=True, nullable=False, index=True)

    __table_args__ = (
        Index('idx_requested_at_desc', requested_at.desc()),
        Index('idx_user_requested', user, requested_at),
        Index('idx_model_requested', ai_model, requested_at),
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "description": self.description,
            "ai_model": self.ai_model,
            "user": self.user,
            "balance_withdraw": self.balance_withdraw,
            "requested_at": self.requested_at.isoformat() if self.requested_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }

class Metadata(Base):
    """Метаданные системы"""
    __tablename__ = "metadata"

    key = Column(String(255), primary_key=True)
    value = Column(Text, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class ParseLog(Base):
    """Лог парсинга"""
    __tablename__ = "parse_logs"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    started_at = Column(DateTime, default=datetime.utcnow)
    finished_at = Column(DateTime, nullable=True)
    status = Column(String(50), default="running")
    transactions_found = Column(Integer, default=0)
    transactions_inserted = Column(Integer, default=0)
    transactions_skipped = Column(Integer, default=0)
    error_message = Column(Text, nullable=True)
    parse_from_date = Column(DateTime, nullable=True)
    parse_to_date = Column(DateTime, nullable=True)

def init_db():
    """Создание всех таблиц"""
    Base.metadata.create_all(bind=engine)
    print("Таблицы PostgreSQL созданы")

def get_db():
    """Генератор сессии для FastAPI"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
