"""调度器入口程序"""
import logging
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.collect.collector import Collector
from src.config import CONFIG
from src.schedule.scheduler import Scheduler

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def build_collector_config(collect) -> dict:
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return {
        "name": collect.name,
        "mode": collect.mode,
        "async_mode": collect.async_mode,
        "work_dir": os.path.join(project_root, CONFIG.work_dir),
        "poll_interval": collect.poll_interval,
        "process_dir": os.path.join(project_root, collect.process_dir) if collect.process_dir else "",
        "max_retries": collect.reader.retry_count if collect.reader else 3,
        "thread_pool": {
            "core_size": CONFIG.thread_pool.core_size,
            "max_size": CONFIG.thread_pool.max_size,
            "queue_capacity": CONFIG.thread_pool.queue_capacity,
            "keep_alive": CONFIG.thread_pool.keep_alive,
            "thread_name_prefix": CONFIG.thread_pool.thread_name_prefix,
            "rejected_policy": CONFIG.thread_pool.rejected_policy,
        },
        "strategy": collect.strategy,
        "database": {
            "host": CONFIG.database.host,
            "port": CONFIG.database.port,
            "database": CONFIG.database.database,
            "user": CONFIG.database.user,
            "password": CONFIG.database.password,
        },
        "reader": {
            "source": collect.reader.source,
            "type": collect.reader.type,
            "enable": collect.reader.enable,
            "mock_mode": collect.reader.mock_mode,
            "mock_data_dir": os.path.join(project_root, collect.reader.mock_data_dir),
            "interval": collect.reader.interval,
            "retry_count": collect.reader.retry_count,
            "retry_delay": collect.reader.retry_delay,
            "config": collect.reader.config,
            **collect.reader.config,
        },
        "mapper": {
            "type": collect.mapper.type,
            "enable": collect.mapper.enable,
            "field_mapping": collect.mapper.field_mapping,
            "type_converters": collect.mapper.type_converters,
            "default_values": collect.mapper.default_values,
        },
        "writer": {
            "type": collect.writer.type,
            "table_name": collect.writer.table_name,
            "batch_size": collect.writer.batch_size,
        },
    }


def run_collect_job(task_name):
    logger.info("Starting job: %s", task_name)
    collect = CONFIG.get_collect(task_name)
    if not collect:
        logger.error("Task %s not found in configs", task_name)
        return

    collector = Collector(build_collector_config(collect))
    result = collector.execute(task_name)
    logger.info("Job %s result: %s", task_name, result)


def main():
    logger.info("Initializing scheduler...")
    scheduler = Scheduler()
    scheduler.start()

    enabled_collects = CONFIG.get_enabled_collects()
    logger.info("Found %s enabled tasks", len(enabled_collects))

    for collect in enabled_collects:
        if collect.once_on_startup:
            run_collect_job(collect.name)

        if collect.cron:
            import re

            match = re.match(r"(\d+)\s+(\d+)\s+\*\s+\*\s+\*", collect.cron)
            if match:
                minute, hour = int(match.group(1)), int(match.group(2))
                scheduler.add_cron_job(
                    collect.name,
                    run_collect_job,
                    args=(collect.name,),
                    hour=hour,
                    minute=minute,
                )
                logger.info("Added cron job: %s at %02d:%02d", collect.name, hour, minute)

    logger.info("Scheduler started with %s active jobs", len(scheduler.list_jobs()))

    try:
        import time

        while True:
            time.sleep(60)
    except KeyboardInterrupt:
        logger.info("Shutting down scheduler...")
        scheduler.stop()


if __name__ == "__main__":
    main()
