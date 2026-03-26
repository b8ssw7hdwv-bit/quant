"""采集器实现"""
from datetime import datetime

from .context import ExecutionContext
from .database import Database, PlanDao, StepDao
from .mapper import MapperFactory
from .reader import ReaderFactory
from .writer import WriterFactory
from .collector_executor import CollectorExecutor
from .collector_strategy import CollectorStrategy
from .collector_utils import CollectorUtils
from src.utils.logger import get_logger, log_execution_time, StructuredLog
from src.utils.monitor import TaskMonitor, MonitorDecorator
from src.utils.alert import AlertRule, AlertType, AlertLevel, init_global_alert_manager


logger = get_logger(__name__)

# 全局监控器
_task_monitor = TaskMonitor(max_history=1000)

# 初始化全局告警管理器
_alert_manager = init_global_alert_manager(alert_dir="alerts")

# 为任务失败添加告警规则
_alert_manager.add_rule(
    AlertRule(
        name="task_failure_rule",
        alert_type=AlertType.TASK_FAILED,
        level=AlertLevel.ERROR,
        cooldown=300,  # 5分钟冷却
        max_alerts=10  # 最多10次
    )
)


class CollectorError(Exception):
    """采集器基础异常"""


class Collector:
    """数据采集器 - 基于 StepContext 的执行方式"""

    def __init__(self, config: dict):
        """初始化采集器
        
        Args:
            config: 采集器配置
        """
        if not config:
            raise ValueError("config is required")
        
        # 验证配置
        from src.config import Config, CollectTaskConfig, DatabaseConfig
        
        # 构建临时 CollectTaskConfig 以利用其验证方法
        task_config = CollectTaskConfig.from_dict(config)
        errors = task_config.validate()
        if errors:
            raise ValueError(f"Invalid collector config: {errors}")
        
        # 验证数据库配置
        db_config = DatabaseConfig.from_dict(config.get("database", {}))
        db_errors = db_config.validate()
        if db_errors:
            raise ValueError(f"Invalid database config: {db_errors}")
        
        self.config = config
        self.task_name = config.get("name")
        self.mode = config.get("mode", "sync")
        self.async_mode = config.get("async_mode", "thread_pool")
        self.concurrent = config.get("concurrent", self.mode == "async")
        self.work_dir_root = config.get("work_dir", "work")
        self.poll_interval = config.get("poll_interval", 5)
        self.process_dir = config.get("process_dir", "")
        self.thread_pool = config.get("thread_pool", {})
        self.max_retries = config.get("max_retries", 3)
        self.failure_strategy = config.get("failure_strategy", "skip")  # skip or terminate
        self.max_failures = config.get("max_failures", 10)

        self.strategy = config.get("strategy", {})

        reader_cfg = config.get("reader", {})
        mapper_cfg = config.get("mapper", {})
        writer_cfg = config.get("writer", {})

        self.reader_enabled = reader_cfg.get("enable", True)
        self.mapper_enabled = mapper_cfg.get("enable", True)
        self.writer_enabled = writer_cfg.get("enable", True)

        # 只有当 reader 启用时，才要求提供 source
        if self.reader_enabled:
            self.source = reader_cfg.get("source", "")
            if not self.source:
                raise ValueError("reader source is required")
        else:
            self.source = ""

        db_cfg = config.get("database", {})
        writer_cfg_with_db = {**writer_cfg, **db_cfg}

        self._db = Database(db_cfg)
        self._plan_dao = PlanDao(self._db)
        self._step_dao = StepDao(self._db)

        # 只有当 reader 启用时，才创建 reader 实例
        if self.reader_enabled:
            self.reader = ReaderFactory.get(self.source, reader_cfg.get("type", ""), reader_cfg)
            if not self.reader:
                raise ValueError(f"Failed to create reader for source: {self.source}")
        else:
            self.reader = None
        
        # 只有当 mapper 启用时，才创建 mapper 实例
        if self.mapper_enabled:
            self.mapper = MapperFactory.get(mapper_cfg.get("type", ""), mapper_cfg)
            if not self.mapper:
                raise ValueError(f"Failed to create mapper for type: {mapper_cfg.get('type', '')}")
        else:
            self.mapper = None
        
        # 只有当 writer 启用时，才创建 writer 实例
        if self.writer_enabled:
            self.writer = WriterFactory.get(writer_cfg_with_db.get("type", "pg"), writer_cfg_with_db)
            if not self.writer:
                raise ValueError(f"Failed to create writer for type: {writer_cfg_with_db.get('type', 'pg')}")
        else:
            self.writer = None

        # 初始化子模块
        self.utils = CollectorUtils(self)
        self.strategy_handler = CollectorStrategy(self)
        self.executor = CollectorExecutor(self)

    @MonitorDecorator(_task_monitor, "Collector.execute")
    @log_execution_time
    def execute(self, task_name: str = None) -> dict:
        """执行采集任务
        
        Args:
            task_name: 任务名称
            
        Returns:
            dict: 执行结果
        """
        task_name = task_name or self.task_name
        plan_info = None
        task_id = f"collect_{task_name}_{datetime.now().strftime('%Y%m%d%H%M%S')}"

        try:
            # 记录任务开始
            StructuredLog.log_task_start(
                task_name, 
                task_id=task_id,
                extra_data={
                    "mode": self.mode,
                    "async_mode": self.async_mode,
                    "concurrent": self.concurrent,
                    "source": self.source
                }
            )
            logger.info("开始执行采集任务: %s | 模式: %s | 并发: %s", task_name, self.mode, self.concurrent)

            plan_info, is_new = self.strategy_handler.get_or_create_plan(task_name)
            if not plan_info:
                logger.error("创建计划失败: %s", task_name)
                _alert_manager.task_failed(
                    task_name=task_name,
                    task_id=task_id,
                    error_message="Failed to create plan"
                )
                return {"error": "Failed to create plan"}

            logger.info("计划创建成功: ID=%s, 新计划=%s, matching_strategy=%s, timeline_cut_strategy=%s", 
                      plan_info.id, is_new, plan_info.matching_strategy, plan_info.timeline_cut_strategy)

            if is_new:
                steps = self.strategy_handler.generate_steps(plan_info)
                if steps:
                    logger.info("生成步骤数: %s", len(steps))
                    self.utils.batch_insert_steps(plan_info, steps)
                self._plan_dao.update_status(plan_info.id, "running")
                logger.info("计划状态更新为: running")
            elif plan_info.status in {"initializing", "finished", "error"}:
                self._plan_dao.update_status(plan_info.id, "running")
                logger.info("计划状态更新为: running (从状态: %s)", plan_info.status)

            exec_ctx = ExecutionContext(
                plan_info,
                self._db,
                self._step_dao,
                self.mode,
                self.utils.get_work_dir(),
                self.max_retries,
            )
            recovered = exec_ctx.recover_processing_steps()
            if recovered:
                logger.warning("Recovered %s processing steps for plan %s", recovered, plan_info.id)

            if not self.reader_enabled and not self.mapper_enabled:
                self._plan_dao.update_status(plan_info.id, "error")
                logger.error("Reader和Mapper都被禁用，无法执行")
                return {"success": 0, "failed": 0, "total": 0, "message": "Reader is disabled and Mapper is disabled"}

            logger.info("开始执行步骤循环...")
            result = self.executor.execute_loop(exec_ctx)
            pending_count = exec_ctx.get_pending_count()
            processing_count = exec_ctx.get_processing_count()
            error_count = exec_ctx.get_error_count()

            logger.info("执行结果: 成功=%s, 失败=%s, 总计=%s, 待处理=%s, 处理中=%s, 错误=%s",
                      result.get("success", 0), result.get("failed", 0), result.get("total", 0),
                      pending_count, processing_count, error_count)

            if pending_count == 0 and processing_count == 0:
                if error_count == 0:
                    self._plan_dao.update_status(plan_info.id, "finished")
                    logger.info("计划状态更新为: finished")
                else:
                    self._plan_dao.update_status(plan_info.id, "error")
                    logger.error("计划状态更新为: error (错误数: %s)", error_count)
            else:
                self._plan_dao.update_status(plan_info.id, "running")
                logger.info("计划状态更新为: running (待处理: %s, 处理中: %s)", pending_count, processing_count)

            result["pending"] = pending_count
            result["processing"] = processing_count
            result["error"] = error_count

            # 记录任务结束
            StructuredLog.log_task_end(
                task_name, 
                task_id=task_id,
                success=True,
                duration=result.get("duration", 0),
                extra_data=result
            )
            logger.info("采集任务执行完成: %s | 结果: %s", task_name, result)
            return result
        except Exception as exc:
            error_msg = str(exc)
            if plan_info is not None:
                try:
                    self._plan_dao.update_status(plan_info.id, "error")
                    logger.error("计划状态更新为: error")
                except Exception:
                    logger.exception("Failed to update plan %s status to error", plan_info.id)
            
            logger.exception("Collector execution failed")
            
            # 发送失败告警
            _alert_manager.task_failed(
                task_name=task_name,
                task_id=task_id,
                error_message=error_msg
            )
            
            # 记录任务失败
            StructuredLog.log_task_end(
                task_name, 
                task_id=task_id,
                success=False,
                extra_data={"error": error_msg}
            )
            
            return {"error": error_msg}

    def execute_with_context(self, task_name: str = None) -> dict:
        """执行采集任务（带上下文）
        
        Args:
            task_name: 任务名称
            
        Returns:
            dict: 执行结果
        """
        return self.execute(task_name)


class CollectorFactory:
    """采集器工厂"""

    @classmethod
    def create(cls, config: dict) -> Collector:
        """创建采集器实例
        
        Args:
            config: 采集器配置
            
        Returns:
            Collector: 采集器实例
        """
        return Collector(config)
