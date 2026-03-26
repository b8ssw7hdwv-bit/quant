"""
告警模块测试
"""
import pytest
import time
import json
from datetime import datetime
from pathlib import Path
from src.utils.alert import (
    AlertManager, AlertRule, AlertRecord, AlertLevel, AlertType,
    init_global_alert_manager, get_global_alert_manager
)


class TestAlertLevel:
    """测试告警级别枚举"""
    
    def test_enum_values(self):
        """测试枚举值"""
        assert AlertLevel.INFO == "info"
        assert AlertLevel.WARNING == "warning"
        assert AlertLevel.ERROR == "error"
        assert AlertLevel.CRITICAL == "critical"


class TestAlertType:
    """测试告警类型枚举"""
    
    def test_enum_values(self):
        """测试枚举值"""
        assert AlertType.TASK_FAILED == "task_failed"
        assert AlertType.TASK_TIMEOUT == "task_timeout"
        assert AlertType.SYSTEM_ERROR == "system_error"
        assert AlertType.CUSTOM == "custom"


class TestAlertRecord:
    """测试告警记录类"""
    
    def test_to_dict(self):
        """测试转换为字典"""
        record = AlertRecord(
            alert_id="test_001",
            alert_type=AlertType.TASK_FAILED,
            level=AlertLevel.ERROR,
            message="Test message",
            timestamp=datetime.now(),
            task_name="test_task",
            task_id="task_001",
            details={"key": "value"},
            acknowledged=True
        )
        
        data = record.to_dict()
        assert data["alert_id"] == "test_001"
        assert data["alert_type"] == "task_failed"
        assert data["level"] == "error"
        assert data["message"] == "Test message"
        assert data["task_name"] == "test_task"
        assert data["task_id"] == "task_001"
        assert data["details"] == {"key": "value"}
        assert data["acknowledged"] is True


class TestAlertRule:
    """测试告警规则类"""
    
    def test_init(self):
        """测试初始化"""
        rule = AlertRule(
            name="test_rule",
            alert_type=AlertType.TASK_FAILED,
            level=AlertLevel.ERROR,
            cooldown=300,
            max_alerts=10
        )
        assert rule.name == "test_rule"
        assert rule.alert_type == AlertType.TASK_FAILED
        assert rule.level == AlertLevel.ERROR
        assert rule.cooldown == 300
        assert rule.max_alerts == 10
    
    def test_should_alert_first_time(self):
        """测试首次触发告警"""
        rule = AlertRule(
            name="test_rule",
            alert_type=AlertType.TASK_FAILED,
            cooldown=300,
            max_alerts=10
        )
        
        data = {"message": "test"}
        assert rule.should_alert(data) is True
    
    def test_should_alert_cooldown(self):
        """测试冷却时间"""
        rule = AlertRule(
            name="test_rule",
            alert_type=AlertType.TASK_FAILED,
            cooldown=300,
            max_alerts=10
        )
        
        data = {"message": "test"}
        # 第一次触发
        assert rule.should_alert(data) is True
        # 冷却时间内再次触发
        assert rule.should_alert(data) is False
    
    def test_should_alert_max_alerts(self):
        """测试最大告警次数"""
        rule = AlertRule(
            name="test_rule",
            alert_type=AlertType.TASK_FAILED,
            cooldown=0,  # 无冷却时间
            max_alerts=2
        )
        
        data = {"message": "test"}
        assert rule.should_alert(data) is True
        assert rule.should_alert(data) is True
        assert rule.should_alert(data) is False  # 超过最大次数
    
    def test_should_alert_with_condition(self):
        """测试带条件的告警"""
        rule = AlertRule(
            name="test_rule",
            alert_type=AlertType.TASK_FAILED,
            condition=lambda d: d.get("severity") == "high"
        )
        
        # 条件满足
        assert rule.should_alert({"severity": "high"}) is True
        # 条件不满足
        assert rule.should_alert({"severity": "low"}) is False
    
    def test_reset(self):
        """测试重置规则"""
        rule = AlertRule(
            name="test_rule",
            alert_type=AlertType.TASK_FAILED,
            max_alerts=1
        )
        
        data = {"message": "test"}
        assert rule.should_alert(data) is True
        assert rule.should_alert(data) is False  # 超过最大次数
        
        rule.reset()
        assert rule.should_alert(data) is True  # 重置后可以再次触发


