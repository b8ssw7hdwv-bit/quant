"""数据库访问层"""
import psycopg2
from typing import Optional, List, Dict, Any
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime


@dataclass
class DbConfig:
    """数据库配置"""
    host: str = "localhost"
    port: int = 5432
    database: str = "quant"
    user: str = "postgres"
    password: str = ""

    @classmethod
    def from_dict(cls, config: dict) -> 'DbConfig':
        return cls(
            host=config.get("host", "localhost"),
            port=config.get("port", 5432),
            database=config.get("database", "quant"),
            user=config.get("user", "postgres"),
            password=config.get("password", "")
        )

    def to_dict(self) -> dict:
        return {
            "host": self.host,
            "port": self.port,
            "database": self.database,
            "user": self.user,
            "password": self.password
        }


class Database:
    """数据库连接管理器"""

    def __init__(self, config: dict):
        self._config = DbConfig.from_dict(config)

    @property
    def config(self) -> dict:
        return self._config.to_dict()

    @contextmanager
    def get_connection(self):
        """获取数据库连接的上下文管理器"""
        conn = psycopg2.connect(**self._config.to_dict())
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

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
        """执行 SQL，返回结果"""
        with self.get_cursor() as cursor:
            cursor.execute(sql, params)
            if cursor.description:
                return cursor.fetchall()
            return None

    def execute_many(self, sql: str, params_list: List[tuple]) -> int:
        """批量执行 SQL，返回影响的行数"""
        with self.get_cursor() as cursor:
            cursor.executemany(sql, params_list)
            return cursor.rowcount

    def execute_one(self, sql: str, params: tuple = None) -> Optional[tuple]:
        """执行 SQL，返回单条结果"""
        with self.get_cursor() as cursor:
            cursor.execute(sql, params)
            return cursor.fetchone()

    def table_exists(self, table_name: str) -> bool:
        """检查表是否存在"""
        sql = """
            SELECT EXISTS (
                SELECT FROM information_schema.tables 
                WHERE table_name = %s
            )
        """
        result = self.execute_one(sql, (table_name,))
        return result[0] if result else False


class PlanDao:
    """jnl_plan 表数据访问"""

    def __init__(self, database: Database):
        self._db = database

    def get_by_id(self, plan_id: int) -> Optional[Dict[str, Any]]:
        """根据 ID 查询"""
        sql = """
            SELECT id, name, source, business_type, matching_strategy,
                   code_pattern, trade_date_pattern, timeline_cut_strategy,
                   status, created_at, started_at, finished_at
            FROM jnl_plan WHERE id = %s
        """
        row = self._db.execute_one(sql, (plan_id,))
        return self._row_to_dict(row) if row else None

    def get_by_params(self, business_type: str, source: str, code_pattern: str,
                      trade_date_pattern: str, timeline_cut_strategy: str) -> Optional[Dict[str, Any]]:
        """根据参数查询"""
        sql = """
            SELECT id, name, source, business_type, matching_strategy,
                   code_pattern, trade_date_pattern, timeline_cut_strategy,
                   status, created_at, started_at, finished_at
            FROM jnl_plan 
            WHERE business_type = %s AND source = %s AND code_pattern = %s 
                  AND trade_date_pattern = %s AND timeline_cut_strategy = %s
        """
        row = self._db.execute_one(sql, (
            business_type, source, code_pattern, trade_date_pattern, timeline_cut_strategy
        ))
        return self._row_to_dict(row) if row else None

    def create(self, name: str, source: str, business_type: str, matching_strategy: str,
               code_pattern: str, trade_date_pattern: str, timeline_cut_strategy: str) -> int:
        """创建计划"""
        sql = """
            INSERT INTO jnl_plan 
            (name, source, business_type, matching_strategy, 
             code_pattern, trade_date_pattern, timeline_cut_strategy, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, 'initializing')
            RETURNING id
        """
        row = self._db.execute_one(sql, (
            name, source, business_type, matching_strategy,
            code_pattern, trade_date_pattern, timeline_cut_strategy
        ))
        return row[0] if row else 0

    def update_status(self, plan_id: int, status: str) -> None:
        """更新状态"""
        if status == 'running':
            sql = "UPDATE jnl_plan SET status = %s, started_at = NOW() WHERE id = %s"
        elif status == 'finished':
            sql = "UPDATE jnl_plan SET status = %s, finished_at = NOW() WHERE id = %s"
        else:
            sql = "UPDATE jnl_plan SET status = %s WHERE id = %s"
        self._db.execute(sql, (status, plan_id))

    def _row_to_dict(self, row: tuple) -> Dict[str, Any]:
        """行转字典"""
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
            "finished_at": row[11]
        }


