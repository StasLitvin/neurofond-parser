from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from datetime import datetime
import logging

from config import DAILY_UPDATE_HOUR, DAILY_UPDATE_MINUTE
from parser import ParserService

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SchedulerService:
    """Планировщик автоматических задач"""

    def __init__(self):
        self.scheduler = BackgroundScheduler(timezone="Europe/Moscow")
        self._setup_jobs()

    def _setup_jobs(self):
        """Настройка задач"""

        self.scheduler.add_job(
            func=self._daily_update_job,
            trigger=CronTrigger(
                hour=DAILY_UPDATE_HOUR,
                minute=DAILY_UPDATE_MINUTE
            ),
            id="daily_update",
            name="Ежедневное обновление транзакций",
            replace_existing=True
        )

        logger.info(
            f"Задача ежедневного обновления: {DAILY_UPDATE_HOUR:02d}:{DAILY_UPDATE_MINUTE:02d}"
        )

    def _daily_update_job(self):
        """Задача ежедневного обновления"""
        logger.info("Запуск ежедневного обновления...")
        try:
            result = ParserService.daily_update()
            logger.info(f"Результат: {result}")
        except Exception as e:
            logger.error(f"Ошибка обновления: {e}")

    def start(self):
        """Запуск планировщика"""
        if not self.scheduler.running:
            self.scheduler.start()
            logger.info("Планировщик запущен")

    def stop(self):
        """Остановка планировщика"""
        if self.scheduler.running:
            self.scheduler.shutdown()
            logger.info("Планировщик остановлен")

    def get_jobs(self) -> list:
        """Список задач"""
        jobs = []
        for job in self.scheduler.get_jobs():
            jobs.append({
                "id": job.id,
                "name": job.name,
                "next_run": job.next_run_time.isoformat() if job.next_run_time else None
            })
        return jobs

    def run_now(self, job_id: str = "daily_update"):
        """Запустить задачу немедленно"""
        job = self.scheduler.get_job(job_id)
        if job:
            job.func()
            return True
        return False

scheduler_service = SchedulerService()
