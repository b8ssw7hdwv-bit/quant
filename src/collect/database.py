"""数据库访问层

支持连接池、批量操作、事务管理
所有表名和列名统一使用常量定义
"""
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Dict, Iterable, Optional, List, Set
import threading

from psycopg2 import pool
from psycopg2.extras import execute_batch

from src.utils.logger import get_logger, log_execution_time, StructuredLog

logger = get_logger(__name__)


# ============================================================================
# 全局连接池缓存（相同配置共享连接池）
# ============================================================================
_connection_pools: Dict[str, pool.SimpleConnectionPool] = {}
_connection_pools_lock = threading.RLock()


# ============================================================================
# 数据库表名常量
# ============================================================================
class Tables:
    """数据库表名常量"""
    # 计划表
    JNL_PLAN = "jnl_plan"
    
    # 步骤表
    JNL_TIMELINE_PERIOD = "jnl_timeline_period"
    JNL_CODE_PERIOD = "jnl_code_period"
    JNL_CODE_MIN = "jnl_code_min"
    
    # 基础数据表
    BASE_STOCK = "base_stock"
    BASE_INDEX = "base_index"
    
    # 交易日历表
    T_TRADING_CALENDAR = "t_trading_calendar"
    
    # 所有步骤表集合
    ALL_STEP_TABLES = frozenset({
        JNL_TIMELINE_PERIOD,
        JNL_CODE_PERIOD,
        JNL_CODE_MIN
    })


# ============================================================================
# 数据库列名常量
# ============================================================================
class Columns:
    """数据库列名常量"""
    # 通用列
    ID = "id"
    CREATED_AT = "created_at"
    UPDATED_AT = "updated_at"
    STATUS = "status"
    
    # jnl_plan 表列
    PLAN_NAME = "name"
    PLAN_SOURCE = "source"
    PLAN_BUSINESS_TYPE = "business_type"
    PLAN_MATCHING_STRATEGY = "matching_strategy"
    PLAN_CODE_PATTERN = "code_pattern"
    PLAN_TRADE_DATE_PATTERN = "trade_date_pattern"
    PLAN_TIMELINE_CUT_STRATEGY = "timeline_cut_strategy"
    PLAN_STARTED_AT = "started_at"
    PLAN_FINISHED_AT = "finished_at"
    
    # 步骤表通用列
    STEP_PLAN_ID = "plan_id"
    STEP_CODE = "code"
    STEP_PERIOD = "period"
    STEP_FREQ = "freq"
    STEP_TIMELINE_DATE = "timeline_date"
    STEP_TIMELINE_START = "timeline_start"
    STEP_TIMELINE_END = "timeline_end"
    STEP_RECORD_READ = "record_read"
    STEP_RECORD_WRITE = "record_write"
    STEP_RECORD_FAIL = "record_fail"
    STEP_CSV_FILE_PATH = "csv_file_path"
    STEP_STARTED_AT = "started_at"
    STEP_FINISHED_AT = "finished_at"
    STEP_ERROR_MSG = "error_msg"
    STEP_TRY_COUNT = "try_count"
    
    # base_stock/base_index 表列
    BASE_CODE = "code"
    BASE_NAME = "name"
    
    # t_trading_calendar 表列
    CAL_DATE = "cal_date"
    CAL_IS_TRADING_DAY = "is_trading_day"


# ============================================================================
# 状态常量
# ============================================================================
class Status:
    """状态常量"""
    INITIALIZING = "initializing"
    RUNNING = "running"
    PENDING = "pending"
    PROCESSING = "processing"
    FINISHED = "finished"
    ERROR = "error"


