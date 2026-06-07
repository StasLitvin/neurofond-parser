
"""
Neurofond Parser System
=======================
python main.py --initial-load
python main.py --initial-load --start-date 2025-12-01
python main.py --daily-update
python main.py --api
python main.py --full
python main.py --status
python main.py --export --days 30
"""

import argparse
import sys
from datetime import datetime

from config import START_DATE, API_HOST, API_PORT
from database import db_manager

db_manager.init_tables()

def cmd_initial_load(start_date: str = None):
    from parser import ParserService

    if start_date:
        try:
            date = datetime.strptime(start_date, "%Y-%m-%d")
        except ValueError:
            print("Неверный формат даты. Используйте YYYY-MM-DD")
            sys.exit(1)
    else:
        date = START_DATE

    result = ParserService.initial_load(start_date=date)
    if result["status"] == "error":
        print(f"{result.get('message')}")
        sys.exit(1)

def cmd_daily_update():
    from parser import ParserService

    result = ParserService.daily_update()
    if result["status"] == "error":
        print(f"{result.get('message')}")
        sys.exit(1)

def cmd_run_api():
    from api import run_api

    print("=" * 60)
    print("ЗАПУСК API СЕРВЕРА")
    print(f"Адрес: http://{API_HOST}:{API_PORT}")
    print(f"Документация: http://{API_HOST}:{API_PORT}/docs")
    print("=" * 60)
    run_api()

def cmd_full_start(start_date: str = None):
    total = db_manager.get_total_count()

    if total == 0:
        print("БД пустая — выполняется первоначальная загрузка...")
        cmd_initial_load(start_date)
    else:
        print(f"В БД уже есть {total:,} записей")
        last_date = db_manager.get_last_transaction_date()
        if last_date:
            print(f"Последняя транзакция: {last_date.strftime('%d.%m.%Y %H:%M')}")
        print("Выполняется обновление...")
        cmd_daily_update()

    cmd_run_api()

def cmd_show_status():
    print("=" * 60)
    print("СТАТУС СИСТЕМЫ")
    print("=" * 60)

    total = db_manager.get_total_count()
    first_date = db_manager.get_first_transaction_date()
    last_date = db_manager.get_last_transaction_date()
    last_update = db_manager.get_metadata("last_daily_update")

    print(f"Всего транзакций: {total:,}")
    if first_date:
        print(f"Первая транзакция: {first_date.strftime('%d.%m.%Y %H:%M')}")
    if last_date:
        print(f"Последняя транзакция: {last_date.strftime('%d.%m.%Y %H:%M')}")
    if last_update:
        print(f"Последнее обновление: {last_update}")

    if total > 0:
        stats = db_manager.get_statistics(30)
        print("\nСтатистика за 30 дней:")
        print(f"   Транзакций: {stats['total_transactions']:,}")
        print(f"   Списано:    {stats['total_withdraw']:,}")
        print(f"   Польз-лей:  {stats['unique_users']}")
        print(f"   Моделей:    {stats['unique_models']}")

        if stats.get("top_users"):
            print("\nТоп-5 пользователей:")
            for i, u in enumerate(stats["top_users"][:5], 1):
                print(f"   {i}. {u['user']}: {u['total_withdraw']:,} ({u['transactions_count']} транз.)")

        if stats.get("top_models"):
            print("\nТоп-5 моделей:")
            for i, m in enumerate(stats["top_models"][:5], 1):
                print(f"   {i}. {m['ai_model']}: {m['usage_count']} использований")

    print("=" * 60)

def cmd_export_json(days: int = 30, filename: str = None):
    import json

    if filename is None:
        filename = f"transactions_last_{days}_days.json"

    print(f"Экспорт данных за {days} дней в {filename}...")
    transactions = db_manager.get_transactions_last_n_days(days)

    with open(filename, "w", encoding="utf-8") as f:
        json.dump(transactions, f, ensure_ascii=False, indent=2)

    print(f"Экспортировано {len(transactions):,} транзакций")

def main():
    parser = argparse.ArgumentParser(
        description="Neurofond Parser System",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--initial-load", "-i", action="store_true", help="Первоначальная загрузка")
    group.add_argument("--daily-update", "-d", action="store_true", help="Ежедневное обновление")
    group.add_argument("--api",          "-a", action="store_true", help="Только API сервер")
    group.add_argument("--full",         "-f", action="store_true", help="Загрузка + API")
    group.add_argument("--status",       "-s", action="store_true", help="Статус системы")
    group.add_argument("--export",       "-e", action="store_true", help="Экспорт в JSON")

    parser.add_argument("--start-date", type=str, default=None, help="Начальная дата (YYYY-MM-DD)")
    parser.add_argument("--days",       type=int, default=30,   help="Дней для экспорта")
    parser.add_argument("--output", "-o", type=str, default=None, help="Файл для экспорта")

    args = parser.parse_args()

    try:
        if args.initial_load:
            cmd_initial_load(args.start_date)
        elif args.daily_update:
            cmd_daily_update()
        elif args.api:
            cmd_run_api()
        elif args.full:
            cmd_full_start(args.start_date)
        elif args.status:
            cmd_show_status()
        elif args.export:
            cmd_export_json(args.days, args.output)

    except KeyboardInterrupt:
        print("\nПрервано пользователем")
        sys.exit(0)
    except Exception as e:
        import traceback
        print(f"Ошибка: {e}")
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()
