"""调度器模块"""
from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.executors.pool import ThreadPoolExecutor
from apscheduler.events import EVENT_JOB_EXECUTED, EVENT_JOB_ERROR

from src.utils.logger import get_logger

logger = get_logger(__name__)


class Scheduler:
    """调度器"""

    def __init__(self, db_url: str = None):
        from src.config import CONFIG
        self.db_url = db_url or CONFIG.scheduler.db_url or CONFIG.database.url
        self._scheduler = None
        self._jobs = {}

    def start(self):
        """启动调度器"""
        from src.config import CONFIG

        jobstores = {
            'default': SQLAlchemyJobStore(url=self.db_url)
        }
        executors = {
            'default': ThreadPoolExecutor(CONFIG.thread_pool.max_size)
        }
        job_defaults = {
            'coalesce': False,
            'max_instances': CONFIG.scheduler.max_instances,
            'misfire_grace_time': CONFIG.scheduler.misfire_grace_time
        }

        self._scheduler = BackgroundScheduler(
            jobstores=jobstores,
            executors=executors,
            job_defaults=job_defaults
        )

        self._scheduler.add_listener(
            self._job_executed,
            EVENT_JOB_EXECUTED | EVENT_JOB_ERROR
        )

        self._scheduler.start()
        logger.info("Scheduler started")

    def stop(self):
        """停止调度器"""
        if self._scheduler:
            self._scheduler.shutdown()
            logger.info("Scheduler stopped")

    def add_job(self, job_id: str, func, trigger: str, **kwargs):
        """添加任务"""
        if not self._scheduler:
            raise RuntimeError("Scheduler not started")

        job = self._scheduler.add_job(
            func,
            trigger=trigger,
            id=job_id,
            replace_existing=True,
            **kwargs
        )
        self._jobs[job_id] = job
        logger.info(f"Job {job_id} added")
        return job

    def add_cron_job(self, job_id: str, func, hour: int = 16, minute: int = 0, **kwargs):
        """添加定时任务（每天固定时间）"""
        return self.add_job(
            job_id,
            func,
            trigger='cron',
            hour=hour,
            minute=minute,
            **kwargs
        )

    def add_interval_job(self, job_id: str, func, seconds: int = 60, minutes: int = None, hours: int = None, **kwargs):
        """添加间隔任务"""
        # 确保至少有一个时间参数
        if seconds is None and minutes is None and hours is None:
            seconds = 60
        
        # 构建参数字典，只包含非None的参数
        trigger_kwargs = {}
        if seconds is not None:
            trigger_kwargs['seconds'] = seconds
        if minutes is not None:
            trigger_kwargs['minutes'] = minutes
        if hours is not None:
            trigger_kwargs['hours'] = hours
        
        return self.add_job(
            job_id,
            func,
            trigger='interval',
            **trigger_kwargs,
            **kwargs
        )

    def remove_job(self, job_id: str):
        """移除任务"""
        if self._scheduler:
            self._scheduler.remove_job(job_id)
            self._jobs.pop(job_id, None)
            logger.info(f"Job {job_id} removed")

    def get_job(self, job_id: str):
        """获取任务"""
        return self._scheduler.get_job(job_id) if self._scheduler else None

    def list_jobs(self):
        """列出所有任务"""
        return self._scheduler.get_jobs() if self._scheduler else []

    def _job_executed(self, event):
        """任务执行回调"""
        if event.exception:
            logger.error(f"Job {event.job_id} failed: {event.exception}")
        else:
            logger.info(f"Job {event.job_id} executed successfully")

    def pause_job(self, job_id: str):
        """暂停任务"""
        if self._scheduler:
            self._scheduler.pause_job(job_id)

    def resume_job(self, job_id: str):
        """恢复任务"""
        if self._scheduler:
            self._scheduler.resume_job(job_id)

    def run_job(self, job_id: str):
        """立即运行任务"""
        job = self.get_job(job_id)
        if job:
            job.modify(next_run_time=datetime.now())