# ============================================================================
# 周期类型常量
# ============================================================================
class Periods:
    """周期类型常量"""
    DAY = "D"
    WEEK = "W"
    MONTH = "M"
    QUARTER = "Q"
    YEAR = "Y"
    
    # 分钟周期映射
    MIN_1 = 1
    MIN_5 = 5
    MIN_15 = 15
    MIN_30 = 30
    MIN_60 = 60
    MIN_120 = 120
    
    # timeline_cut 到 period 的映射
    TIMELINE_CUT_MAP = {
        "day": DAY,
        "week": WEEK,
        "month": MONTH,
        "quarter": QUARTER,
        "year": YEAR,
    }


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
            "pool_min": self.pool_min,
            "pool_max": self.pool_max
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
    
    @log_execution_time
    def _init_pool(self):
        """初始化连接池（单例模式，相同配置共享）"""
        with _connection_pools_lock:
            if self._pool_key in _connection_pools:
                self._pool = _connection_pools[self._pool_key]
                logger.debug(f"Using existing connection pool: {self._pool_key}")
                StructuredLog.log_event(
                    "DB_POOL",
                    "使用现有连接池",
                    {"pool_key": self._pool_key},
                    "DEBUG"
                )
            else:
                self._create_pool()
    
    @log_execution_time
    def _create_pool(self):
        """创建新的连接池"""
        with _connection_pools_lock:
            if self._pool_key in _connection_pools:
                existing_pool = _connection_pools[self._pool_key]
                try:
                    conn = existing_pool.getconn()
                    existing_pool.putconn(conn)
                    self._pool = existing_pool
                    logger.debug(f"Using existing connection pool: {self._pool_key}")
                    StructuredLog.log_event(
                        "DB_POOL",
                        "使用现有连接池",
                        {"pool_key": self._pool_key},
                        "DEBUG"
                    )
                    return
                except pool.PoolError:
                    logger.warning(f"Existing connection pool closed, creating new one: {self._pool_key}")
                    StructuredLog.log_event(
                        "DB_POOL",
                        "连接池已关闭，创建新连接池",
                        {"pool_key": self._pool_key},
                        "WARNING"
                    )
            
            try:
                conn_params = self._config.to_dict()
                pool_min = conn_params.pop('pool_min', 1)
                pool_max = conn_params.pop('pool_max', 10)
                
                logger.info(f"Creating new connection pool: {self._pool_key} (min={pool_min}, max={pool_max})")
                StructuredLog.log_event(
                    "DB_POOL",
                    "创建新连接池",
                    {
                        "pool_key": self._pool_key,
                        "min": pool_min,
                        "max": pool_max
                    },
                    "INFO"
                )
                
                self._pool = pool.SimpleConnectionPool(
                    minconn=pool_min,
                    maxconn=pool_max,
                    **conn_params
                )
                _connection_pools[self._pool_key] = self._pool
                logger.info(f"Created new connection pool: {self._pool_key} (min={pool_min}, max={pool_max})")
            except Exception as e:
                error_msg = f"Failed to create connection pool: {e}"
                logger.error(error_msg)
                StructuredLog.log_event(
                    "DB_POOL",
                    "创建连接池失败",
                    {
                        "pool_key": self._pool_key,
                        "error": str(e)
                    },
                    "ERROR"
                )
                raise

    @property
    def config(self) -> dict:
        return self._config.to_dict()
    
    def close_all(self):
        """关闭所有连接（用于程序退出）"""
        if hasattr(self, '_pool') and self._pool:
            self._pool.closeall()
            logger.info(f"Closed connections for pool: {self._pool_key}")
            StructuredLog.log_event(
                "DB_POOL",
                "关闭连接池",
                {"pool_key": self._pool_key},
                "INFO"
            )
    
    def _extract_table_name(self, sql: str) -> str:
        """从SQL语句中提取表名"""
        import re
        patterns = [
            r'\b(?:SELECT|INSERT|UPDATE|DELETE|FROM)\s+([\w_]+)',
            r'\b(?:CREATE|ALTER|DROP)\s+TABLE\s+([\w_]+)',
            r'\bTRUNCATE\s+TABLE?\s+([\w_]+)'
        ]
        
        for pattern in patterns:
            match = re.search(pattern, sql, re.IGNORECASE)
            if match:
                return match.group(1)
        return "unknown"

    @contextmanager
    def get_connection(self):
        """获取数据库连接的上下文管理器（从连接池获取）"""
        try:
            conn = self._pool.getconn()
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                self._pool.putconn(conn)
        except pool.PoolError:
            logger.warning(f"Connection pool closed, creating new one: {self._pool_key}")
            self._create_pool()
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

    @log_execution_time
    def execute(self, sql: str, params: tuple = None) -> Optional[List[tuple]]:
        start_time = datetime.now()
        try:
            with self.get_cursor() as cursor:
                logger.debug(f"Executing SQL: {sql} | params: {params}")
                
                cursor.execute(sql, params)
                
                if cursor.description:
                    result = cursor.fetchall()
                    logger.debug(f"SQL executed successfully, rows returned: {len(result)}")
                else:
                    result = None
                    logger.debug(f"SQL executed successfully, rows affected: {cursor.rowcount}")
                
                duration = (datetime.now() - start_time).total_seconds()
                StructuredLog.log_db_operation(
                    operation="execute",
                    table=self._extract_table_name(sql),
                    duration=duration,
                    rows_affected=cursor.rowcount,
                    extra_data={
                        "sql": sql,
                        "params": str(params)
                    }
                )
                
                return result
        except Exception as e:
            duration = (datetime.now() - start_time).total_seconds()
            error_msg = f"SQL execution failed: {e}"
            logger.error(f"{error_msg} | SQL: {sql} | params: {params}")
            
            StructuredLog.log_db_operation(
                operation="execute",
                table=self._extract_table_name(sql),
                duration=duration,
                extra_data={
                    "sql": sql,
                    "params": str(params),
                    "error": str(e)
                }
            )
            raise

    def execute_many(self, sql: str, params_list: Iterable[tuple]) -> int:
        """批量执行 SQL（使用 execute_batch，性能更好）"""
        with self.get_cursor() as cursor:
            execute_batch(cursor, sql, params_list, page_size=1000)
            return cursor.rowcount or 0

    def execute_one(self, sql: str, params: tuple = None) -> Optional[tuple]:
        with self.get_cursor() as cursor:
            cursor.execute(sql, params)
            return cursor.fetchone()

    # ============================================================================
    # 辅助查询方法
    # ============================================================================
    
    def table_exists(self, table_name: str) -> bool:
        """检查表是否存在"""
        sql = """
            SELECT EXISTS (
                SELECT FROM information_schema.tables
                WHERE table_name = %s
            )
        """
        row = self.execute_one(sql, (table_name,))
        return bool(row and row[0])
    
    def is_trading_day(self, check_date: date) -> bool:
        """检查指定日期是否为交易日"""
        sql = f"""
            SELECT {Columns.CAL_IS_TRADING_DAY} 
            FROM {Tables.T_TRADING_CALENDAR} 
            WHERE {Columns.CAL_DATE} = %s
        """
        row = self.execute_one(sql, (check_date,))
        return bool(row and row[0])
    
    def get_trading_days(self, start_date: date, end_date: date) -> List[date]:
        """获取指定日期范围内的所有交易日"""
        sql = f"""
            SELECT {Columns.CAL_DATE} 
            FROM {Tables.T_TRADING_CALENDAR} 
            WHERE {Columns.CAL_IS_TRADING_DAY} = true
              AND {Columns.CAL_DATE} BETWEEN %s AND %s
            ORDER BY {Columns.CAL_DATE}
        """
        rows = self.execute(sql, (start_date, end_date)) or []
        return [row[0] for row in rows]
    
    def get_all_trading_days(self) -> Set[date]:
        """获取所有交易日"""
        sql = f"""
            SELECT {Columns.CAL_DATE} 
            FROM {Tables.T_TRADING_CALENDAR} 
            WHERE {Columns.CAL_IS_TRADING_DAY} = true
        """
        rows = self.execute(sql) or []
        return set(row[0] for row in rows)
    
    def exists_plan(self, plan_id: int) -> bool:
        """检查计划是否存在"""
        sql = f"""
            SELECT EXISTS (
                SELECT 1 FROM {Tables.JNL_PLAN} 
                WHERE {Columns.ID} = %s
            )
        """
        row = self.execute_one(sql, (plan_id,))
        return bool(row and row[0])
    
    def check_plan_status(self, plan_id: int, expected_status: str) -> bool:
        """检查计划状态是否符合预期"""
        sql = f"""
            SELECT {Columns.STATUS} 
            FROM {Tables.JNL_PLAN} 
            WHERE {Columns.ID} = %s
        """
        row = self.execute_one(sql, (plan_id,))
        return bool(row and row[0] == expected_status)
    
    def count_steps_by_status(self, plan_id: int, table_name: str, statuses: List[str]) -> int:
        """统计指定状态的步骤数量"""
        if table_name not in Tables.ALL_STEP_TABLES:
            raise ValueError(f"Invalid table name: {table_name}")
        
        sql = f"""
            SELECT COUNT(*) 
            FROM {table_name} 
            WHERE {Columns.STEP_PLAN_ID} = %s 
              AND {Columns.STATUS} = ANY(%s)
        """
        row = self.execute_one(sql, (plan_id, statuses))
        return row[0] if row else 0
    
    def get_codes_by_pattern(self, pattern: str, is_index: bool = False) -> List[str]:
        """根据模式获取代码列表"""
        table = Tables.BASE_INDEX if is_index else Tables.BASE_STOCK
        code_col = Columns.BASE_CODE
        
        if pattern == "*":
            sql = f"SELECT {code_col} FROM {table} ORDER BY {code_col}"
            rows = self.execute(sql) or []
        elif pattern.endswith(".SH") or pattern.endswith(".SZ"):
            # 精确匹配或后缀匹配
            if pattern.startswith("*"):
                # *.SH 或 *.SZ
                suffix = pattern[1:]  # .SH 或 .SZ
                sql = f"SELECT {code_col} FROM {table} WHERE {code_col} LIKE %s ORDER BY {code_col}"
                rows = self.execute(sql, (f"%{suffix}",)) or []
            else:
                # 600000.SH 精确匹配
                sql = f"SELECT {code_col} FROM {table} WHERE {code_col} = %s ORDER BY {code_col}"
                rows = self.execute(sql, (pattern,)) or []
        elif pattern.endswith("*"):
            # 前缀匹配 如 60*
            prefix = pattern[:-1]
            sql = f"SELECT {code_col} FROM {table} WHERE {code_col} LIKE %s ORDER BY {code_col}"
            rows = self.execute(sql, (f"{prefix}%",)) or []
        else:
            # 精确匹配
            sql = f"SELECT {code_col} FROM {table} WHERE {code_col} = %s ORDER BY {code_col}"
            rows = self.execute(sql, (pattern,)) or []
        
        return [row[0] for row in rows]


