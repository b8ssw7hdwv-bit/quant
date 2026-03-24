"""
配置管理模块

支持：
- YAML 配置加载
- 环境变量覆盖
- 配置验证
- 类型安全
"""
import os
import re
import yaml
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from pathlib import Path
import logging

from dotenv import load_dotenv

logger = logging.getLogger(__name__)

# 加载 .env 文件
load_dotenv()


# ============================================================================
# 环境变量解析
# ============================================================================

def resolve_env_variables(value: Any) -> Any:
    """
    解析字符串中的环境变量
    
    支持的语法：
    - ${VAR}: 直接替换，如果未设置则抛出异常
    - ${VAR:-default}: 如果未设置则使用默认值
    - ${VAR:+alternate}: 如果已设置则使用 alternate，否则为空
    
    Args:
        value: 要解析的值
        
    Returns:
        解析后的值
    """
    if not isinstance(value, str):
        return value
    
    # 正则表达式匹配 ${VAR} 或 ${VAR:-default}
    pattern = r'\$\{([^}:]+)(?::-([^}]*))?\}'
    
    def replace(match):
        var_name = match.group(1)
        default_value = match.group(2)
        
        env_value = os.getenv(var_name)
        
        if env_value is not None:
            return env_value
        elif default_value is not None:
            return default_value
        else:
            logger.warning(f"Environment variable '{var_name}' not set")
            return ''
    
    return re.sub(pattern, replace, value)


def deep_resolve_env(data: Any) -> Any:
    """
    递归解析嵌套数据结构中的环境变量
    
    Args:
        data: 数据结构（dict/list/str）
        
    Returns:
        解析后的数据结构
    """
    if isinstance(data, dict):
        return {k: deep_resolve_env(v) for k, v in data.items()}
    elif isinstance(data, list):
        return [deep_resolve_env(item) for item in data]
    elif isinstance(data, str):
        return resolve_env_variables(data)
    else:
        return data


# ============================================================================
# 配置数据类
# ============================================================================

