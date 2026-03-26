import pytest
from pathlib import Path
from src.schedule.scheduler import Scheduler
from src.config import Config

# 测试配置文件路径
TEST_CONFIG_PATH = Path(__file__).parent.parent / "config.yaml"


# 可序列化的测试函数
def test_func():
    pass


class TestScheduler:
    def test_init(self):
        """测试调度器初始化"""
        config = Config.load(TEST_CONFIG_PATH)
        scheduler = Scheduler(config.scheduler.db_url)
        assert scheduler is not None
    
    def test_start_stop(self):
        """测试启动和停止调度器"""
        config = Config.load(TEST_CONFIG_PATH)
        scheduler = Scheduler(config.scheduler.db_url)
        
        # 启动调度器
        scheduler.start()
        
        # 停止调度器
        scheduler.stop()
    
    def test_add_job(self):
        """测试添加任务"""
        config = Config.load(TEST_CONFIG_PATH)
        scheduler = Scheduler(config.scheduler.db_url)
        scheduler.start()
        
        try:
            # 添加任务
            job = scheduler.add_job(
                "test_job",
                test_func,
                "interval",
                seconds=60
            )
            assert job is not None
        finally:
            # 移除任务
            try:
                scheduler.remove_job("test_job")
            except:
                pass
            # 停止调度器
            scheduler.stop()
    
    def test_add_cron_job(self):
        """测试添加定时任务"""
        config = Config.load(TEST_CONFIG_PATH)
        scheduler = Scheduler(config.scheduler.db_url)
        scheduler.start()
        
        try:
            # 添加定时任务
            job = scheduler.add_cron_job(
                "test_cron_job",
                test_func,
                hour=17,
                minute=0
            )
            assert job is not None
        finally:
            # 移除任务
            try:
                scheduler.remove_job("test_cron_job")
            except:
                pass
            # 停止调度器
            scheduler.stop()
    
    def test_add_interval_job(self):
        """测试添加间隔任务"""
        config = Config.load(TEST_CONFIG_PATH)
        scheduler = Scheduler(config.scheduler.db_url)
        scheduler.start()
        
        try:
            # 添加间隔任务
            job = scheduler.add_interval_job(
                "test_interval_job",
                test_func,
                seconds=300
            )
            assert job is not None
        finally:
            # 移除任务
            try:
                scheduler.remove_job("test_interval_job")
            except:
                pass
            # 停止调度器
            scheduler.stop()
    
    def test_get_job(self):
        """测试获取任务"""
        config = Config.load(TEST_CONFIG_PATH)
        scheduler = Scheduler(config.scheduler.db_url)
        scheduler.start()
        
        try:
            # 添加任务
            scheduler.add_job(
                "test_job",
                test_func,
                "interval",
                seconds=60
            )
            
            # 获取任务
            job = scheduler.get_job("test_job")
            assert job is not None
        finally:
            # 移除任务
            try:
                scheduler.remove_job("test_job")
            except:
                pass
            # 停止调度器
            scheduler.stop()
    
    def test_list_jobs(self):
        """测试列出所有任务"""
        config = Config.load(TEST_CONFIG_PATH)
        scheduler = Scheduler(config.scheduler.db_url)
        scheduler.start()
        
        try:
            # 添加任务
            scheduler.add_job(
                "test_job",
                test_func,
                "interval",
                seconds=60
            )
            
            # 列出任务
            jobs = scheduler.list_jobs()
            assert isinstance(jobs, list)
        finally:
            # 移除任务
            try:
                scheduler.remove_job("test_job")
            except:
                pass
            # 停止调度器
            scheduler.stop()
    
    def test_pause_resume_job(self):
        """测试暂停和恢复任务"""
        config = Config.load(TEST_CONFIG_PATH)
        scheduler = Scheduler(config.scheduler.db_url)
        scheduler.start()
        
        try:
            # 添加任务
            scheduler.add_job(
                "test_job",
                test_func,
                "interval",
                seconds=60
            )
            
            # 暂停任务
            scheduler.pause_job("test_job")
            
            # 恢复任务
            scheduler.resume_job("test_job")
        finally:
            # 移除任务
            try:
                scheduler.remove_job("test_job")
            except:
                pass
            # 停止调度器
            scheduler.stop()
    
    def test_run_job(self):
        """测试立即运行任务"""
        config = Config.load(TEST_CONFIG_PATH)
        scheduler = Scheduler(config.scheduler.db_url)
        scheduler.start()
        
        try:
            # 添加任务
            scheduler.add_job(
                "test_job",
                test_func,
                "interval",
                seconds=60
            )
            
            # 立即运行任务
            scheduler.run_job("test_job")
        finally:
            # 移除任务
            try:
                scheduler.remove_job("test_job")
            except:
                pass
            # 停止调度器
            scheduler.stop()
