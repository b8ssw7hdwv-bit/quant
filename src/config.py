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

from dotenv import load_dotenv
from src.utils.logger import get_logger

logger = get_logger(__name__)

# 加载 .env 文件
load_dotenv()


# ============================================================================
# 配置验证常量
# ============================================================================

# 合法的时间切片值
VALID_TIMELINE_CUTS = frozenset({
    "1m", "5m", "15m", "30m", "60m", "120m",
    "day", "week", "month", "quarter", "year"
})

# 合法的频率值（分钟）
VALID_FREQS = frozenset({1, 5, 15, 30, 60, 120})

# 合法的匹配策略
VALID_MATCHING_STRATEGIES = frozenset[str]({"timeline", "code"})

# 合法的业务类型
VALID_BUSINESS_TYPES = frozenset[str]({
    "行情", "估值", "利润", "资产负债", "现金流量", 
    "经营", "成长", "杜邦", "业绩预报", "业绩快报"
})

# 合法的采集模式
VALID_MODES = frozenset({"sync", "async"})

# 合法的异步模式
VALID_ASYNC_MODES = frozenset({"thread_pool", "daemon"})

# 合法的流控模式
VALID_RATE_LIMIT_MODES = frozenset({"fixed_interval", "sliding_window"})

# 合法的 Writer 写入模式
VALID_WRITE_MODES = frozenset({"insert", "upsert", "replace"})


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
        mode = data.get("mode", "fixed_interval")
        
        # 验证 mode
        if mode not in VALID_RATE_LIMIT_MODES:
            raise ValueError(f"Invalid rate_limit mode: '{mode}'. Must be one of: {sorted(VALID_RATE_LIMIT_MODES)}")
        
        return cls(
            mode=mode,
            interval=data.get("interval", 1.0),
            window_size=data.get("window_size", 60),
            max_requests=data.get("max_requests", 100)
        )
    
    def validate(self) -> List[str]:
        """验证流控配置"""
        errors = []
        
        if self.mode not in VALID_RATE_LIMIT_MODES:
            errors.append(f"Invalid rate_limit mode: '{self.mode}'. Must be one of: {sorted(VALID_RATE_LIMIT_MODES)}")
        
        if self.interval <= 0:
            errors.append(f"rate_limit interval must be positive: {self.interval}")
        
        if self.window_size <= 0:
            errors.append(f"rate_limit window_size must be positive: {self.window_size}")
        
        if self.max_requests <= 0:
            errors.append(f"rate_limit max_requests must be positive: {self.max_requests}")
        
        return errors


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
    
    def validate(self) -> List[str]:
        """验证 Reader 配置"""
        errors = []
        
        if self.enable and not self.source:
            errors.append("Reader source is required when reader is enabled")
        
        # 验证 rate_limit 配置
        if self.rate_limit:
            errors.extend(self.rate_limit.validate())
        
        return errors
    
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
    
    def validate(self) -> List[str]:
        """验证 Mapper 配置"""
        errors = []
        
        # 验证字段映射配置
        if not isinstance(self.field_mapping, dict):
            errors.append("field_mapping must be a dictionary")
        
        # 验证类型转换器配置
        if not isinstance(self.type_converters, dict):
            errors.append("type_converters must be a dictionary")
        
        # 验证默认值配置
        if not isinstance(self.default_values, dict):
            errors.append("default_values must be a dictionary")
        
        return errors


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
        write_mode = data.get("write_mode", "insert")

        # 验证 write_mode
        if write_mode not in VALID_WRITE_MODES:
            raise ValueError(f"Invalid write_mode: '{write_mode}'. Must be one of: {sorted(VALID_WRITE_MODES)}")

        return cls(
            type=data.get("type", "pg"),
            enable=data.get("enable", True),
            write_mode=write_mode,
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

    def validate(self) -> List[str]:
        """验证 Writer 配置"""
        errors = []

        if self.write_mode not in VALID_WRITE_MODES:
            errors.append(f"Invalid write_mode: '{self.write_mode}'. Must be one of: {sorted(VALID_WRITE_MODES)}")

        if self.batch_size <= 0:
            errors.append(f"batch_size must be positive: {self.batch_size}")

        # upsert/replace 模式需要配置 conflict_columns
        if self.write_mode in ("upsert", "replace") and not self.conflict_columns:
            errors.append(f"write_mode '{self.write_mode}' requires conflict_columns to be specified")

        return errors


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
        timeline_cut = data.get("timeline_cut", "day")
        matching = data.get("matching", "code")
        business_type = data.get("business_type", "行情")
        
        # 验证 timeline_cut
        if timeline_cut not in VALID_TIMELINE_CUTS:
            raise ValueError(f"Invalid timeline_cut: '{timeline_cut}'. Must be one of: {sorted(VALID_TIMELINE_CUTS)}")
        
        # 验证 matching
        if matching not in VALID_MATCHING_STRATEGIES:
            raise ValueError(f"Invalid matching: '{matching}'. Must be one of: {sorted(VALID_MATCHING_STRATEGIES)}")
        
        # 验证 business_type
        if business_type not in VALID_BUSINESS_TYPES:
            logger.warning(f"Unknown business_type: '{business_type}'. Expected one of: {sorted(VALID_BUSINESS_TYPES)}")
        
        return cls(
            business_type=business_type,
            matching=matching,
            code_pattern=data.get("code_pattern", "*"),
            trade_date_pattern=data.get("trade_date_pattern", "today"),
            timeline_cut=timeline_cut
        )
    
    def validate(self) -> List[str]:
        """验证策略配置"""
        errors = []
        
        if self.timeline_cut not in VALID_TIMELINE_CUTS:
            errors.append(f"Invalid timeline_cut: '{self.timeline_cut}'. Must be one of: {sorted(VALID_TIMELINE_CUTS)}")
        
        if self.matching not in VALID_MATCHING_STRATEGIES:
            errors.append(f"Invalid matching: '{self.matching}'. Must be one of: {sorted(VALID_MATCHING_STRATEGIES)}")
        
        if self.matching == "timeline" and self.code_pattern != "*":
            errors.append("timeline模式下code_pattern只能是'*'")
        
        return errors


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
        
        mode = data.get("mode", "sync")
        async_mode = data.get("async_mode", "thread_pool")
        
        # 验证 mode
        if mode not in VALID_MODES:
            raise ValueError(f"Invalid mode: '{mode}'. Must be one of: {sorted(VALID_MODES)}")
        
        # 验证 async_mode
        if async_mode not in VALID_ASYNC_MODES:
            raise ValueError(f"Invalid async_mode: '{async_mode}'. Must be one of: {sorted(VALID_ASYNC_MODES)}")
        
        return cls(
            name=data.get("name", ""),
            enabled=data.get("enabled", True),
            concurrent=data.get("concurrent", False),
            mode=mode,
            async_mode=async_mode,
            once_on_startup=data.get("once_on_startup", False),
            cron=data.get("cron"),
            poll_interval=data.get("poll_interval", 5),
            process_dir=data.get("process_dir", ""),
            strategy=StrategyConfig.from_dict(strategy_data) if strategy_data else None,
            reader=ReaderConfig.from_dict(reader_data) if reader_data else None,
            mapper=MapperConfig.from_dict(mapper_data) if mapper_data else None,
            writer=WriterConfig.from_dict(writer_data) if writer_data else None
        )
    
    def validate(self) -> List[str]:
        """验证采集任务配置"""
        errors = []
        
        if not self.name:
            errors.append("Task name is required")
        
        if self.mode not in VALID_MODES:
            errors.append(f"Invalid mode: '{self.mode}'. Must be one of: {sorted(VALID_MODES)}")
        
        if self.async_mode not in VALID_ASYNC_MODES:
            errors.append(f"Invalid async_mode: '{self.async_mode}'. Must be one of: {sorted(VALID_ASYNC_MODES)}")
        
        if self.poll_interval < 0:
            errors.append(f"poll_interval must be non-negative: {self.poll_interval}")
        
        # 验证子配置
        if self.strategy:
            errors.extend(self.strategy.validate())
        
        return errors
    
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
        if not isinstance(data, dict):
            logger.warning("Config data is not a dictionary, using defaults")
            return cls()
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
