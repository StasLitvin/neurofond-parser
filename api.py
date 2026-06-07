import threading
import time
from datetime import datetime, timedelta

import uvicorn
from fastapi import FastAPI, Query

from config import API_HOST, API_PORT
from database import db_manager
from parser import ParserService

app = FastAPI(title="Neurofond Transactions API", version="2.0")

@app.get("/api/transactions/all")
def api_all_transactions():
    data = db_manager.get_all_transactions()
    return {"count": len(data), "transactions": data}

@app.get("/api/transactions/last30days")
def api_last_30_days():
    data = db_manager.get_transactions_last_n_days(30)
    return {"count": len(data), "period": "last_30_days", "transactions": data}

@app.get("/api/transactions/current_month")
def api_current_month():
    data = db_manager.get_transactions_current_month()
    now = datetime.now()
    return {
        "count": len(data),
        "period": f"{now.year}-{now.month:02d}",
        "transactions": data,
    }

@app.get("/api/transactions/range")
def api_range(days: int = Query(default=30, ge=1, le=365)):
    data = db_manager.get_transactions_last_n_days(days)
    return {"count": len(data), "days": days, "transactions": data}

@app.get("/api/transactions/stats")
def api_stats(days: int = Query(default=30, ge=1, le=365)):
    stats = db_manager.get_statistics(days)
    return {"days": days, **stats}

@app.get("/api/status")
def api_status():
    total = db_manager.get_total_count()
    first_date = db_manager.get_first_transaction_date()
    last_date = db_manager.get_last_transaction_date()
    last_update = db_manager.get_metadata("last_daily_update")
    return {
        "total_transactions": total,
        "first_transaction": first_date.isoformat() if first_date else None,
        "last_transaction": last_date.isoformat() if last_date else None,
        "last_update": last_update,
    }

@app.post("/api/sync")
def api_sync():
    """Ручной запуск синхронизации"""
    result = ParserService.daily_update()
    return result

def _scheduler_loop():
    while True:
        now = datetime.now()
        next_run = datetime(now.year, now.month, now.day) + timedelta(days=1, minutes=5)
        sleep_seconds = (next_run - now).total_seconds()
        print(f"Следующая синхронизация: {next_run.strftime('%d.%m.%Y %H:%M')}")
        time.sleep(sleep_seconds)
        print("Автосинхронизация...")
        try:
            ParserService.daily_update()
        except Exception as e:
            print(f"Ошибка автосинхронизации: {e}")

def start_scheduler():
    thread = threading.Thread(target=_scheduler_loop, daemon=True)
    thread.start()
    print("Планировщик запущен")

def run_api():
    """Запускает планировщик + uvicorn"""
    start_scheduler()
    uvicorn.run(app, host=API_HOST, port=API_PORT)
