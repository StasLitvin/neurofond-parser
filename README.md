# bot_parser_neqirofond — парсер платформы «Нейрофонд»

Система сбора данных с веб-платформы «Нейрофонд» через Selenium с сохранением в базу данных, REST API для доступа к собранным данным и планировщиком для регулярных обновлений. Управляется из командной строки.

## Файлы проекта

- `main.py` — точка входа с CLI: первичная загрузка, ежедневное обновление, запуск API, полный цикл, статус, экспорт.
- `parser.py` — Selenium-парсер (`NeurofondParser`): headless Chrome, авторизация, обход страниц, извлечение данных.
- `database.py` — менеджер БД (`db_manager`), инициализация таблиц.
- `models.py` — модели данных.
- `api.py` — REST API для доступа к данным.
- `scheduler.py` — планировщик регулярных задач.
- `config.py` — настройки (учётные данные, даты, URL, хост/порт API).
- `requirements.txt` — зависимости проекта.

## Команды

```bash
python main.py --initial-load                       # первичная загрузка
python main.py --initial-load --start-date 2025-12-01
python main.py --daily-update                        # ежедневное обновление
python main.py --api                                 # запустить API
python main.py --full                                # полный цикл
python main.py --status                              # статус
python main.py --export --days 30                    # экспорт за период
```

## Технологии

Selenium + webdriver-manager (Chrome), SQLAlchemy, REST API, планировщик задач.

## Запуск

```bash
pip install -r requirements.txt
# настройте config.py / .env: EMAIL, PASSWORD, START_DATE, BASE_URL, API_HOST, API_PORT
python main.py --full
```

## Замечания

- Для парсера нужен установленный Chrome; драйвер подтягивается через `webdriver-manager`.
- Учётные данные (`EMAIL`, `PASSWORD`) держите в `.env`, а не в `config.py`.
