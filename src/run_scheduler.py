"""调度器入口程序"""
import logging
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import CONFIG
from src.collect.collector import Collector
from src.schedule.scheduler import Scheduler

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def run_collect_job(task_name):
    """执行采集任务的入口函数（设计文档 v2）"""
    import os
    PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    logger.info(f"Starting job: {task_name}")

    from src.config import CONFIG
    collect = None
    for c in CONFIG.get_enabled_collects():
        if c.name == task_name:
            collect = c
            break

    if not collect:
        logger.error(f"Task {task_name} not found in configs")
        return

    db_config = {
        "host": CONFIG.database.host,
        "port": CONFIG.database.port,
        "database": CONFIG.database.database,
        "user": CONFIG.database.user,
        "password": CONFIG.database.password
    }

    collector = Collector({
        "name": task_name,
        "mode": collect.mode,
        "async_mode": collect.async_mode,
        "work_dir": os.path.join(PROJECT_ROOT, CONFIG.work_dir),
        "poll_interval": collect.poll_interval,
        "strategy": collect.strategy,
        "database": db_config,
        "reader": {
            "source": collect.reader.source,
            "type": collect.reader.type,
            "mock_mode": collect.reader.mock_mode,
            "mock_data_dir": os.path.join(PROJECT_ROOT, collect.reader.mock_data_dir),
            "interval": collect.reader.interval,
            "config": collect.reader.config
        },
        "mapper": {
            "type": collect.mapper.type,
            "enable": collect.mapper.enable
        },
        "writer": {
            "type": collect.writer.type,
            "table_name": collect.writer.table_name
        }
    })

    result = collector.execute(task_name)

    logger.info(f"Job result: {result}")

    if result.get("error"):
        logger.error(f"Job {task_name} failed: {result.get('error')}")
    else:
        logger.info(f"Job {task_name} completed: {result.get('success', 0)} success, {result.get('failed', 0)} failed")


def main():
    logger.info("Initializing scheduler...")

    from src.run_scheduler import run_collect_job

    scheduler = Scheduler()
    scheduler.start()

    enabled_collects = CONFIG.get_enabled_collects()
    logger.info(f"Found {len(enabled_collects)} enabled tasks")

    for collect in enabled_collects:
        if collect.cron:
            import re
            m = re.match(r'(\d+)\s+(\d+)\s+\*\s+\*\s+\*', collect.cron)
            if m:
                minute, hour = int(m.group(1)), int(m.group(2))
                scheduler.add_cron_job(
                    collect.name,
                    run_collect_job,
                    args=(collect.name,),
                    hour=hour,
                    minute=minute
                )
                logger.info(f"Added cron job: {collect.name} at {hour:02d}:{minute:02d}")

    logger.info(f"Scheduler started with {len(enabled_collects)} jobs")

    try:
        import time
        while True:
            time.sleep(60)
            jobs = scheduler.list_jobs()
            logger.info(f"Active jobs: {len(jobs)}")
    except KeyboardInterrupt:
        logger.info("Shutting down scheduler...")
        scheduler.stop()


if __name__ == "__main__":
    main()
