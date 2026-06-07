import os
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+psycopg2://postgres:PASSWORD@localhost:5432/neirofond?client_encoding=utf8")

EMAIL = os.getenv("NEUROFOND_EMAIL", "")
PASSWORD = os.getenv("NEUROFOND_PASSWORD", "")

START_DATE = datetime(2026, 3, 1)
BASE_URL = os.getenv("NEUROFOND_BASE_URL", "https://neurofond.ru")

API_HOST = "0.0.0.0"
API_PORT = 8001
