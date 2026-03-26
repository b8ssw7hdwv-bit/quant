"""调度器入口程序"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.collect.collector import Collector
from src.config import CONFIG
from src.schedule.scheduler import Scheduler
from src.utils.logger import setup_logging, get_logger

# 配置日志系统
setup_logging(
    level="INFO",
    log_dir="logs",
    rotation="00:00",  # 每天午夜轮转
    retention="30 days"  # 保留30天
)

logger = get_logger(__name__)


def build_collector_config(collect) -> dict:
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    config = collect.to_collector_dict(CONFIG.database, os.path.join(project_root, CONFIG.work_dir))
    config["process_dir"] = os.path.join(project_root, collect.process_dir) if collect.process_dir else ""

    if CONFIG.thread_pool:
        config["thread_pool"] = {
            "core_size": CONFIG.thread_pool.core_size,
            "max_size": CONFIG.thread_pool.max_size,
            "queue_capacity": CONFIG.thread_pool.queue_capacity,
            "keep_alive": CONFIG.thread_pool.keep_alive,
            "thread_name_prefix": CONFIG.thread_pool.thread_name_prefix,
            "rejected_policy": CONFIG.thread_pool.rejected_policy,
        }

    reader_config = config.get("reader", {})
    if reader_config.get("mock_data_dir"):
        reader_config["mock_data_dir"] = os.path.join(project_root, reader_config["mock_data_dir"])

    retry_cfg = None
    if collect.reader and collect.reader.retry:
        retry_cfg = collect.reader.retry
    elif CONFIG.retry:
        retry_cfg = CONFIG.retry
    if retry_cfg:
        reader_config["retry"] = {
            "max_retries": retry_cfg.max_retries,
            "delay": retry_cfg.delay,
            "backoff_factor": retry_cfg.backoff_factor,
            "max_delay": retry_cfg.max_delay,
        }
        config["max_retries"] = retry_cfg.max_retries
    else:
        config["max_retries"] = 3

    rate_limit_cfg = None
    if collect.reader and collect.reader.rate_limit:
        rate_limit_cfg = collect.reader.rate_limit
    elif CONFIG.rate_limit:
        rate_limit_cfg = CONFIG.rate_limit
    if rate_limit_cfg:
        reader_config["rate_limit"] = {
            "mode": rate_limit_cfg.mode,
            "interval": rate_limit_cfg.interval,
            "window_size": rate_limit_cfg.window_size,
            "max_requests": rate_limit_cfg.max_requests,
        }

    config["reader"] = reader_config
    return config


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
