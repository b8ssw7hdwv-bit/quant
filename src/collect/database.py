"""数据库访问层

支持连接池、批量操作、事务管理
"""
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Dict, Iterable, Optional, List
import logging

import psycopg2
from psycopg2 import pool
from psycopg2.extras import execute_batch

logger = logging.getLogger(__name__)


# 全局连接池缓存（相同配置共享连接池）
_connection_pools: Dict[str, pool.SimpleConnectionPool] = {}


@dataclass
class DbConfig:
    """数据库配置"""

    host: str = "localhost"
    port: int = 5432
    database: str = "quant"
    user: str = "postgres"
    password: str = ""
    pool_min: int = 1
    pool_max: int = 10

    @classmethod
    def from_dict(cls, config: dict) -> "DbConfig":
        return cls(
            host=config.get("host", "localhost"),
            port=config.get("port", 5432),
            database=config.get("database", "quant"),
            user=config.get("user", "postgres"),
            password=config.get("password", ""),
            pool_min=config.get("pool_min", 1),
            pool_max=config.get("pool_max", 10),
        )

    def to_dict(self) -> dict:
        return {
            "host": self.host,
            "port": self.port,
            "database": self.database,
            "user": self.user,
            "password": self.password,
        }
    
    def _pool_key(self) -> str:
        """生成连接池唯一键"""
        return f"{self.host}:{self.port}:{self.database}:{self.user}"


class Database:
    """
    数据库连接管理器（带连接池）
    
    使用示例:
        db = Database(config)
        
        # 方式 1: 使用上下文管理器
        with db.get_cursor() as cursor:
            cursor.execute("SELECT * FROM table")
            results = cursor.fetchall()
        
        # 方式 2: 直接使用 execute 方法
        results = db.execute("SELECT * FROM table")
        
        # 方式 3: 批量操作
        db.execute_batch("INSERT INTO table VALUES (%s, %s)", data_list)
    """

    def __init__(self, config: dict):
        self._config = DbConfig.from_dict(config)
        self._pool_key = self._config._pool_key()
        self._init_pool()
    
    def _init_pool(self):
        """初始化连接池（单例模式，相同配置共享）"""
        if self._pool_key in _connection_pools:
            self._pool = _connection_pools[self._pool_key]
            logger.debug(f"Using existing connection pool: {self._pool_key}")
        else:
            try:
                self._pool = pool.SimpleConnectionPool(
                    minconn=self._config.pool_min,
                    maxconn=self._config.pool_max,
                    **self._config.to_dict()
                )
                _connection_pools[self._pool_key] = self._pool
                logger.info(f"Created new connection pool: {self._pool_key} (min={self._config.pool_min}, max={self._config.pool_max})")
            except Exception as e:
                logger.error(f"Failed to create connection pool: {e}")
                raise

    @property
    def config(self) -> dict:
        return self._config.to_dict()
    
    def close_all(self):
        """关闭所有连接（用于程序退出）"""
        if hasattr(self, '_pool') and self._pool:
            self._pool.closeall()
            logger.info(f"Closed all connections for pool: {self._pool_key}")

    @contextmanager
    def get_connection(self):
        """获取数据库连接的上下文管理器（从连接池获取）"""
        conn = self._pool.getconn()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            self._pool.putconn(conn)

    @contextmanager
    def get_cursor(self, cursor_factory=None):
        """获取游标的上下文管理器"""
        with self.get_connection() as conn:
            cursor = conn.cursor(cursor_factory=cursor_factory)
            try:
                yield cursor
            finally:
                cursor.close()

    def execute(self, sql: str, params: tuple = None) -> Optional[List[tuple]]:
        with self.get_cursor() as cursor:
            cursor.execute(sql, params)
            if cursor.description:
                return cursor.fetchall()
            return None

    def execute_many(self, sql: str, params_list: Iterable[tuple]) -> int:
        """批量执行 SQL（使用 execute_batch，性能更好）"""
        with self.get_cursor() as cursor:
            execute_batch(cursor, sql, params_list, page_size=1000)
            return cursor.rowcount or 0

    def execute_one(self, sql: str, params: tuple = None) -> Optional[tuple]:
        with self.get_cursor() as cursor:
            cursor.execute(sql, params)
            return cursor.fetchone()

    def table_exists(self, table_name: str) -> bool:
        sql = """
            SELECT EXISTS (
                SELECT FROM information_schema.tables
                WHERE table_name = %s
            )
        """
        row = self.execute_one(sql, (table_name,))
        return bool(row and row[0])


