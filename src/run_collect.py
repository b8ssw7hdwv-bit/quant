"""采集任务示例"""
from src.config import CONFIG
from src.run_scheduler import build_collector_config
from src.collect.collector import Collector


def main():
    for collect in CONFIG.get_enabled_collects():
        collector = Collector(build_collector_config(collect))
        collector.execute(collect.name)


if __name__ == "__main__":
    main()
