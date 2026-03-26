"""
监控模块测试
"""
import pytest
import time
import json
from datetime import datetime
from src.utils.monitor import (
    TaskMonitor, TaskExecutionRecord, PerformanceMetrics,
    MonitorDecorator, init_global_monitor, get_global_monitor
)


class TestPerformanceMetrics:
    """测试性能指标类"""
    
    def test_init(self):
        """测试初始化"""
        metrics = PerformanceMetrics()
        assert metrics.total_tasks == 0
        assert metrics.successful_tasks == 0
        assert metrics.failed_tasks == 0
        assert metrics.success_rate == 0.0
    
    def test_update_success(self):
        """测试更新成功任务"""
        metrics = PerformanceMetrics()
        metrics.update(duration=1.5, success=True)
        
        assert metrics.total_tasks == 1
        assert metrics.successful_tasks == 1
        assert metrics.failed_tasks == 0
        assert metrics.success_rate == 1.0
        assert metrics.avg_duration == 1.5
        assert metrics.min_duration == 1.5
        assert metrics.max_duration == 1.5
    
    def test_update_failure(self):
        """测试更新失败任务"""
        metrics = PerformanceMetrics()
        metrics.update(duration=2.0, success=False)
        
        assert metrics.total_tasks == 1
        assert metrics.successful_tasks == 0
        assert metrics.failed_tasks == 1
        assert metrics.success_rate == 0.0
    
    def test_update_multiple(self):
        """测试更新多个任务"""
        metrics = PerformanceMetrics()
        metrics.update(duration=1.0, success=True)
        metrics.update(duration=2.0, success=True)
        metrics.update(duration=3.0, success=False)
        
        assert metrics.total_tasks == 3
        assert metrics.successful_tasks == 2
        assert metrics.failed_tasks == 1
        assert metrics.success_rate == 2/3
        assert metrics.avg_duration == 2.0
        assert metrics.min_duration == 1.0
        assert metrics.max_duration == 3.0
    
    def test_to_dict(self):
        """测试转换为字典"""
        metrics = PerformanceMetrics()
        metrics.update(duration=1.5, success=True)
        
        data = metrics.to_dict()
        assert data["total_tasks"] == 1
        assert data["successful_tasks"] == 1
        assert data["failed_tasks"] == 0
        assert data["success_rate"] == "100.00%"


