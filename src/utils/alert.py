"""
告警模块

提供简单的告警机制，支持：
- 任务失败告警
- 执行超时告警
- 自定义告警规则
- 多种告警方式（日志、文件、回调函数）
"""
import json
import time
from datetime import datetime
from typing import Dict, List, Optional, Callable, Any
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
import threading

from .logger import get_logger, StructuredLog

logger = get_logger("alert")


class AlertLevel(str, Enum):
    """告警级别"""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class AlertType(str, Enum):
    """告警类型"""
    TASK_FAILED = "task_failed"
    TASK_TIMEOUT = "task_timeout"
    SYSTEM_ERROR = "system_error"
    CUSTOM = "custom"


@dataclass
class AlertRecord:
    """告警记录"""
    alert_id: str
    alert_type: AlertType
    level: AlertLevel
    message: str
    timestamp: datetime
    task_name: Optional[str] = None
    task_id: Optional[str] = None
    details: Dict[str, Any] = field(default_factory=dict)
    acknowledged: bool = False
    
    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "alert_id": self.alert_id,
            "alert_type": self.alert_type.value,
            "level": self.level.value,
            "message": self.message,
            "timestamp": self.timestamp.isoformat(),
            "task_name": self.task_name,
            "task_id": self.task_id,
            "details": self.details,
            "acknowledged": self.acknowledged,
        }


class AlertRule:
    """告警规则"""
    
    def __init__(
        self,
        name: str,
        alert_type: AlertType,
        level: AlertLevel = AlertLevel.ERROR,
        condition: Callable[[Dict[str, Any]], bool] = None,
        cooldown: int = 300,  # 冷却时间（秒）
        max_alerts: int = 10,  # 最大告警次数
    ):
        """
        初始化告警规则
        
        Args:
            name: 规则名称
            alert_type: 告警类型
            level: 告警级别
            condition: 告警条件函数
            cooldown: 冷却时间（秒）
            max_alerts: 最大告警次数
        """
        self.name = name
        self.alert_type = alert_type
        self.level = level
        self.condition = condition or (lambda x: True)
        self.cooldown = cooldown
        self.max_alerts = max_alerts
        self._alert_count = 0
        self._last_alert_time = 0
        self._lock = threading.Lock()
    
    def should_alert(self, data: Dict[str, Any]) -> bool:
        """
        检查是否应该触发告警
        
        Args:
            data: 告警数据
            
        Returns:
            bool: 是否应该触发告警
        """
        with self._lock:
            # 检查告警次数
            if self._alert_count >= self.max_alerts:
                return False
            
            # 检查冷却时间
            current_time = time.time()
            if current_time - self._last_alert_time < self.cooldown:
                return False
            
            # 检查条件
            if not self.condition(data):
                return False
            
            # 更新状态
            self._alert_count += 1
            self._last_alert_time = current_time
            
            return True
    
    def reset(self):
        """重置告警计数"""
        with self._lock:
            self._alert_count = 0
            self._last_alert_time = 0