class StepDao:
    """jnl_timeline_period / jnl_code_period / jnl_code_min 表数据访问"""

    def __init__(self, database: Database):
        self._db = database

    def get_pending_step(self, plan_id: int, table_name: str) -> Optional[Dict[str, Any]]:
        """获取下一个待处理的步骤"""
        # 根据表名选择合适的列
        if table_name == 'jnl_timeline_period':
            sql = f"""
                SELECT id, plan_id, NULL as code, period, NULL as freq,
                       timeline_date, NULL as timeline_start, NULL as timeline_end,
                       status, record_read, record_write, record_fail,
                       csv_file_path, started_at, finished_at, error_msg, try_count
                FROM {table_name}
                WHERE plan_id = %s AND status = 'pending'
                ORDER BY id
                LIMIT 1
                FOR UPDATE SKIP LOCKED
            """
        elif table_name == 'jnl_code_period':
            sql = f"""
                SELECT id, plan_id, code, period, NULL as freq,
                       NULL as timeline_date, timeline_start, timeline_end,
                       status, record_read, record_write, record_fail,
                       csv_file_path, started_at, finished_at, error_msg, try_count
                FROM {table_name}
                WHERE plan_id = %s AND status = 'pending'
                ORDER BY id
                LIMIT 1
                FOR UPDATE SKIP LOCKED
            """
        else:  # jnl_code_min
            sql = f"""
                SELECT id, plan_id, code, NULL as period, freq,
                       NULL as timeline_date, timeline_start, timeline_end,
                       status, record_read, record_write, record_fail,
                       csv_file_path, started_at, finished_at, error_msg, try_count
                FROM {table_name}
                WHERE plan_id = %s AND status = 'pending'
                ORDER BY id
                LIMIT 1
                FOR UPDATE SKIP LOCKED
            """
        row = self._db.execute_one(sql, (plan_id,))
        return self._row_to_dict(row) if row else None

    def get_processing_step(self, plan_id: int, table_name: str) -> Optional[Dict[str, Any]]:
        """获取状态为 processing 的步骤"""
        # 根据表名选择合适的列
        if table_name == 'jnl_timeline_period':
            sql = f"""
                SELECT id, plan_id, NULL as code, period, NULL as freq,
                       timeline_date, NULL as timeline_start, NULL as timeline_end,
                       status, record_read, record_write, record_fail,
                       csv_file_path, started_at, finished_at, error_msg, try_count
                FROM {table_name}
                WHERE plan_id = %s AND status = 'processing'
                ORDER BY id
                LIMIT 1
                FOR UPDATE SKIP LOCKED
            """
        elif table_name == 'jnl_code_period':
            sql = f"""
                SELECT id, plan_id, code, period, NULL as freq,
                       NULL as timeline_date, timeline_start, timeline_end,
                       status, record_read, record_write, record_fail,
                       csv_file_path, started_at, finished_at, error_msg, try_count
                FROM {table_name}
                WHERE plan_id = %s AND status = 'processing'
                ORDER BY id
                LIMIT 1
                FOR UPDATE SKIP LOCKED
            """
        else:  # jnl_code_min
            sql = f"""
                SELECT id, plan_id, code, NULL as period, freq,
                       NULL as timeline_date, timeline_start, timeline_end,
                       status, record_read, record_write, record_fail,
                       csv_file_path, started_at, finished_at, error_msg, try_count
                FROM {table_name}
                WHERE plan_id = %s AND status = 'processing'
                ORDER BY id
                LIMIT 1
                FOR UPDATE SKIP LOCKED
            """
        row = self._db.execute_one(sql, (plan_id,))
        return self._row_to_dict(row) if row else None

    def update_status(self, step_id: int, table_name: str, status: str,
                     record_count: int = None, is_start: bool = True, is_finish: bool = False) -> None:
        """更新步骤状态"""
        if is_finish:
            sql = f"""
                UPDATE {table_name}
                SET status = %s, record_write = %s, finished_at = NOW()
                WHERE id = %s
            """
            self._db.execute(sql, (status, record_count or 0, step_id))
        elif is_start:
            sql = f"""
                UPDATE {table_name}
                SET status = %s, record_read = %s, started_at = NOW()
                WHERE id = %s
            """
            self._db.execute(sql, (status, record_count or 0, step_id))
        else:
            sql = f"""
                UPDATE {table_name}
                SET status = %s, record_write = %s
                WHERE id = %s
            """
            self._db.execute(sql, (status, record_count or 0, step_id))

    def mark_error(self, step_id: int, table_name: str, error_msg: str) -> None:
        """标记错误"""
        sql = f"""
            UPDATE {table_name}
            SET status = 'error', error_msg = %s, started_at = NOW(),
                try_count = try_count + 1
            WHERE id = %s
        """
        self._db.execute(sql, (error_msg, step_id))

    def count_pending(self, plan_id: int, table_name: str) -> int:
        """统计待处理数量"""
        sql = f"SELECT COUNT(*) FROM {table_name} WHERE plan_id = %s AND status = 'pending'"
        row = self._db.execute_one(sql, (plan_id,))
        return row[0] if row else 0

    def count_pending_and_processing(self, plan_id: int, table_name: str) -> int:
        """统计待处理和处理中数量"""
        sql = f"SELECT COUNT(*) FROM {table_name} WHERE plan_id = %s AND status IN ('pending', 'processing')"
        row = self._db.execute_one(sql, (plan_id,))
        return row[0] if row else 0

    def insert_step(self, table_name: str, plan_id: int, **kwargs) -> None:
        """插入步骤"""
        fields = ["plan_id"] + list(kwargs.keys())
        values = [plan_id] + list(kwargs.values())
        placeholders = ",".join(["%s"] * len(fields))
        fields_sql = ",".join(fields)
        
        sql = f"INSERT INTO {table_name} ({fields_sql}) VALUES ({placeholders}) ON CONFLICT DO NOTHING"
        self._db.execute(sql, tuple(values))

    def get_all_trading_days(self) -> List[date]:
        """获取所有交易日"""
        sql = "SELECT cal_date FROM t_trading_calendar WHERE is_trading_day = true"
        rows = self._db.execute(sql)
        return [row[0] for row in rows]

    def _row_to_dict(self, row: tuple) -> Dict[str, Any]:
        """行转字典"""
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
            "try_count": row[16] or 0
        }