class TestAlertManager:
    """测试告警管理器"""
    
    def test_init(self, tmp_path):
        """测试初始化"""
        alert_dir = tmp_path / "alerts"
        manager = AlertManager(
            alert_dir=str(alert_dir),
            max_history=500,
            enable_console=True,
            enable_file=True
        )
        assert manager.max_history == 500
        assert manager.enable_console is True
        assert manager.enable_file is True
        assert manager.alert_dir.exists()
    
    def test_add_rule(self):
        """测试添加规则"""
        manager = AlertManager(enable_console=False, enable_file=False)
        rule = AlertRule(
            name="test_rule",
            alert_type=AlertType.TASK_FAILED
        )
        manager.add_rule(rule)
        assert "test_rule" in manager._rules
    
    def test_remove_rule(self):
        """测试移除规则"""
        manager = AlertManager(enable_console=False, enable_file=False)
        rule = AlertRule(
            name="test_rule",
            alert_type=AlertType.TASK_FAILED
        )
        manager.add_rule(rule)
        assert "test_rule" in manager._rules
        
        manager.remove_rule("test_rule")
        assert "test_rule" not in manager._rules
    
    def test_send_alert_no_rules(self):
        """测试无规则时发送告警"""
        manager = AlertManager(enable_console=False, enable_file=False)
        
        alert = manager.send_alert(
            alert_type=AlertType.TASK_FAILED,
            level=AlertLevel.ERROR,
            message="Test message",
            task_name="test_task",
            task_id="task_001"
        )
        
        assert alert is not None
        assert alert.alert_type == AlertType.TASK_FAILED
        assert alert.level == AlertLevel.ERROR
        assert alert.message == "Test message"
    
    def test_send_alert_with_rules(self):
        """测试有规则时发送告警"""
        manager = AlertManager(enable_console=False, enable_file=False)
        rule = AlertRule(
            name="test_rule",
            alert_type=AlertType.TASK_FAILED,
            max_alerts=1
        )
        manager.add_rule(rule)
        
        # 第一次触发
        alert1 = manager.send_alert(
            alert_type=AlertType.TASK_FAILED,
            level=AlertLevel.ERROR,
            message="Test message 1"
        )
        assert alert1 is not None
        
        # 第二次触发（超过最大次数）
        alert2 = manager.send_alert(
            alert_type=AlertType.TASK_FAILED,
            level=AlertLevel.ERROR,
            message="Test message 2"
        )
        assert alert2 is None
    
    def test_task_failed(self):
        """测试任务失败告警"""
        manager = AlertManager(enable_console=False, enable_file=False)
        
        alert = manager.task_failed(
            task_name="test_task",
            task_id="task_001",
            error_message="Test error"
        )
        
        assert alert is not None
        assert alert.alert_type == AlertType.TASK_FAILED
        assert alert.level == AlertLevel.ERROR
        assert alert.task_name == "test_task"
        assert alert.task_id == "task_001"
        assert "Test error" in alert.message
    
    def test_task_timeout(self):
        """测试任务超时告警"""
        manager = AlertManager(enable_console=False, enable_file=False)
        
        alert = manager.task_timeout(
            task_name="test_task",
            task_id="task_001",
            timeout=30.5
        )
        
        assert alert is not None
        assert alert.alert_type == AlertType.TASK_TIMEOUT
        assert alert.level == AlertLevel.WARNING
        assert "30.5" in alert.message
    
    def test_system_error(self):
        """测试系统错误告警"""
        manager = AlertManager(enable_console=False, enable_file=False)
        
        alert = manager.system_error(
            error_message="Critical system error"
        )
        
        assert alert is not None
        assert alert.alert_type == AlertType.SYSTEM_ERROR
        assert alert.level == AlertLevel.CRITICAL
    
    def test_get_alerts(self):
        """测试获取告警记录"""
        manager = AlertManager(enable_console=False, enable_file=False)
        
        # 创建多个告警
        manager.send_alert(
            alert_type=AlertType.TASK_FAILED,
            level=AlertLevel.ERROR,
            message="Error 1"
        )
        manager.send_alert(
            alert_type=AlertType.TASK_TIMEOUT,
            level=AlertLevel.WARNING,
            message="Warning 1"
        )
        
        # 获取所有告警
        all_alerts = manager.get_alerts()
        assert len(all_alerts) == 2
        
        # 按类型过滤
        failed_alerts = manager.get_alerts(alert_type=AlertType.TASK_FAILED)
        assert len(failed_alerts) == 1
        
        # 按级别过滤
        error_alerts = manager.get_alerts(level=AlertLevel.ERROR)
        assert len(error_alerts) == 1
    
    def test_acknowledge_alert(self):
        """测试确认告警"""
        manager = AlertManager(enable_console=False, enable_file=False)
        
        alert = manager.send_alert(
            alert_type=AlertType.TASK_FAILED,
            level=AlertLevel.ERROR,
            message="Test message"
        )
        
        assert alert.acknowledged is False
        
        manager.acknowledge_alert(alert.alert_id)
        
        # 重新获取告警
        alerts = manager.get_alerts()
        assert alerts[0].acknowledged is True
    
    def test_get_summary(self):
        """测试获取告警摘要"""
        manager = AlertManager(enable_console=False, enable_file=False)
        
        manager.send_alert(
            alert_type=AlertType.TASK_FAILED,
            level=AlertLevel.ERROR,
            message="Error 1"
        )
        manager.send_alert(
            alert_type=AlertType.TASK_TIMEOUT,
            level=AlertLevel.WARNING,
            message="Warning 1"
        )
        
        summary = manager.get_summary()
        assert summary["total_alerts"] == 2
        assert summary["unacknowledged"] == 2
        assert summary["level_counts"]["error"] == 1
        assert summary["level_counts"]["warning"] == 1
        assert summary["type_counts"]["task_failed"] == 1
        assert summary["type_counts"]["task_timeout"] == 1
    
    def test_clear_history(self):
        """测试清除历史记录"""
        manager = AlertManager(enable_console=False, enable_file=False)
        
        manager.send_alert(
            alert_type=AlertType.TASK_FAILED,
            level=AlertLevel.ERROR,
            message="Test message"
        )
        
        assert len(manager.get_alerts()) == 1
        
        manager.clear_history()
        
        assert len(manager.get_alerts()) == 0
    
    def test_file_alert(self, tmp_path):
        """测试文件告警"""
        alert_dir = tmp_path / "alerts"
        manager = AlertManager(
            alert_dir=str(alert_dir),
            enable_console=False,
            enable_file=True
        )
        
        manager.send_alert(
            alert_type=AlertType.TASK_FAILED,
            level=AlertLevel.ERROR,
            message="Test message"
        )
        
        # 检查文件是否创建
        date_str = datetime.now().strftime("%Y%m%d")
        alert_file = alert_dir / f"alerts_{date_str}.json"
        assert alert_file.exists()
        
        # 验证文件内容
        with open(alert_file, 'r') as f:
            records = json.load(f)
            assert len(records) == 1
            assert records[0]["message"] == "Test message"
    
    def test_add_callback(self):
        """测试添加回调函数"""
        manager = AlertManager(enable_console=False, enable_file=False)
        
        callback_called = False
        received_alert = None
        
        def test_callback(alert):
            nonlocal callback_called, received_alert
            callback_called = True
            received_alert = alert
        
        manager.add_callback(test_callback)
        
        alert = manager.send_alert(
            alert_type=AlertType.TASK_FAILED,
            level=AlertLevel.ERROR,
            message="Test message"
        )
        
        assert callback_called is True
        assert received_alert is not None
        assert received_alert.message == "Test message"


class TestGlobalAlertManager:
    """测试全局告警管理器"""
    
    def test_init_global_alert_manager(self, tmp_path):
        """测试初始化全局告警管理器"""
        alert_dir = tmp_path / "alerts"
        manager = init_global_alert_manager(
            alert_dir=str(alert_dir),
            max_history=500
        )
        assert manager is not None
        assert manager.max_history == 500
        
        # 检查全局实例
        global_manager = get_global_alert_manager()
        assert global_manager is manager
