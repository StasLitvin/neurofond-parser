import re
import time
import threading
from datetime import datetime, timedelta

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager

from config import EMAIL, PASSWORD, START_DATE, BASE_URL
from database import db_manager

class NeurofondParser:
    def __init__(self, headless: bool = True, fast_mode: bool = True):
        options = webdriver.ChromeOptions()
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        options.add_argument("--disable-software-rasterizer")
        options.add_argument("--remote-debugging-port=9222")

        if headless:
            options.add_argument("--headless=new")

        if fast_mode:
            prefs = {"profile.managed_default_content_settings.images": 2}
            options.add_experimental_option("prefs", prefs)
            options.add_argument("--blink-settings=imagesEnabled=false")
            options.add_argument("--disable-extensions")

        options.add_argument("--window-size=1920,1080")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_experimental_option("excludeSwitches", ["enable-automation", "enable-logging"])
        options.add_argument("--log-level=3")

        try:
            service = Service(ChromeDriverManager().install())
            self.driver = webdriver.Chrome(service=service, options=options)
        except Exception as e:
            print(f"webdriver-manager не сработал: {e}")
            print("Пробуем стандартный запуск...")
            self.driver = webdriver.Chrome(options=options)

        self.wait = WebDriverWait(self.driver, 15)
        self.base_url = BASE_URL

        self.scroll_selector = "div.flex.flex-col.w-full.h-full.p-7.gap-7.overflow-auto"
        self.row_selector = "div.grid.grid-cols-12.items-center.border-b.border-gray-10"

        self.transactions = []
        self.processed_hashes = set()
        self.lock = threading.Lock()
        self.cutoff_date = None

    def login(self, email: str, password: str) -> bool:
        try:
            self.driver.get(f"{self.base_url}/login")
            time.sleep(2)

            email_input = self.wait.until(EC.presence_of_element_located((By.NAME, "email")))
            email_input.clear()
            email_input.send_keys(email)

            password_input = self.driver.find_element(By.NAME, "password")
            password_input.clear()
            password_input.send_keys(password)

            self.driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
            time.sleep(3)

            if "/login" not in self.driver.current_url:
                print("Авторизация успешна")
                return True

            print("Авторизация не удалась")
            return False
        except Exception as e:
            print(f"Ошибка авторизации: {e}")
            return False

    def parse_datetime(self, date_str: str) -> datetime | None:
        try:
            return datetime.strptime(date_str.strip(), "%d.%m.%Y, %H:%M")
        except Exception:
            return None

    def parse_balance(self, balance_str: str) -> int:
        try:
            return int(re.sub(r'[^\d\-]', '', balance_str))
        except Exception:
            return 0

    def generate_row_hash(self, row) -> str | None:
        try:
            return str(hash(row.text.strip()))
        except Exception:
            return None

    def parse_single_row(self, row) -> dict | None:
        try:
            cols = row.find_elements(By.XPATH, "./div")
            if len(cols) < 4:
                return None

            desc_el = cols[0].find_elements(By.CSS_SELECTOR, "div.text-black-100.font-\\[600\\]")
            description = desc_el[0].text if desc_el else ""

            model_el = cols[0].find_elements(By.CSS_SELECTOR, "div.text-gray-100.font-\\[400\\]")
            ai_model = model_el[0].text if model_el else ""

            user = cols[1].text.strip()
            balance = self.parse_balance(cols[2].text)
            date_str = cols[3].text.strip()
            parsed_date = self.parse_datetime(date_str)

            if not description and not user:
                return None

            row_hash = self.generate_row_hash(row)

            return {
                "description": description,
                "ai_model": ai_model,
                "user": user,
                "balance_withdraw": balance,
                "requested_at": parsed_date,
                "row_hash": row_hash,
            }
        except Exception:
            return None

    def process_visible_rows(self) -> bool:
        rows = self.driver.find_elements(By.CSS_SELECTOR, self.row_selector)
        new_transactions = []
        should_stop = False

        for row in rows:
            row_hash = self.generate_row_hash(row)
            if row_hash is None or row_hash in self.processed_hashes:
                continue

            self.processed_hashes.add(row_hash)
            transaction = self.parse_single_row(row)

            if transaction:
                parsed_date = transaction.get("requested_at")

                if parsed_date and self.cutoff_date and parsed_date < self.cutoff_date:
                    print(f"Достигнута дата {parsed_date.strftime('%d.%m.%Y')}")
                    should_stop = True
                    break

                if parsed_date and (self.cutoff_date is None or parsed_date >= self.cutoff_date):
                    new_transactions.append(transaction)

        with self.lock:
            self.transactions.extend(new_transactions)

        return not should_stop

    def scroll_and_parse(self, max_iterations: int = 500):
        try:
            container = self.driver.find_element(By.CSS_SELECTOR, self.scroll_selector)
        except Exception as e:
            print(f"Контейнер не найден: {e}")
            return

        last_height = 0
        stable_count = 0

        for i in range(max_iterations):
            continue_scrolling = self.process_visible_rows()

            if not continue_scrolling:
                print("Остановка: достигнут предел по дате")
                break

            self.driver.execute_script(
                "arguments[0].scrollTop = arguments[0].scrollHeight", container
            )
            time.sleep(0.5)

            current_height = self.driver.execute_script(
                "return arguments[0].scrollHeight", container
            )

            if current_height == last_height:
                stable_count += 1
                if stable_count >= 5:
                    print("Остановка: весь контент загружен")
                    break
            else:
                stable_count = 0
                last_height = current_height

            if (i + 1) % 10 == 0:
                with self.lock:
                    print(f"   Обработано: {len(self.transactions)} транзакций...")

        self.process_visible_rows()
        print(f"Всего: {len(self.transactions)} транзакций")

    def parse_transactions(self, start_date: datetime) -> list:
        self.cutoff_date = start_date
        self.transactions = []
        self.processed_hashes = set()

        print(f"Загрузка данных с {start_date.strftime('%d.%m.%Y')}...")
        self.driver.get(f"{self.base_url}/transactions")
        time.sleep(3)

        try:
            self.wait.until(
                EC.presence_of_element_located((By.CSS_SELECTOR, self.scroll_selector))
            )
        except Exception as e:
            print(f"Страница не загружена: {e}")
            return []

        self.scroll_and_parse()
        return self.transactions

    def close(self):
        try:
            self.driver.quit()
        except Exception:
            pass