class PlanDao:
    """jnl_plan 表数据访问"""

    def __init__(self, database: Database):
        self._db = database

    def get_by_id(self, plan_id: int) -> Optional[Dict[str, Any]]:
        sql = """
            SELECT id, name, source, business_type, matching_strategy,
                   code_pattern, trade_date_pattern, timeline_cut_strategy,
                   status, created_at, started_at, finished_at
            FROM jnl_plan
            WHERE id = %s
        """
        row = self._db.execute_one(sql, (plan_id,))
        return self._row_to_dict(row) if row else None

    def get_by_params(
        self,
        name: str,
        business_type: str,
        source: str,
        matching_strategy: str,
        code_pattern: str,
        trade_date_pattern: str,
        timeline_cut_strategy: str,
    ) -> Optional[Dict[str, Any]]:
        sql = """
            SELECT id, name, source, business_type, matching_strategy,
                   code_pattern, trade_date_pattern, timeline_cut_strategy,
                   status, created_at, started_at, finished_at
            FROM jnl_plan
            WHERE name = %s
              AND business_type = %s
              AND source = %s
              AND matching_strategy = %s
              AND code_pattern = %s
              AND trade_date_pattern = %s
              AND timeline_cut_strategy = %s
        """
        row = self._db.execute_one(
            sql,
            (name, business_type, source, matching_strategy, code_pattern, trade_date_pattern, timeline_cut_strategy),
        )
        return self._row_to_dict(row) if row else None

    def create(
        self,
        name: str,
        source: str,
        business_type: str,
        matching_strategy: str,
        code_pattern: str,
        trade_date_pattern: str,
        timeline_cut_strategy: str,
    ) -> int:
        sql = """
            INSERT INTO jnl_plan (
                name, source, business_type, matching_strategy,
                code_pattern, trade_date_pattern, timeline_cut_strategy, status
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, 'initializing')
            RETURNING id
        """
        row = self._db.execute_one(
            sql,
            (
                name,
                source,
                business_type,
                matching_strategy,
                code_pattern,
                trade_date_pattern,
                timeline_cut_strategy,
            ),
        )
        return row[0] if row else 0

    def update_status(self, plan_id: int, status: str) -> None:
        if status == "running":
            sql = """
                UPDATE jnl_plan
                SET status = %s, started_at = COALESCE(started_at, NOW()), finished_at = NULL
                WHERE id = %s
            """
        elif status in {"finished", "error"}:
            sql = """
                UPDATE jnl_plan
                SET status = %s, finished_at = NOW()
                WHERE id = %s
            """
        else:
            sql = "UPDATE jnl_plan SET status = %s WHERE id = %s"
        self._db.execute(sql, (status, plan_id))

    @staticmethod
    def _row_to_dict(row: tuple) -> Dict[str, Any]:
        if isinstance(row, dict):
            return row
        return {
            "id": row[0],
            "name": row[1],
            "source": row[2],
            "business_type": row[3],
            "matching_strategy": row[4],
            "code_pattern": row[5],
            "trade_date_pattern": row[6],
            "timeline_cut_strategy": row[7],
            "status": row[8],
            "created_at": row[9],
            "started_at": row[10],
            "finished_at": row[11],
        }