class AlertManager:
    """告警管理器"""
    
    def __init__(
        self,
        alert_dir: str = "alerts",
        max_history: int = 1000,
        enable_console: bool = True,
        enable_file: bool = True,
    ):
        """
        初始化告警管理器
        
        Args:
            alert_dir: 告警文件目录
            max_history: 最大历史记录数
            enable_console: 是否启用控制台告警
            enable_file: 是否启用文件告警
        """
        self.alert_dir = Path(alert_dir)
        self.max_history = max_history
        self.enable_console = enable_console
        self.enable_file = enable_file
        
        self._alerts: List[AlertRecord] = []
        self._rules: Dict[str, AlertRule] = {}
        self._callbacks: List[Callable[[AlertRecord], None]] = []
        self._lock = threading.Lock()
        
        # 确保告警目录存在
        self.alert_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"告警管理器已初始化 | 目录: {self.alert_dir}")
    
    def add_rule(self, rule: AlertRule):
        """
        添加告警规则
        
        Args:
            rule: 告警规则
        """
        self._rules[rule.name] = rule
        logger.info(f"告警规则已添加: {rule.name}")
    
    def remove_rule(self, rule_name: str):
        """
        移除告警规则
        
        Args:
            rule_name: 规则名称
        """
        if rule_name in self._rules:
            del self._rules[rule_name]
            logger.info(f"告警规则已移除: {rule_name}")
    
    def add_callback(self, callback: Callable[[AlertRecord], None]):
        """
        添加告警回调函数
        
        Args:
            callback: 回调函数，接收AlertRecord参数
        """
        self._callbacks.append(callback)
        logger.info("告警回调函数已添加")
    
    def send_alert(
        self,
        alert_type: AlertType,
        level: AlertLevel,
        message: str,
        task_name: str = None,
        task_id: str = None,
        details: Dict[str, Any] = None,
        skip_rules: bool = False,
    ) -> Optional[AlertRecord]:
        """
        发送告警
        
        Args:
            alert_type: 告警类型
            level: 告警级别
            message: 告警消息
            task_name: 任务名称
            task_id: 任务ID
            details: 详细信息
            skip_rules: 是否跳过规则检查
            
        Returns:
            AlertRecord: 告警记录（如果触发告警）
        """
        # 检查规则
        if not skip_rules:
            data = {
                "alert_type": alert_type,
                "level": level,
                "message": message,
                "task_name": task_name,
                "task_id": task_id,
                "details": details or {},
            }
            
            # 检查是否有规则匹配
            should_alert = False
            for rule in self._rules.values():
                if rule.alert_type == alert_type and rule.should_alert(data):
                    should_alert = True
                    level = rule.level
                    break
            
            if not should_alert and self._rules:
                return None
        
        # 创建告警记录
        alert_id = f"{alert_type.value}_{datetime.now().strftime('%Y%m%d%H%M%S')}_{id(message)}"
        alert = AlertRecord(
            alert_id=alert_id,
            alert_type=alert_type,
            level=level,
            message=message,
            timestamp=datetime.now(),
            task_name=task_name,
            task_id=task_id,
            details=details or {},
        )
        
        with self._lock:
            self._alerts.append(alert)
            if len(self._alerts) > self.max_history:
                self._alerts.pop(0)
        
        # 发送告警
        self._dispatch_alert(alert)
        
        return alert
    
    def _dispatch_alert(self, alert: AlertRecord):
        """
        分发告警
        
        Args:
            alert: 告警记录
        """
        # 控制台告警
        if self.enable_console:
            self._console_alert(alert)
        
        # 文件告警
        if self.enable_file:
            self._file_alert(alert)
        
        # 回调函数
        for callback in self._callbacks:
            try:
                callback(alert)
            except Exception as e:
                logger.error(f"告警回调执行失败: {e}")
    
    def _console_alert(self, alert: AlertRecord):
        """控制台告警"""
        log_message = f"[告警] {alert.alert_type.value} | {alert.level.value.upper()} | {alert.message}"
        
        if alert.task_name:
            log_message += f" | 任务: {alert.task_name}"
        if alert.task_id:
            log_message += f" | ID: {alert.task_id}"
        
        if alert.level == AlertLevel.CRITICAL:
            logger.critical(log_message)
        elif alert.level == AlertLevel.ERROR:
            logger.error(log_message)
        elif alert.level == AlertLevel.WARNING:
            logger.warning(log_message)
        else:
            logger.info(log_message)
    
    def _file_alert(self, alert: AlertRecord):
        """文件告警"""
        try:
            # 按日期分文件
            date_str = alert.timestamp.strftime("%Y%m%d")
            alert_file = self.alert_dir / f"alerts_{date_str}.json"
            
            # 读取现有记录
            records = []
            if alert_file.exists():
                with open(alert_file, 'r', encoding='utf-8') as f:
                    try:
                        records = json.load(f)
                    except json.JSONDecodeError:
                        records = []
            
            # 添加新记录
            records.append(alert.to_dict())
            
            # 写入文件
            with open(alert_file, 'w', encoding='utf-8') as f:
                json.dump(records, f, ensure_ascii=False, indent=2)
        
        except Exception as e:
            logger.error(f"告警文件写入失败: {e}")
    
    def task_failed(
        self,
        task_name: str,
        task_id: str,
        error_message: str,
        details: Dict[str, Any] = None,
    ) -> Optional[AlertRecord]:
        """
        任务失败告警
        
        Args:
            task_name: 任务名称
            task_id: 任务ID
            error_message: 错误信息
            details: 详细信息
            
        Returns:
            AlertRecord: 告警记录
        """
        return self.send_alert(
            alert_type=AlertType.TASK_FAILED,
            level=AlertLevel.ERROR,
            message=f"任务执行失败: {error_message}",
            task_name=task_name,
            task_id=task_id,
            details=details,
        )
    
    def task_timeout(
        self,
        task_name: str,
        task_id: str,
        timeout: float,
        details: Dict[str, Any] = None,
    ) -> Optional[AlertRecord]:
        """
        任务超时告警
        
        Args:
            task_name: 任务名称
            task_id: 任务ID
            timeout: 超时时间（秒）
            details: 详细信息
            
        Returns:
            AlertRecord: 告警记录
        """
        return self.send_alert(
            alert_type=AlertType.TASK_TIMEOUT,
            level=AlertLevel.WARNING,
            message=f"任务执行超时: {timeout:.1f}秒",
            task_name=task_name,
            task_id=task_id,
            details=details,
        )
    
    def system_error(
        self,
        error_message: str,
        details: Dict[str, Any] = None,
    ) -> Optional[AlertRecord]:
        """
        系统错误告警
        
        Args:
            error_message: 错误信息
            details: 详细信息
            
        Returns:
            AlertRecord: 告警记录
        """
        return self.send_alert(
            alert_type=AlertType.SYSTEM_ERROR,
            level=AlertLevel.CRITICAL,
            message=f"系统错误: {error_message}",
            details=details,
        )
    
    def get_alerts(
        self,
        alert_type: AlertType = None,
        level: AlertLevel = None,
        acknowledged: bool = None,
        limit: int = 100,
    ) -> List[AlertRecord]:
        """
        获取告警记录
        
        Args:
            alert_type: 告警类型
            level: 告警级别
            acknowledged: 是否已确认
            limit: 返回记录数限制
            
        Returns:
            List[AlertRecord]: 告警记录列表
        """
        with self._lock:
            alerts = self._alerts.copy()
        
        # 过滤
        if alert_type:
            alerts = [a for a in alerts if a.alert_type == alert_type]
        if level:
            alerts = [a for a in alerts if a.level == level]
        if acknowledged is not None:
            alerts = [a for a in alerts if a.acknowledged == acknowledged]
        
        return alerts[-limit:]
    
    def acknowledge_alert(self, alert_id: str):
        """
        确认告警
        
        Args:
            alert_id: 告警ID
        """
        with self._lock:
            for alert in self._alerts:
                if alert.alert_id == alert_id:
                    alert.acknowledged = True
                    logger.info(f"告警已确认: {alert_id}")
                    return
        
        logger.warning(f"告警未找到: {alert_id}")
    
    def get_summary(self) -> dict:
        """获取告警摘要"""
        with self._lock:
            total_alerts = len(self._alerts)
            unacknowledged = len([a for a in self._alerts if not a.acknowledged])
            
            # 按级别统计
            level_counts = {}
            for alert in self._alerts:
                level = alert.level.value
                level_counts[level] = level_counts.get(level, 0) + 1
            
            # 按类型统计
            type_counts = {}
            for alert in self._alerts:
                alert_type = alert.alert_type.value
                type_counts[alert_type] = type_counts.get(alert_type, 0) + 1
            
            return {
                "total_alerts": total_alerts,
                "unacknowledged": unacknowledged,
                "level_counts": level_counts,
                "type_counts": type_counts,
                "rules_count": len(self._rules),
                "callbacks_count": len(self._callbacks),
            }
    
    def clear_history(self):
        """清除历史记录"""
        with self._lock:
            self._alerts.clear()
        logger.info("告警历史记录已清除")
    
    def reset_rules(self):
        """重置所有规则的计数"""
        for rule in self._rules.values():
            rule.reset()
        logger.info("告警规则已重置")


# 全局告警管理器实例
_global_alert_manager: Optional[AlertManager] = None


def get_global_alert_manager() -> Optional[AlertManager]:
    """获取全局告警管理器"""
    return _global_alert_manager


def set_global_alert_manager(manager: AlertManager):
    """设置全局告警管理器"""
    global _global_alert_manager
    _global_alert_manager = manager
    logger.info("全局告警管理器已设置")


def init_global_alert_manager(
    alert_dir: str = "alerts",
    max_history: int = 1000,
    enable_console: bool = True,
    enable_file: bool = True,
) -> AlertManager:
    """
    初始化全局告警管理器
    
    Args:
        alert_dir: 告警文件目录
        max_history: 最大历史记录数
        enable_console: 是否启用控制台告警
        enable_file: 是否启用文件告警
        
    Returns:
        AlertManager: 告警管理器实例
    """
    global _global_alert_manager
    _global_alert_manager = AlertManager(
        alert_dir=alert_dir,
        max_history=max_history,
        enable_console=enable_console,
        enable_file=enable_file,
    )
    return _global_alert_manager
