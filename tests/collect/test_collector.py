import pytest
from src.collect.collector import Collector, CollectorFactory


class TestCollector:
    def test_init(self):
        """测试采集器初始化"""
        # 创建一个最小配置的采集器，不启用reader、mapper、writer
        config = {
            "name": "test_collector",
            "mode": "sync",
            "database": {
                "host": "localhost",
                "port": 5432,
                "database": "quant",
                "user": "martin",
                "password": "passw0rd"
            },
            "reader": {
                "enable": False
            },
            "mapper": {
                "enable": False
            },
            "writer": {
                "enable": False
            }
        }
        collector = Collector(config)
        assert collector is not None
        assert collector.task_name == "test_collector"
        assert collector.mode == "sync"
    
    def test_get_work_dir(self):
        """测试获取工作目录"""
        # 创建一个最小配置的采集器，不启用reader、mapper、writer
        config = {
            "name": "test_collector",
            "mode": "sync",
            "database": {
                "host": "localhost",
                "port": 5432,
                "database": "quant",
                "user": "martin",
                "password": "passw0rd"
            },
            "reader": {
                "enable": False
            },
            "mapper": {
                "enable": False
            },
            "writer": {
                "enable": False
            }
        }
        collector = Collector(config)
        
        work_dir = collector.utils.get_work_dir()
        assert work_dir is not None
        assert isinstance(work_dir, str)
        assert "test_collector" in work_dir


class TestCollectorFactory:
    def test_create(self):
        """测试创建采集器"""
        # 创建一个最小配置，不启用reader、mapper、writer
        config = {
            "name": "test_collector",
            "mode": "sync",
            "database": {
                "host": "localhost",
                "port": 5432,
                "database": "quant",
                "user": "martin",
                "password": "passw0rd"
            },
            "reader": {
                "enable": False
            },
            "mapper": {
                "enable": False
            },
            "writer": {
                "enable": False
            }
        }
        
        # 使用工厂创建采集器
        collector = CollectorFactory.create(config)
        assert collector is not None
        assert isinstance(collector, Collector)
        assert collector.task_name == "test_collector"
