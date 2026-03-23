"""任务状态管理"""
import json
from datetime import datetime
from dataclasses import dataclass, asdict
from typing import Optional, List
import psycopg2


@dataclass
class TaskState:
    """任务状态（最新）"""
    task_name: str
    status: str
    last_run_time: Optional[datetime] = None
    last_success_time: Optional[datetime] = None
    last_error: Optional[str] = None
    record_count: int = 0
    context: dict = None
    updated_at: datetime = None

    def __post_init__(self):
        if self.context is None:
            self.context = {}
        if self.updated_at is None:
            self.updated_at = datetime.now()


@dataclass
class TaskHistoryRecord:
    """任务执行历史记录"""
    id: int = None
    task_name: str = ""
    status: str = ""
    record_count: int = 0
    run_time: datetime = None
    success_time: datetime = None
    error: str = None
    context: dict = None


class TaskStateManager:
    """任务状态管理器"""

    def __init__(self, db_config: dict):
        self.db_config = db_config
        self._conn = None
        self._ensure_tables()

    @property
    def conn(self):
        if self._conn is None or self._conn.closed:
            self._conn = psycopg2.connect(**self.db_config)
        return self._conn

    def _ensure_tables(self):
        """确保状态表和历史表存在"""
        cursor = self.conn.cursor()
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS st_task_state (
                task_name VARCHAR(100) PRIMARY KEY,
                status VARCHAR(20) NOT NULL,
                last_run_time TIMESTAMP,
                last_success_time TIMESTAMP,
                last_error TEXT,
                record_count INTEGER DEFAULT 0,
                context JSONB,
                updated_at TIMESTAMP DEFAULT NOW()
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS st_task_history (
                id SERIAL PRIMARY KEY,
                task_name VARCHAR(100) NOT NULL,
                status VARCHAR(20) NOT NULL,
                record_count INTEGER DEFAULT 0,
                run_time TIMESTAMP NOT NULL,
                success_time TIMESTAMP,
                error TEXT,
                context JSONB,
                created_at TIMESTAMP DEFAULT NOW()
            )
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_task_history_task_name ON st_task_history(task_name)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_task_history_run_time ON st_task_history(run_time)
        """)
        
        self.conn.commit()
        cursor.close()

    def get_state(self, task_name: str) -> Optional[TaskState]:
        """获取任务最新状态"""
        sql = "SELECT * FROM st_task_state WHERE task_name = %s"
        with self.conn.cursor() as cursor:
            cursor.execute(sql, (task_name,))
            row = cursor.fetchone()
            if row:
                return TaskState(
                    task_name=row[0],
                    status=row[1],
                    last_run_time=row[2],
                    last_success_time=row[3],
                    last_error=row[4],
                    record_count=row[5],
                    context=row[6] or {},
                    updated_at=row[7]
                )
            return None

    def save_state(self, state: TaskState):
        """保存任务最新状态"""
        state.updated_at = datetime.now()
        sql = """
            INSERT INTO st_task_state (task_name, status, last_run_time, last_success_time, last_error, record_count, context, updated_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (task_name) DO UPDATE SET
                status = EXCLUDED.status,
                last_run_time = EXCLUDED.last_run_time,
                last_success_time = EXCLUDED.last_success_time,
                last_error = EXCLUDED.last_error,
                record_count = EXCLUDED.record_count,
                context = EXCLUDED.context,
                updated_at = EXCLUDED.updated_at
        """
        with self.conn.cursor() as cursor:
            cursor.execute(sql, (
                state.task_name,
                state.status,
                state.last_run_time,
                state.last_success_time,
                state.last_error,
                state.record_count,
                json.dumps(state.context),
                state.updated_at
            ))
            self.conn.commit()

    def add_history(self, task_name: str, status: str, record_count: int = 0, error: str = None, context: dict = None):
        """添加执行历史记录"""
        run_time = datetime.now()
        success_time = run_time if status == "success" else None
        
        sql = """
            INSERT INTO st_task_history (task_name, status, record_count, run_time, success_time, error, context)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """
        with self.conn.cursor() as cursor:
            cursor.execute(sql, (
                task_name,
                status,
                record_count,
                run_time,
                success_time,
                error,
                json.dumps(context or {})
            ))
            self.conn.commit()

    def get_history(self, task_name: str = None, status: str = None, limit: int = 100, offset: int = 0) -> List[TaskHistoryRecord]:
        """获取执行历史"""
        conditions = []
        params = []
        
        if task_name:
            conditions.append("task_name = %s")
            params.append(task_name)
        if status:
            conditions.append("status = %s")
            params.append(status)
        
        where = " AND ".join(conditions) if conditions else "1=1"
        
        sql = f"""
            SELECT id, task_name, status, record_count, run_time, success_time, error, context
            FROM st_task_history
            WHERE {where}
            ORDER BY run_time DESC
            LIMIT %s OFFSET %s
        """
        params.extend([limit, offset])
        
        with self.conn.cursor() as cursor:
            cursor.execute(sql, params)
            rows = cursor.fetchall()
            return [
                TaskHistoryRecord(
                    id=row[0],
                    task_name=row[1],
                    status=row[2],
                    record_count=row[3],
                    run_time=row[4],
                    success_time=row[5],
                    error=row[6],
                    context=row[7] or {}
                )
                for row in rows
            ]

    def get_history_count(self, task_name: str = None, status: str = None) -> int:
        """获取历史记录总数"""
        conditions = []
        params = []
        
        if task_name:
            conditions.append("task_name = %s")
            params.append(task_name)
        if status:
            conditions.append("status = %s")
            params.append(status)
        
        where = " AND ".join(conditions) if conditions else "1=1"
        
        sql = f"SELECT COUNT(*) FROM st_task_history WHERE {where}"
        with self.conn.cursor() as cursor:
            cursor.execute(sql, params)
            return cursor.fetchone()[0]

    def update_status(self, task_name: str, status: str, record_count: int = 0, error: str = None, context: dict = None):
        """更新任务状态并记录历史"""
        now = datetime.now()
        
        state = self.get_state(task_name) or TaskState(task_name=task_name, status="pending")
        state.status = status
        state.last_run_time = now
        state.record_count = record_count
        state.last_error = error
        if context:
            state.context.update(context)
        if status == "success":
            state.last_success_time = now
        self.save_state(state)
        
        self.add_history(task_name, status, record_count, error, context)

    def get_context(self, task_name: str) -> dict:
        """获取任务上下文"""
        state = self.get_state(task_name)
        return state.context if state else {}

    def close(self):
        if self._conn:
            self._conn.close()