class PlanDao:
    """jnl_plan 表数据访问"""

    def __init__(self, database: Database):
        self._db = database

    def get_by_id(self, plan_id: int) -> Optional[Dict[str, Any]]:
        sql = f"""
            SELECT {Columns.ID}, {Columns.PLAN_NAME}, {Columns.PLAN_SOURCE}, 
                   {Columns.PLAN_BUSINESS_TYPE}, {Columns.PLAN_MATCHING_STRATEGY},
                   {Columns.PLAN_CODE_PATTERN}, {Columns.PLAN_TRADE_DATE_PATTERN}, 
                   {Columns.PLAN_TIMELINE_CUT_STRATEGY},
                   {Columns.STATUS}, {Columns.CREATED_AT}, 
                   {Columns.PLAN_STARTED_AT}, {Columns.PLAN_FINISHED_AT}
            FROM {Tables.JNL_PLAN}
            WHERE {Columns.ID} = %s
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
        sql = f"""
            SELECT {Columns.ID}, {Columns.PLAN_NAME}, {Columns.PLAN_SOURCE}, 
                   {Columns.PLAN_BUSINESS_TYPE}, {Columns.PLAN_MATCHING_STRATEGY},
                   {Columns.PLAN_CODE_PATTERN}, {Columns.PLAN_TRADE_DATE_PATTERN}, 
                   {Columns.PLAN_TIMELINE_CUT_STRATEGY},
                   {Columns.STATUS}, {Columns.CREATED_AT}, 
                   {Columns.PLAN_STARTED_AT}, {Columns.PLAN_FINISHED_AT}
            FROM {Tables.JNL_PLAN}
            WHERE {Columns.PLAN_NAME} = %s
              AND {Columns.PLAN_BUSINESS_TYPE} = %s
              AND {Columns.PLAN_SOURCE} = %s
              AND {Columns.PLAN_MATCHING_STRATEGY} = %s
              AND {Columns.PLAN_CODE_PATTERN} = %s
              AND {Columns.PLAN_TRADE_DATE_PATTERN} = %s
              AND {Columns.PLAN_TIMELINE_CUT_STRATEGY} = %s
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
        sql = f"""
            INSERT INTO {Tables.JNL_PLAN} (
                {Columns.PLAN_NAME}, {Columns.PLAN_SOURCE}, {Columns.PLAN_BUSINESS_TYPE}, 
                {Columns.PLAN_MATCHING_STRATEGY},
                {Columns.PLAN_CODE_PATTERN}, {Columns.PLAN_TRADE_DATE_PATTERN}, 
                {Columns.PLAN_TIMELINE_CUT_STRATEGY}, {Columns.STATUS}
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING {Columns.ID}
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
                Status.INITIALIZING,
            ),
        )
        return row[0] if row else 0

    def update_status(self, plan_id: int, status: str) -> None:
        if status == Status.RUNNING:
            sql = f"""
                UPDATE {Tables.JNL_PLAN}
                SET {Columns.STATUS} = %s, 
                    {Columns.PLAN_STARTED_AT} = COALESCE({Columns.PLAN_STARTED_AT}, NOW()), 
                    {Columns.PLAN_FINISHED_AT} = NULL
                WHERE {Columns.ID} = %s
            """
        elif status in {Status.FINISHED, Status.ERROR}:
            sql = f"""
                UPDATE {Tables.JNL_PLAN}
                SET {Columns.STATUS} = %s, 
                    {Columns.PLAN_FINISHED_AT} = NOW()
                WHERE {Columns.ID} = %s
            """
        else:
            sql = f"UPDATE {Tables.JNL_PLAN} SET {Columns.STATUS} = %s WHERE {Columns.ID} = %s"
        self._db.execute(sql, (status, plan_id))

    @staticmethod
    def _row_to_dict(row: tuple) -> Dict[str, Any]:
        if isinstance(row, dict):
            return row
        return {
            Columns.ID: row[0],
            Columns.PLAN_NAME: row[1],
            Columns.PLAN_SOURCE: row[2],
            Columns.PLAN_BUSINESS_TYPE: row[3],
            Columns.PLAN_MATCHING_STRATEGY: row[4],
            Columns.PLAN_CODE_PATTERN: row[5],
            Columns.PLAN_TRADE_DATE_PATTERN: row[6],
            Columns.PLAN_TIMELINE_CUT_STRATEGY: row[7],
            Columns.STATUS: row[8],
            Columns.CREATED_AT: row[9],
            Columns.PLAN_STARTED_AT: row[10],
            Columns.PLAN_FINISHED_AT: row[11],
        }


class StepDao:
    """jnl_* 步骤表数据访问"""

    def __init__(self, database: Database):
        self._db = database
    
    def _validate_table_name(self, table_name: str) -> str:
        """验证表名（防止 SQL 注入）"""
        if table_name not in Tables.ALL_STEP_TABLES:
            raise ValueError(f"Invalid table name: {table_name}. Must be one of {Tables.ALL_STEP_TABLES}")
        return table_name

    def claim_step(self, plan_id: int, table_name: str, max_retries: int = 3) -> Optional[Dict[str, Any]]:
        """原子性获取并锁定一个待处理步骤"""
        table_name = self._validate_table_name(table_name)
        sql = f"""
            WITH candidate AS (
                SELECT {Columns.ID}
                FROM {table_name}
                WHERE {Columns.STEP_PLAN_ID} = %s
                  AND (
                    {Columns.STATUS} = %s
                    OR ({Columns.STATUS} = %s AND {Columns.STEP_TRY_COUNT} < %s)
                  )
                ORDER BY CASE WHEN {Columns.STATUS} = %s THEN 0 ELSE 1 END, {Columns.ID}
                LIMIT 1
                FOR UPDATE SKIP LOCKED
            )
            UPDATE {table_name} AS target
            SET {Columns.STATUS} = %s,
                {Columns.STEP_STARTED_AT} = COALESCE({Columns.STEP_STARTED_AT}, NOW()),
                {Columns.STEP_ERROR_MSG} = NULL,
                {Columns.STEP_TRY_COUNT} = {Columns.STEP_TRY_COUNT} + 1
            FROM candidate
            WHERE target.{Columns.ID} = candidate.{Columns.ID}
            RETURNING target.{Columns.ID}, target.{Columns.STEP_PLAN_ID}, {self._projection(table_name)}
        """
        with self._db.get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(sql, (
                    plan_id, Status.PENDING, Status.ERROR, max_retries, 
                    Status.PENDING, Status.PROCESSING
                ))
                row = cursor.fetchone()
        return self._row_to_dict(row, table_name) if row else None

    def get_processing_step(self, plan_id: int, table_name: str) -> Optional[Dict[str, Any]]:
        sql = f"""
            SELECT {Columns.ID}, {Columns.STEP_PLAN_ID}, {self._projection(table_name)}
            FROM {table_name}
            WHERE {Columns.STEP_PLAN_ID} = %s AND {Columns.STATUS} = %s
            ORDER BY {Columns.ID}
            LIMIT 1
        """
        row = self._db.execute_one(sql, (plan_id, Status.PROCESSING))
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
        updates = [f"{Columns.STATUS} = %s"]
        params = [status]

        if record_read is not None:
            updates.append(f"{Columns.STEP_RECORD_READ} = %s")
            params.append(record_read)
        if record_write is not None:
            updates.append(f"{Columns.STEP_RECORD_WRITE} = %s")
            params.append(record_write)
        if record_fail is not None:
            updates.append(f"{Columns.STEP_RECORD_FAIL} = %s")
            params.append(record_fail)
        if csv_file_path is not None:
            updates.append(f"{Columns.STEP_CSV_FILE_PATH} = %s")
            params.append(csv_file_path)
        if error_msg is not None:
            updates.append(f"{Columns.STEP_ERROR_MSG} = %s")
            params.append(error_msg)
        
        if is_finish:
            updates.append(f"{Columns.STEP_FINISHED_AT} = NOW()")

        sql = f"UPDATE {table_name} SET {', '.join(updates)} WHERE {Columns.ID} = %s"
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
        self.update_step(step_id, table_name, Status.ERROR, error_msg=error_msg, is_finish=True)

    def count_by_status(self, plan_id: int, table_name: str, statuses: tuple[str, ...]) -> int:
        sql = f"""
            SELECT COUNT(*) FROM {table_name} 
            WHERE {Columns.STEP_PLAN_ID} = %s AND {Columns.STATUS} = ANY(%s)
        """
        row = self._db.execute_one(sql, (plan_id, list(statuses)))
        return row[0] if row else 0

    def count_pending(self, plan_id: int, table_name: str) -> int:
        return self.count_by_status(plan_id, table_name, (Status.PENDING,))

    def insert_step(self, table_name: str, plan_id: int, **kwargs) -> None:
        fields = [Columns.STEP_PLAN_ID] + list(kwargs.keys())
        values = [plan_id] + list(kwargs.values())
        placeholders = ",".join(["%s"] * len(fields))
        fields_sql = ",".join(fields)
        sql = f"INSERT INTO {table_name} ({fields_sql}) VALUES ({placeholders}) ON CONFLICT DO NOTHING"
        self._db.execute(sql, tuple(values))
    
    def batch_insert_steps(self, table_name: str, plan_id: int, steps: List[Dict[str, Any]]) -> int:
        """批量插入步骤（高性能）"""
        if not steps:
            return 0
        
        table_name = self._validate_table_name(table_name)
        
        all_fields = set()
        for step in steps:
            all_fields.update(step.keys())
        all_fields.add(Columns.STEP_PLAN_ID)
        
        fields = sorted(all_fields)
        fields_sql = ",".join(fields)
        placeholders = ",".join(["%s"] * len(fields))
        
        params_list = []
        for step in steps:
            row = []
            for field in fields:
                if field == Columns.STEP_PLAN_ID:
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

    @staticmethod
    def _projection(table_name: str) -> str:
        if table_name == Tables.JNL_TIMELINE_PERIOD:
            return f"""
                NULL AS {Columns.STEP_CODE},
                {Columns.STEP_PERIOD},
                NULL AS {Columns.STEP_FREQ},
                {Columns.STEP_TIMELINE_DATE},
                NULL AS {Columns.STEP_TIMELINE_START},
                NULL AS {Columns.STEP_TIMELINE_END},
                {Columns.STATUS},
                {Columns.STEP_RECORD_READ},
                {Columns.STEP_RECORD_WRITE},
                {Columns.STEP_RECORD_FAIL},
                {Columns.STEP_CSV_FILE_PATH},
                {Columns.STEP_STARTED_AT},
                {Columns.STEP_FINISHED_AT},
                {Columns.STEP_ERROR_MSG},
                {Columns.STEP_TRY_COUNT}
            """
        if table_name == Tables.JNL_CODE_PERIOD:
            return f"""
                {Columns.STEP_CODE},
                {Columns.STEP_PERIOD},
                NULL AS {Columns.STEP_FREQ},
                NULL AS {Columns.STEP_TIMELINE_DATE},
                {Columns.STEP_TIMELINE_START},
                {Columns.STEP_TIMELINE_END},
                {Columns.STATUS},
                {Columns.STEP_RECORD_READ},
                {Columns.STEP_RECORD_WRITE},
                {Columns.STEP_RECORD_FAIL},
                {Columns.STEP_CSV_FILE_PATH},
                {Columns.STEP_STARTED_AT},
                {Columns.STEP_FINISHED_AT},
                {Columns.STEP_ERROR_MSG},
                {Columns.STEP_TRY_COUNT}
            """
        return f"""
            {Columns.STEP_CODE},
            NULL AS {Columns.STEP_PERIOD},
            {Columns.STEP_FREQ},
            NULL AS {Columns.STEP_TIMELINE_START},
            NULL AS {Columns.STEP_TIMELINE_END},
            {Columns.STATUS},
            {Columns.STEP_RECORD_READ},
            {Columns.STEP_RECORD_WRITE},
            {Columns.STEP_RECORD_FAIL},
            {Columns.STEP_CSV_FILE_PATH},
            {Columns.STEP_STARTED_AT},
            {Columns.STEP_FINISHED_AT},
            {Columns.STEP_ERROR_MSG},
            {Columns.STEP_TRY_COUNT}
        """

    @staticmethod
    def _row_to_dict(row: tuple, table_name: str) -> Dict[str, Any]:
        return {
            Columns.ID: row[0],
            Columns.STEP_PLAN_ID: row[1],
            Columns.STEP_CODE: row[2],
            Columns.STEP_PERIOD: row[3],
            Columns.STEP_FREQ: row[4],
            Columns.STEP_TIMELINE_DATE: row[5],
            Columns.STEP_TIMELINE_START: row[6],
            Columns.STEP_TIMELINE_END: row[7],
            Columns.STATUS: row[8],
            Columns.STEP_RECORD_READ: row[9] or 0,
            Columns.STEP_RECORD_WRITE: row[10] or 0,
            Columns.STEP_RECORD_FAIL: row[11] or 0,
            Columns.STEP_CSV_FILE_PATH: row[12],
            Columns.STEP_STARTED_AT: row[13],
            Columns.STEP_FINISHED_AT: row[14],
            Columns.STEP_ERROR_MSG: row[15],
            Columns.STEP_TRY_COUNT: row[16] or 0,
        }