class ParserService:
    """Высокоуровневый сервис — именно его импортируют main.py и api.py"""

    @staticmethod
    def initial_load(start_date: datetime = None) -> dict:
        """Первоначальная загрузка данных"""
        if start_date is None:
            start_date = START_DATE

        print("=" * 60)
        print("ПЕРВОНАЧАЛЬНАЯ ЗАГРУЗКА")
        print(f"Начало: {start_date.strftime('%d.%m.%Y')}")
        print("=" * 60)

        parser = NeurofondParser(headless=True, fast_mode=True)
        try:
            if not parser.login(EMAIL, PASSWORD):
                return {"status": "error", "message": "Авторизация не удалась"}

            transactions = parser.parse_transactions(start_date)

            if not transactions:
                print("Транзакции не найдены")
                return {"status": "ok", "saved": 0}

            saved = db_manager.save_transactions(transactions)
            db_manager.set_metadata("last_initial_load", datetime.now().isoformat())
            print(f"Сохранено: {saved} транзакций")
            return {"status": "ok", "saved": saved}

        except Exception as e:
            print(f"Ошибка: {e}")
            return {"status": "error", "message": str(e)}
        finally:
            parser.close()

    @staticmethod
    def daily_update() -> dict:
        """Ежедневное обновление — грузит с даты последней записи"""
        last_date = db_manager.get_last_transaction_date()

        if last_date:

            start_date = last_date - timedelta(days=1)
            print(f"Обновление с {start_date.strftime('%d.%m.%Y')}")
        else:
            start_date = START_DATE
            print(f"БД пустая, загрузка с {start_date.strftime('%d.%m.%Y')}")

        parser = NeurofondParser(headless=True, fast_mode=True)
        try:
            if not parser.login(EMAIL, PASSWORD):
                return {"status": "error", "message": "Авторизация не удалась"}

            transactions = parser.parse_transactions(start_date)

            if not transactions:
                print("Новых транзакций нет")
                db_manager.set_metadata("last_daily_update", datetime.now().isoformat())
                return {"status": "ok", "saved": 0}

            saved = db_manager.save_transactions(transactions)
            db_manager.set_metadata("last_daily_update", datetime.now().isoformat())
            print(f"Сохранено новых: {saved}")
            return {"status": "ok", "saved": saved}

        except Exception as e:
            print(f"Ошибка: {e}")
            return {"status": "error", "message": str(e)}
        finally:
            parser.close()
