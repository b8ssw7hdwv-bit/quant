"""采集任务示例"""
from src.config import CONFIG
from src.run_scheduler import build_collector_config
from src.collect.collector import Collector
from src.utils.logger import setup_logging, get_logger

# 配置日志系统
setup_logging(
    level="INFO",
    log_dir="logs",
    rotation="00:00",  # 每天午夜轮转
    retention="30 days"  # 保留30天
)

logger = get_logger(__name__)


def main():
    enabled_collects = CONFIG.get_enabled_collects()
    logger.info("Found %s enabled tasks", len(enabled_collects))
    
    for collect in enabled_collects:
        logger.info("Starting collection: %s", collect.name)
        collector = Collector(build_collector_config(collect))
        result = collector.execute(collect.name)
        logger.info("Collection %s result: %s", collect.name, result)


if __name__ == "__main__":
    main()