class StepDao:
    """jnl_* 步骤表数据访问"""
    
    # 允许的表名白名单（防止 SQL 注入）
    VALID_TABLES = frozenset({
        'jnl_timeline_period',
        'jnl_code_period',
        'jnl_code_min'
    })

    def __init__(self, database: Database):
        self._db = database
    
    def _validate_table_name(self, table_name: str) -> str:
        """验证表名（防止 SQL 注入）"""
        if table_name not in self.VALID_TABLES:
            raise ValueError(f"Invalid table name: {table_name}. Must be one of {self.VALID_TABLES}")
        return table_name

    def claim_step(self, plan_id: int, table_name: str, max_retries: int = 3) -> Optional[Dict[str, Any]]:
        """原子性获取并锁定一个待处理步骤"""
        table_name = self._validate_table_name(table_name)
        sql = f"""
            WITH candidate AS (
                SELECT id
                FROM {table_name}
                WHERE plan_id = %s
                  AND (
                    status = 'pending'
                    OR (status = 'error' AND try_count < %s)
                  )
                ORDER BY CASE WHEN status = 'pending' THEN 0 ELSE 1 END, id
                LIMIT 1
                FOR UPDATE SKIP LOCKED
            )
            UPDATE {table_name} AS target
            SET status = 'processing',
                started_at = COALESCE(started_at, NOW()),
                error_msg = NULL,
                try_count = try_count + 1
            FROM candidate
            WHERE target.id = candidate.id
            RETURNING target.id, target.plan_id, {self._projection(table_name)}
        """
        with self._db.get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(sql, (plan_id, max_retries))
                row = cursor.fetchone()
        return self._row_to_dict(row, table_name) if row else None

    def get_processing_step(self, plan_id: int, table_name: str) -> Optional[Dict[str, Any]]:
        sql = f"""
            SELECT id, plan_id, {self._projection(table_name)}
            FROM {table_name}
            WHERE plan_id = %s AND status = 'processing'
            ORDER BY id
            LIMIT 1
        """
        row = self._db.execute_one(sql, (plan_id,))
        return self._row_to_dict(row, table_name) if row else None

    def update_step(
        self,
        step_id: int,
        table_name: str,
        status: str,
        record_read: Optional[int] = None,
        record_write: Optional[int] = None,
        record_fail: Optional[int] = None,
        csv_file_path: Optional[str] = None,
        error_msg: Optional[str] = None,
        is_finish: bool = False
    ) -> None:
        """通用步骤更新方法"""
        updates = ["status = %s"]
        params = [status]

        if record_read is not None:
            updates.append("record_read = %s")
            params.append(record_read)
        if record_write is not None:
            updates.append("record_write = %s")
            params.append(record_write)
        if record_fail is not None:
            updates.append("record_fail = %s")
            params.append(record_fail)
        if csv_file_path is not None:
            updates.append("csv_file_path = %s")
            params.append(csv_file_path)
        if error_msg is not None:
            updates.append("error_msg = %s")
            params.append(error_msg)
        
        if is_finish:
            updates.append("finished_at = NOW()")

        sql = f"UPDATE {table_name} SET {', '.join(updates)} WHERE id = %s"
        params.append(step_id)
        self._db.execute(sql, tuple(params))

    def update_status(
        self,
        step_id: int,
        table_name: str,
        status: str,
        record_count: int = None,
        is_start: bool = True,
        is_finish: bool = False,
    ) -> None:
        if is_finish:
            self.update_step(step_id, table_name, status, record_write=record_count, is_finish=True)
        elif is_start:
            self.update_step(step_id, table_name, status, record_read=record_count)
        else:
            self.update_step(step_id, table_name, status, record_write=record_count)

    def mark_error(self, step_id: int, table_name: str, error_msg: str) -> None:
        self.update_step(step_id, table_name, "error", error_msg=error_msg, is_finish=True)

    def count_by_status(self, plan_id: int, table_name: str, statuses: tuple[str, ...]) -> int:
        sql = f"SELECT COUNT(*) FROM {table_name} WHERE plan_id = %s AND status = ANY(%s)"
        row = self._db.execute_one(sql, (plan_id, list(statuses)))
        return row[0] if row else 0

    def count_pending(self, plan_id: int, table_name: str) -> int:
        return self.count_by_status(plan_id, table_name, ("pending",))

    def insert_step(self, table_name: str, plan_id: int, **kwargs) -> None:
        fields = ["plan_id"] + list(kwargs.keys())
        values = [plan_id] + list(kwargs.values())
        placeholders = ",".join(["%s"] * len(fields))
        fields_sql = ",".join(fields)
        sql = f"INSERT INTO {table_name} ({fields_sql}) VALUES ({placeholders}) ON CONFLICT DO NOTHING"
        self._db.execute(sql, tuple(values))
    
    def batch_insert_steps(self, table_name: str, plan_id: int, steps: List[Dict[str, Any]]) -> int:
        """
        批量插入步骤（高性能）
        
        Args:
            table_name: 表名
            plan_id: 计划 ID
            steps: 步骤列表
            
        Returns:
            插入的记录数
        """
        if not steps:
            return 0
        
        table_name = self._validate_table_name(table_name)
        
        # 获取所有字段名
        all_fields = set()
        for step in steps:
            all_fields.update(step.keys())
        all_fields.add('plan_id')
        
        fields = sorted(all_fields)
        fields_sql = ",".join(fields)
        placeholders = ",".join(["%s"] * len(fields))
        
        # 构建参数列表
        params_list = []
        for step in steps:
            row = []
            for field in fields:
                if field == 'plan_id':
                    row.append(plan_id)
                else:
                    row.append(step.get(field))
            params_list.append(tuple(row))
        
        sql = f"""
            INSERT INTO {table_name} ({fields_sql}) 
            VALUES ({placeholders})
            ON CONFLICT DO NOTHING
        """
        
        with self._db.get_cursor() as cursor:
            execute_batch(cursor, sql, params_list, page_size=1000)
            return cursor.rowcount or len(steps)

    def get_all_trading_days(self) -> List[date]:
        rows = self._db.execute("SELECT cal_date FROM t_trading_calendar WHERE is_trading_day = true") or []
        return [row[0] for row in rows]

    @staticmethod
    def _projection(table_name: str) -> str:
        if table_name == "jnl_timeline_period":
            return """
                NULL AS code,
                period,
                NULL AS freq,
                timeline_date,
                NULL AS timeline_start,
                NULL AS timeline_end,
                status,
                record_read,
                record_write,
                record_fail,
                csv_file_path,
                started_at,
                finished_at,
                error_msg,
                try_count
            """
        if table_name == "jnl_code_period":
            return """
                code,
                period,
                NULL AS freq,
                NULL AS timeline_date,
                timeline_start,
                timeline_end,
                status,
                record_read,
                record_write,
                record_fail,
                csv_file_path,
                started_at,
                finished_at,
                error_msg,
                try_count
            """
        return """
            code,
            NULL AS period,
            freq,
            NULL AS timeline_start,
            NULL AS timeline_end,
            status,
            record_read,
            record_write,
            record_fail,
            csv_file_path,
            started_at,
            finished_at,
            error_msg,
            try_count
        """

    @staticmethod
    def _row_to_dict(row: tuple, table_name: str) -> Dict[str, Any]:
        return {
            "id": row[0],
            "plan_id": row[1],
            "code": row[2],
            "period": row[3],
            "freq": row[4],
            "timeline_date": row[5],
            "timeline_start": row[6],
            "timeline_end": row[7],
            "status": row[8],
            "record_read": row[9] or 0,
            "record_write": row[10] or 0,
            "record_fail": row[11] or 0,
            "csv_file_path": row[12],
            "started_at": row[13],
            "finished_at": row[14],
            "error_msg": row[15],
            "try_count": row[16] or 0,
        }