class TestTaskMonitor:
    """测试任务监控器"""
    
    def test_init(self):
        """测试初始化"""
        monitor = TaskMonitor(max_history=500)
        assert monitor.max_history == 500
    
    def test_start_task(self):
        """测试开始任务"""
        monitor = TaskMonitor()
        task_id = monitor.start_task("test_task", extra_data={"param": "value"})
        
        assert task_id is not None
        assert "test_task" in task_id
        
        # 检查运行中的任务
        running_tasks = monitor.get_running_tasks()
        assert len(running_tasks) == 1
        assert running_tasks[0].task_name == "test_task"
    
    def test_end_task_success(self):
        """测试成功结束任务"""
        monitor = TaskMonitor()
        task_id = monitor.start_task("test_task")
        time.sleep(0.01)
        monitor.end_task(task_id, success=True)
        
        # 检查运行中的任务
        running_tasks = monitor.get_running_tasks()
        assert len(running_tasks) == 0
        
        # 检查历史记录
        history = monitor.get_task_history()
        assert len(history) == 1
        assert history[0].status == "success"
        assert history[0].duration > 0
    
    def test_end_task_failure(self):
        """测试失败结束任务"""
        monitor = TaskMonitor()
        task_id = monitor.start_task("test_task")
        time.sleep(0.01)
        monitor.end_task(task_id, success=False, error_message="test error")
        
        # 检查历史记录
        history = monitor.get_task_history()
        assert len(history) == 1
        assert history[0].status == "failed"
        assert history[0].error_message == "test error"
    
    def test_get_task_history_with_filter(self):
        """测试带过滤的历史记录查询"""
        monitor = TaskMonitor()
        
        # 创建多个任务
        task1_id = monitor.start_task("task_type_1")
        monitor.end_task(task1_id, success=True)
        
        task2_id = monitor.start_task("task_type_2")
        monitor.end_task(task2_id, success=True)
        
        # 按任务名称过滤
        history = monitor.get_task_history(task_name="task_type_1")
        assert len(history) == 1
        assert history[0].task_name == "task_type_1"
    
    def test_get_metrics(self):
        """测试获取性能指标"""
        monitor = TaskMonitor()
        
        # 创建多个任务
        task1_id = monitor.start_task("task_type_1")
        monitor.end_task(task1_id, success=True)
        
        task2_id = monitor.start_task("task_type_1")
        monitor.end_task(task2_id, success=False)
        
        task3_id = monitor.start_task("task_type_2")
        monitor.end_task(task3_id, success=True)
        
        # 获取所有指标
        all_metrics = monitor.get_metrics()
        assert "task_type_1" in all_metrics
        assert "task_type_2" in all_metrics
        
        # 获取特定任务指标
        task1_metrics = monitor.get_metrics(task_name="task_type_1")
        assert "task_type_1" in task1_metrics
        assert task1_metrics["task_type_1"].total_tasks == 2
    
    def test_get_summary(self):
        """测试获取监控摘要"""
        monitor = TaskMonitor()
        
        # 创建任务
        task_id = monitor.start_task("test_task")
        monitor.end_task(task_id, success=True)
        
        summary = monitor.get_summary()
        assert summary["running_tasks"] == 0
        assert summary["total_history"] == 1
        assert "overall_metrics" in summary
        assert "task_metrics" in summary
    
    def test_clear_history(self):
        """测试清除历史记录"""
        monitor = TaskMonitor()
        
        # 创建任务
        task_id = monitor.start_task("test_task")
        monitor.end_task(task_id, success=True)
        
        assert len(monitor.get_task_history()) == 1
        
        monitor.clear_history()
        
        assert len(monitor.get_task_history()) == 0
        assert len(monitor.get_metrics()) == 0
    
    def test_export_metrics(self, tmp_path):
        """测试导出指标"""
        monitor = TaskMonitor()
        
        # 创建任务
        task_id = monitor.start_task("test_task")
        monitor.end_task(task_id, success=True)
        
        export_file = tmp_path / "metrics.json"
        monitor.export_metrics(str(export_file))
        
        assert export_file.exists()
        
        # 验证文件内容
        with open(export_file, 'r') as f:
            data = json.load(f)
            assert "total_history" in data
            assert "overall_metrics" in data


class TestMonitorDecorator:
    """测试监控装饰器"""
    
    def test_decorator_success(self):
        """测试装饰器成功场景"""
        monitor = TaskMonitor()
        decorator = MonitorDecorator(monitor, "test_task")
        
        @decorator
        def test_func():
            return "success"
        
        result = test_func()
        assert result == "success"
        
        # 检查历史记录
        history = monitor.get_task_history()
        assert len(history) == 1
        assert history[0].status == "success"
    
    def test_decorator_failure(self):
        """测试装饰器失败场景"""
        monitor = TaskMonitor()
        decorator = MonitorDecorator(monitor, "test_task")
        
        @decorator
        def test_func():
            raise ValueError("test error")
        
        with pytest.raises(ValueError):
            test_func()
        
        # 检查历史记录
        history = monitor.get_task_history()
        assert len(history) == 1
        assert history[0].status == "failed"
    
    def test_decorator_auto_task_name(self):
        """测试装饰器自动获取任务名称"""
        monitor = TaskMonitor()
        decorator = MonitorDecorator(monitor)  # 不提供任务名称
        
        @decorator
        def my_function():
            return "success"
        
        my_function()
        
        # 检查历史记录
        history = monitor.get_task_history()
        assert len(history) == 1
        assert history[0].task_name == "my_function"


class TestGlobalMonitor:
    """测试全局监控器"""
    
    def test_init_global_monitor(self):
        """测试初始化全局监控器"""
        monitor = init_global_monitor(max_history=500)
        assert monitor is not None
        assert monitor.max_history == 500
        
        # 检查全局实例
        global_monitor = get_global_monitor()
        assert global_monitor is monitor
