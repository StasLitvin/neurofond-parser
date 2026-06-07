from datetime import datetime, timedelta
from contextlib import contextmanager
from sqlalchemy import create_engine, Column, Integer, String, DateTime, Text, func
from sqlalchemy.orm import declarative_base, sessionmaker

from config import DATABASE_URL

engine = create_engine(DATABASE_URL, echo=False)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()

class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    description = Column(String(500))
    ai_model = Column(String(200))
    user = Column(String(200))
    balance_withdraw = Column(Integer, default=0)
    requested_at = Column(DateTime, index=True)
    row_hash = Column(String(50), unique=True, index=True)
    created_at = Column(DateTime, default=datetime.now)

class Metadata(Base):
    __tablename__ = "metadata"

    key = Column(String(100), primary_key=True)
    value = Column(Text)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

@contextmanager
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

class DatabaseManager:

    def init_tables(self):
        """Создаёт таблицы если не существуют"""
        Base.metadata.create_all(engine)
        print("Таблицы PostgreSQL созданы")

    def save_transactions(self, transactions: list) -> int:
        """Сохраняет транзакции, пропускает дубликаты. Возвращает кол-во сохранённых."""
        saved = 0
        with get_db() as db:
            existing_hashes = set(
                h[0] for h in db.query(Transaction.row_hash).all()
            )
            for t in transactions:
                if t.get("row_hash") and t["row_hash"] not in existing_hashes:
                    obj = Transaction(
                        description=t.get("description"),
                        ai_model=t.get("ai_model"),
                        user=t.get("user"),
                        balance_withdraw=t.get("balance_withdraw", 0),
                        requested_at=t.get("requested_at"),
                        row_hash=t["row_hash"],
                    )
                    db.add(obj)
                    existing_hashes.add(t["row_hash"])
                    saved += 1
            db.commit()
        return saved

    def set_metadata(self, key: str, value: str):
        with get_db() as db:
            record = db.query(Metadata).filter(Metadata.key == key).first()
            if record:
                record.value = value
                record.updated_at = datetime.now()
            else:
                db.add(Metadata(key=key, value=value))
            db.commit()

    def get_metadata(self, key: str) -> str | None:
        with get_db() as db:
            record = db.query(Metadata).filter(Metadata.key == key).first()
            return record.value if record else None

    def get_total_count(self) -> int:
        with get_db() as db:
            return db.query(func.count(Transaction.id)).scalar() or 0

    def get_last_transaction_date(self) -> datetime | None:
        with get_db() as db:
            result = db.query(Transaction.requested_at) \
                .order_by(Transaction.requested_at.desc()) \
                .first()
            return result[0] if result else None

    def get_first_transaction_date(self) -> datetime | None:
        with get_db() as db:
            result = db.query(Transaction.requested_at) \
                .order_by(Transaction.requested_at.asc()) \
                .first()
            return result[0] if result else None

    def get_transactions_last_n_days(self, days: int = 30) -> list:
        cutoff = datetime.now() - timedelta(days=days)
        with get_db() as db:
            rows = db.query(Transaction) \
                .filter(Transaction.requested_at >= cutoff) \
                .order_by(Transaction.requested_at.desc()) \
                .all()
            return self._serialize(rows)

    def get_transactions_current_month(self) -> list:
        now = datetime.now()
        first_day = datetime(now.year, now.month, 1)
        with get_db() as db:
            rows = db.query(Transaction) \
                .filter(Transaction.requested_at >= first_day) \
                .order_by(Transaction.requested_at.desc()) \
                .all()
            return self._serialize(rows)

    def get_all_transactions(self) -> list:
        with get_db() as db:
            rows = db.query(Transaction) \
                .order_by(Transaction.requested_at.desc()) \
                .all()
            return self._serialize(rows)

    def get_statistics(self, days: int = 30) -> dict:
        cutoff = datetime.now() - timedelta(days=days)
        with get_db() as db:
            base = db.query(Transaction).filter(Transaction.requested_at >= cutoff)

            total_transactions = base.count()
            total_withdraw = db.query(func.sum(Transaction.balance_withdraw)) \
                                 .filter(Transaction.requested_at >= cutoff) \
                                 .scalar() or 0
            unique_users = db.query(func.count(func.distinct(Transaction.user))) \
                               .filter(Transaction.requested_at >= cutoff) \
                               .scalar() or 0
            unique_models = db.query(func.count(func.distinct(Transaction.ai_model))) \
                                .filter(Transaction.requested_at >= cutoff) \
                                .scalar() or 0

            top_users_raw = (
                db.query(
                    Transaction.user,
                    func.sum(Transaction.balance_withdraw).label("total_withdraw"),
                    func.count(Transaction.id).label("transactions_count"),
                )
                .filter(Transaction.requested_at >= cutoff)
                .group_by(Transaction.user)
                .order_by(func.sum(Transaction.balance_withdraw).desc())
                .limit(10)
                .all()
            )
            top_users = [
                {"user": r.user, "total_withdraw": r.total_withdraw, "transactions_count": r.transactions_count}
                for r in top_users_raw
            ]

            top_models_raw = (
                db.query(
                    Transaction.ai_model,
                    func.count(Transaction.id).label("usage_count"),
                )
                .filter(Transaction.requested_at >= cutoff)
                .group_by(Transaction.ai_model)
                .order_by(func.count(Transaction.id).desc())
                .limit(10)
                .all()
            )
            top_models = [
                {"ai_model": r.ai_model, "usage_count": r.usage_count}
                for r in top_models_raw
            ]

        return {
            "total_transactions": total_transactions,
            "total_withdraw": total_withdraw,
            "unique_users": unique_users,
            "unique_models": unique_models,
            "top_users": top_users,
            "top_models": top_models,
        }

    @staticmethod
    def _serialize(rows) -> list:
        return [
            {
                "id": t.id,
                "description": t.description,
                "ai_model": t.ai_model,
                "user": t.user,
                "balance_withdraw": t.balance_withdraw,
                "requested_at": t.requested_at.isoformat() if t.requested_at else None,
                "created_at": t.created_at.isoformat() if t.created_at else None,
            }
            for t in rows
        ]

db_manager = DatabaseManager()
