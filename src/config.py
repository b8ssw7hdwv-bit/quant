"""配置管理模块"""
import os
import yaml
from dataclasses import dataclass, field
from typing import Optional, List


CONFIG_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config")
CONFIG_PATH = os.path.join(CONFIG_DIR, "config.yaml")


@dataclass
class DatabaseConfig:
    host: str = "localhost"
    port: int = 5432
    database: str = "quant"
    user: str = "martin"
    password: str = "passw0rd"

    @property
    def url(self) -> str:
        return f"postgresql://{self.user}:{self.password}@{self.host}:{self.port}/{self.database}"


@dataclass
class SchedulerConfig:
    db_url: str = ""
    max_instances: int = 1
    misfire_grace_time: int = 60


@dataclass
class TaskReaderConfig:
    source: str = ""
    type: str = ""
    enable: bool = True
    mock_mode: bool = True
    mock_data_dir: str = "data/input/daily"
    interval: int = 10
    config: dict = field(default_factory=dict)


@dataclass
class TaskMapperConfig:
    type: str = ""
    enable: bool = True


@dataclass
class TaskWriterConfig:
    type: str = "pg"
    table_name: str = ""


@dataclass
class CollectConfig:
    """单个采集任务配置"""
    name: str = ""
    enabled: bool = True
    mode: str = "sync"
    async_mode: str = "thread"
    cron: str = ""
    poll_interval: int = 5
    strategy: dict = field(default_factory=dict)
    reader: TaskReaderConfig = field(default_factory=TaskReaderConfig)
    mapper: TaskMapperConfig = field(default_factory=TaskMapperConfig)
    writer: TaskWriterConfig = field(default_factory=TaskWriterConfig)

    @property
    def is_sync(self) -> bool:
        return self.mode == "sync"
    
    @property
    def is_async(self) -> bool:
        return self.mode == "async"
    
    @property
    def is_thread_mode(self) -> bool:
        return self.async_mode == "thread"
    
    @property
    def is_daemon_mode(self) -> bool:
        return self.async_mode == "daemon"


@dataclass
class Config:
    database: DatabaseConfig = field(default_factory=DatabaseConfig)
    scheduler: SchedulerConfig = field(default_factory=SchedulerConfig)
    work_dir: str = "work"
    collects: List[CollectConfig] = field(default_factory=list)

    @classmethod
    def load(cls, path: str = CONFIG_PATH) -> "Config":
        if not os.path.exists(path):
            return cls()
        
        with open(path, 'r') as f:
            data = yaml.safe_load(f) or {}
        
        collects_data = data.get('collect', {})
        work_dir = collects_data.get('work_dir', 'work')
        
        tasks = []
        for task_data in collects_data.get('collects', []):
            if isinstance(task_data, dict) and 'name' in task_data:
                task = CollectConfig(
                    name=task_data.get('name', ''),
                    enabled=task_data.get('enabled', True),
                    mode=task_data.get('mode', 'sync'),
                    async_mode=task_data.get('async_mode', 'thread'),
                    cron=task_data.get('cron', ''),
                    poll_interval=task_data.get('poll_interval', 5),
                    strategy=task_data.get('strategy', {}),
                    reader=TaskReaderConfig(**task_data.get('reader', {})),
                    mapper=TaskMapperConfig(**task_data.get('mapper', {})),
                    writer=TaskWriterConfig(**task_data.get('writer', {}))
                )
                tasks.append(task)
        
        return cls(
            database=DatabaseConfig(**data.get('database', {})),
            scheduler=SchedulerConfig(**data.get('scheduler', {})),
            work_dir=work_dir,
            collects=tasks
        )
    
    def get_enabled_collects(self) -> List[CollectConfig]:
        return [c for c in self.collects if c.enabled]
    
    def get_collect(self, name: str) -> Optional[CollectConfig]:
        for c in self.collects:
            if c.name == name:
                return c
        return None


CONFIG = Config.load()