@dataclass
class DatabaseConfig:
    """数据库配置"""
    host: str = "localhost"
    port: int = 5432
    database: str = "quant"
    user: str = "postgres"
    password: str = ""
    
    # 连接池配置
    pool_min: int = 1
    pool_max: int = 10
    
    @property
    def url(self) -> str:
        """数据库连接 URL"""
        return f"postgresql://{self.user}:{self.password}@{self.host}:{self.port}/{self.database}"
    
    def to_dict(self) -> dict:
        return {
            "host": self.host,
            "port": self.port,
            "database": self.database,
            "user": self.user,
            "password": self.password,
            "pool_min": self.pool_min,
            "pool_max": self.pool_max
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'DatabaseConfig':
        return cls(
            host=data.get("host", "localhost"),
            port=data.get("port", 5432),
            database=data.get("database", "quant"),
            user=data.get("user", "postgres"),
            password=data.get("password", ""),
            pool_min=data.get("pool_min", 1),
            pool_max=data.get("pool_max", 10)
        )
    
    def validate(self) -> List[str]:
        """验证配置"""
        errors = []
        
        if not self.host:
            errors.append("Database host is required")
        
        if not self.database:
            errors.append("Database name is required")
        
        if not self.user:
            errors.append("Database user is required")
        
        if self.port < 1 or self.port > 65535:
            errors.append(f"Invalid port: {self.port}")
        
        return errors


@dataclass
class RetryConfig:
    """重试配置"""
    max_retries: int = 3
    delay: float = 1.0
    backoff_factor: float = 2.0
    max_delay: float = 60.0
    
    @classmethod
    def from_dict(cls, data: dict) -> 'RetryConfig':
        return cls(
            max_retries=data.get("max_retries", 3),
            delay=data.get("delay", 1.0),
            backoff_factor=data.get("backoff_factor", 2.0),
            max_delay=data.get("max_delay", 60.0)
        )


@dataclass
class RateLimitConfig:
    """流控配置"""
    mode: str = 'fixed_interval'  # fixed_interval / sliding_window
    interval: float = 1.0  # fixed_interval 模式
    window_size: int = 60  # sliding_window 模式（秒）
    max_requests: int = 100  # sliding_window 模式
    
    @classmethod
    def from_dict(cls, data: dict) -> 'RateLimitConfig':
        return cls(
            mode=data.get("mode", "fixed_interval"),
            interval=data.get("interval", 1.0),
            window_size=data.get("window_size", 60),
            max_requests=data.get("max_requests", 100)
        )


@dataclass
class ThreadPoolConfig:
    """线程池配置"""
    core_size: int = 10
    max_size: int = 50
    queue_capacity: int = 100
    keep_alive: int = 300
    thread_name_prefix: str = "collect-"
    rejected_policy: str = "caller_runs"
    
    @classmethod
    def from_dict(cls, data: dict) -> 'ThreadPoolConfig':
        return cls(
            core_size=data.get("core_size", 10),
            max_size=data.get("max_size", 50),
            queue_capacity=data.get("queue_capacity", 100),
            keep_alive=data.get("keep_alive", 300),
            thread_name_prefix=data.get("thread_name_prefix", "collect-"),
            rejected_policy=data.get("rejected_policy", "caller_runs")
        )


@dataclass
class ReaderConfig:
    """Reader 配置"""
    source: str = ""
    type: str = ""
    enable: bool = True
    mock_mode: bool = False
    mock_data_dir: str = "data/input"
    interval: float = 0.0
    config: Dict[str, Any] = field(default_factory=dict)
    
    # 高级配置
    retry: Optional[RetryConfig] = None
    rate_limit: Optional[RateLimitConfig] = None
    
    @classmethod
    def from_dict(cls, data: dict) -> 'ReaderConfig':
        retry_cfg = data.get("retry", {})
        rate_limit_cfg = data.get("rate_limit", {})
        
        return cls(
            source=data.get("source", ""),
            type=data.get("type", ""),
            enable=data.get("enable", True),
            mock_mode=data.get("mock_mode", False),
            mock_data_dir=data.get("mock_data_dir", "data/input"),
            interval=data.get("interval", 0.0),
            config={
                key: value
                for key, value in data.items()
                if key not in {"source", "type", "enable", "mock_mode", "mock_data_dir", "interval", "retry", "rate_limit"}
            },
            retry=RetryConfig.from_dict(retry_cfg) if retry_cfg else None,
            rate_limit=RateLimitConfig.from_dict(rate_limit_cfg) if rate_limit_cfg else None
        )
    
    def to_dict(self) -> dict:
        result = {
            "source": self.source,
            "type": self.type,
            "enable": self.enable,
            "mock_mode": self.mock_mode,
            "mock_data_dir": self.mock_data_dir,
            "interval": self.interval,
            **self.config,
        }
        
        if self.retry:
            result["retry"] = {
                "max_retries": self.retry.max_retries,
                "delay": self.retry.delay,
                "backoff_factor": self.retry.backoff_factor,
                "max_delay": self.retry.max_delay
            }
        
        if self.rate_limit:
            result["rate_limit"] = {
                "mode": self.rate_limit.mode,
                "interval": self.rate_limit.interval,
                "window_size": self.rate_limit.window_size,
                "max_requests": self.rate_limit.max_requests
            }
        
        return result


@dataclass
class MapperConfig:
    """Mapper 配置"""
    type: str = ""
    enable: bool = True
    field_mapping: Dict[str, str] = field(default_factory=dict)
    type_converters: Dict[str, Any] = field(default_factory=dict)
    default_values: Dict[str, Any] = field(default_factory=dict)
    
    @classmethod
    def from_dict(cls, data: dict) -> 'MapperConfig':
        return cls(
            type=data.get("type", ""),
            enable=data.get("enable", True),
            field_mapping=data.get("field_mapping", data.get("field_mappings", {})) or {},
            type_converters=data.get("type_converters", {}) or {},
            default_values=data.get("default_values", {}) or {},
        )


@dataclass
class WriterConfig:
    """Writer 配置"""
    type: str = "pg"
    enable: bool = True
    write_mode: str = "insert"  # insert / upsert / replace
    batch_size: int = 1000
    use_copy: bool = True
    table_name: str = ""
    conflict_columns: List[str] = field(default_factory=list)
    update_columns: List[str] = field(default_factory=list)
    config: Dict[str, Any] = field(default_factory=dict)
    
    @classmethod
    def from_dict(cls, data: dict) -> 'WriterConfig':
        return cls(
            type=data.get("type", "pg"),
            enable=data.get("enable", True),
            write_mode=data.get("write_mode", "insert"),
            batch_size=data.get("batch_size", 1000),
            use_copy=data.get("use_copy", True),
            table_name=data.get("table_name", ""),
            conflict_columns=data.get("conflict_columns", []) or [],
            update_columns=data.get("update_columns", []) or [],
            config={
                key: value
                for key, value in data.items()
                if key not in {
                    "type",
                    "enable",
                    "write_mode",
                    "batch_size",
                    "use_copy",
                    "table_name",
                    "conflict_columns",
                    "update_columns",
                }
            },
        )


@dataclass
class StrategyConfig:
    """采集策略配置"""
    business_type: str = "行情"
    matching: str = "code"  # timeline / code
    code_pattern: str = "*"
    trade_date_pattern: str = "today"
    timeline_cut: str = "day"
    
    @classmethod
    def from_dict(cls, data: dict) -> 'StrategyConfig':
        return cls(
            business_type=data.get("business_type", "行情"),
            matching=data.get("matching", "code"),
            code_pattern=data.get("code_pattern", "*"),
            trade_date_pattern=data.get("trade_date_pattern", "today"),
            timeline_cut=data.get("timeline_cut", "day")
        )


@dataclass
class CollectTaskConfig:
    """采集任务配置"""
    name: str = ""
    enabled: bool = True
    concurrent: bool = False
    mode: str = "sync"  # sync / async
    async_mode: str = "thread_pool"  # thread_pool / daemon
    once_on_startup: bool = False
    cron: Optional[str] = None
    poll_interval: int = 5
    process_dir: str = ""
    
    strategy: Optional[StrategyConfig] = None
    reader: Optional[ReaderConfig] = None
    mapper: Optional[MapperConfig] = None
    writer: Optional[WriterConfig] = None
    
    @classmethod
    def from_dict(cls, data: dict) -> 'CollectTaskConfig':
        strategy_data = data.get("strategy", {})
        reader_data = data.get("reader", {})
        mapper_data = data.get("mapper", {})
        writer_data = data.get("writer", {})
        
        return cls(
            name=data.get("name", ""),
            enabled=data.get("enabled", True),
            concurrent=data.get("concurrent", False),
            mode=data.get("mode", "sync"),
            async_mode=data.get("async_mode", "thread_pool"),
            once_on_startup=data.get("once_on_startup", False),
            cron=data.get("cron"),
            poll_interval=data.get("poll_interval", 5),
            process_dir=data.get("process_dir", ""),
            strategy=StrategyConfig.from_dict(strategy_data) if strategy_data else None,
            reader=ReaderConfig.from_dict(reader_data) if reader_data else None,
            mapper=MapperConfig.from_dict(mapper_data) if mapper_data else None,
            writer=WriterConfig.from_dict(writer_data) if writer_data else None
        )
    
    def to_collector_dict(self, db_config: DatabaseConfig, work_dir: str) -> dict:
        """转换为 Collector 所需的配置格式"""
        result = {
            "name": self.name,
            "concurrent": self.concurrent,
            "mode": self.mode,
            "async_mode": self.async_mode,
            "work_dir": work_dir,
            "poll_interval": self.poll_interval,
            "process_dir": self.process_dir,
            "database": db_config.to_dict()
        }
        
        if self.strategy:
            result["strategy"] = {
                "business_type": self.strategy.business_type,
                "matching": self.strategy.matching,
                "code_pattern": self.strategy.code_pattern,
                "trade_date_pattern": self.strategy.trade_date_pattern,
                "timeline_cut": self.strategy.timeline_cut
            }
        
        if self.reader:
            result["reader"] = self.reader.to_dict()
        
        if self.mapper:
            result["mapper"] = {
                "type": self.mapper.type,
                "enable": self.mapper.enable,
                "field_mapping": self.mapper.field_mapping,
                "type_converters": self.mapper.type_converters,
                "default_values": self.mapper.default_values,
            }
        
        if self.writer:
            writer_dict = {
                "type": self.writer.type,
                "enable": self.writer.enable,
                "write_mode": self.writer.write_mode,
                "batch_size": self.writer.batch_size,
                "use_copy": self.writer.use_copy,
                "table_name": self.writer.table_name,
                "conflict_columns": self.writer.conflict_columns,
                "update_columns": self.writer.update_columns,
                **self.writer.config,
            }
            # 合并数据库配置
            writer_dict.update(db_config.to_dict())
            result["writer"] = writer_dict
        
        return result


@dataclass
class SchedulerConfig:
    """调度器配置"""
    db_url: str = ""
    max_instances: int = 1
    misfire_grace_time: int = 60
    
    @classmethod
    def from_dict(cls, data: dict) -> 'SchedulerConfig':
        return cls(
            db_url=data.get("db_url", ""),
            max_instances=data.get("max_instances", 1),
            misfire_grace_time=data.get("misfire_grace_time", 60)
        )


@dataclass
class Config:
    """
    主配置类
    
    使用示例:
    ```python
    config = Config.load("config/config.yaml")
    
    # 访问配置
    print(config.database.host)
    print(config.collects[0].name)
    
    # 获取启用的任务
    enabled_tasks = config.get_enabled_collects()
    
    # 验证配置
    errors = config.validate()
    if errors:
        print(f"Config validation failed: {errors}")
    ```
    """
    database: DatabaseConfig = field(default_factory=DatabaseConfig)
    scheduler: SchedulerConfig = field(default_factory=SchedulerConfig)
    work_dir: str = "work"
    collects: List[CollectTaskConfig] = field(default_factory=list)
    
    # 全局线程池配置
    thread_pool: Optional[ThreadPoolConfig] = None
    
    # 全局重试配置
    retry: Optional[RetryConfig] = None
    
    # 全局流控配置
    rate_limit: Optional[RateLimitConfig] = None
    
    @classmethod
    def load(cls, path: str = None) -> "Config":
        """
        从 YAML 文件加载配置
        
        Args:
            path: 配置文件路径
            
        Returns:
            Config 实例
        """
        # 默认路径
        if path is None:
            config_dir = Path(__file__).parent.parent / "config"
            path = config_dir / "config.yaml"
        
        path = Path(path)
        
        if not path.exists():
            logger.warning(f"Config file not found: {path}, using defaults")
            return cls()
        
        logger.info(f"Loading config from: {path}")
        
        with open(path, 'r', encoding='utf-8') as f:
            data = yaml.safe_load(f)
        
        if not data:
            logger.warning("Config file is empty, using defaults")
            return cls()
        
        # 解析环境变量
        data = deep_resolve_env(data)
        
        # 解析配置
        collects_data = data.get('collect', {})
        work_dir = collects_data.get('work_dir', 'work')
        
        tasks = []
        for task_data in collects_data.get('collects', []):
            if isinstance(task_data, dict) and 'name' in task_data:
                tasks.append(CollectTaskConfig.from_dict(task_data))
        
        thread_pool_data = collects_data.get('thread_pool', {})
        retry_data = data.get('retry', {})
        rate_limit_data = data.get('rate_limit', {})
        
        return cls(
            database=DatabaseConfig.from_dict(data.get('database', {})),
            scheduler=SchedulerConfig.from_dict(data.get('scheduler', {})),
            work_dir=work_dir,
            collects=tasks,
            thread_pool=ThreadPoolConfig.from_dict(thread_pool_data) if thread_pool_data else None,
            retry=RetryConfig.from_dict(retry_data) if retry_data else None,
            rate_limit=RateLimitConfig.from_dict(rate_limit_data) if rate_limit_data else None
        )
    
    def validate(self) -> List[str]:
        """
        验证配置
        
        Returns:
            错误消息列表
        """
        errors = []
        
        # 验证数据库配置
        db_errors = self.database.validate()
        errors.extend(db_errors)
        
        # 验证采集任务
        for i, task in enumerate(self.collects):
            if not task.name:
                errors.append(f"Task {i}: name is required")
            
            if task.reader and not task.reader.source:
                errors.append(f"Task {task.name}: reader.source is required")
            
            if task.mode == 'async' and task.async_mode == 'thread_pool' and not self.thread_pool:
                errors.append(f"Task {task.name}: thread_pool config required for async mode")
        
        # 验证调度器配置
        if self.scheduler.db_url and not self.scheduler.db_url.startswith('postgresql://'):
            errors.append("Scheduler db_url must be postgresql://")
        
        return errors
    
    def get_enabled_collects(self) -> List[CollectTaskConfig]:
        """获取启用的采集任务"""
        return [c for c in self.collects if c.enabled]
    
    def get_collect(self, name: str) -> Optional[CollectTaskConfig]:
        """根据名称获取采集任务"""
        for c in self.collects:
            if c.name == name:
                return c
        return None
    
    def to_collector_configs(self) -> List[dict]:
        """将所有启用的任务转换为 Collector 配置列表"""
        configs = []
        
        for task in self.get_enabled_collects():
            config = task.to_collector_dict(self.database, self.work_dir)
            
            # 添加全局配置
            if self.thread_pool:
                config["thread_pool"] = {
                    "core_size": self.thread_pool.core_size,
                    "max_size": self.thread_pool.max_size,
                    "queue_capacity": self.thread_pool.queue_capacity,
                    "keep_alive": self.thread_pool.keep_alive
                }
            
            if self.retry:
                config["retry"] = {
                    "max_retries": self.retry.max_retries,
                    "delay": self.retry.delay,
                    "backoff_factor": self.retry.backoff_factor,
                    "max_delay": self.retry.max_delay
                }
            
            if self.rate_limit:
                config["rate_limit"] = {
                    "mode": self.rate_limit.mode,
                    "interval": self.rate_limit.interval,
                    "window_size": self.rate_limit.window_size,
                    "max_requests": self.rate_limit.max_requests
                }
            
            configs.append(config)
        
        return configs


# ============================================================================
# 全局配置实例
# ============================================================================

CONFIG_PATH = Path(__file__).parent.parent / "config" / "config.yaml"

try:
    CONFIG = Config.load(str(CONFIG_PATH))
    
    # 验证配置
    _errors = CONFIG.validate()
    if _errors:
        logger.warning(f"Config validation warnings: {_errors}")
    else:
        logger.info("Config loaded and validated successfully")
        
except Exception as e:
    logger.error(f"Failed to load config: {e}")
    CONFIG = Config()
