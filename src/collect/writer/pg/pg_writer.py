"""
PostgreSQL Writer 实现

核心功能：
1. COPY 到临时表 (高速)
2. INSERT ... ON CONFLICT DO UPDATE (UPSERT)
"""
import os
import uuid
import logging
import pandas as pd
from typing import List

from ..base import BaseWriter
from ...context import ExecutionContext, WriterStepContext
from ...database import Database

logger = logging.getLogger(__name__)


class PostgresWriter(BaseWriter):
    """Postgres 写入器，支持高效 UPSERT"""
    
    def __init__(self, source: str, writer_subtype: str, config: dict):
        super().__init__(source, writer_subtype, config)
        self._db = Database(config)
        # 从配置或子类型映射获取表名
        self.table_name = config.get("table_name") or self._get_table_name(writer_subtype)
        # 冲突检查列，默认 trade_date + (stock_code 或 index_code)
        self.conflict_columns = config.get("conflict_columns")

    def _get_table_name(self, subtype: str) -> str:
        mapping = {
            "daily_stock": "t_daily_bar",
            "daily_index": "t_daily_index",
            "daily_indicator": "t_daily_indicator",
            "adj_factor": "t_adj_factor",
        }
        if not subtype:
            return "t_daily_bar"
        return mapping.get(subtype, f"t_{subtype}")

    def write(self, exec_ctx: ExecutionContext, writer_step_ctx: WriterStepContext) -> None:
        df = writer_step_ctx.get_mapped_data_frame()
        if df.empty:
            writer_step_ctx.ready(0)
            return

        # 1. 确定冲突列
        if not self.conflict_columns:
            if 'stock_code' in df.columns: self.conflict_columns = ['trade_date', 'stock_code']
            elif 'index_code' in df.columns: self.conflict_columns = ['trade_date', 'index_code']
            else: self.conflict_columns = ['trade_date', 'code']

        # 2. 执行 UPSERT
        try:
            count = self._upsert_via_copy(df)
            writer_step_ctx.ready(count)
        except Exception as e:
            logger.error(f"Postgres upsert failed: {e}")
            writer_step_ctx.fail(str(e))
            raise

    def _upsert_via_copy(self, df: pd.DataFrame) -> int:
        """通过临时表实现 COPY + UPSERT"""
        temp_table = f"tmp_{uuid.uuid4().hex}"
        columns = [f'"{c}"' for c in df.columns]
        columns_sql = ", ".join(columns)
        
        # 排除冲突列后的更新列
        update_cols = [c for c in df.columns if c not in self.conflict_columns and c != 'id']
        update_sql = ", ".join([f'"{c}" = EXCLUDED."{c}"' for c in update_cols])
        conflict_sql = ", ".join([f'"{c}"' for c in self.conflict_columns])

        temp_file = f"/tmp/{temp_table}.csv"
        df.to_csv(temp_file, index=False, header=False)

        try:
            with self._db.get_connection() as conn:
                with conn.cursor() as cur:
                    # 创建临时表
                    cur.execute(f'CREATE TEMP TABLE "{temp_table}" (LIKE "{self.table_name}" INCLUDING DEFAULTS) ON COMMIT DROP')
                    
                    # COPY 数据
                    with open(temp_file, 'r') as f:
                        cur.copy_expert(f'COPY "{temp_table}" ({columns_sql}) FROM STDIN WITH (FORMAT CSV, DELIMITER \',\')', f)
                    
                    # 执行 UPSERT
                    if update_sql:
                        upsert_sql = f"""
                            INSERT INTO "{self.table_name}" ({columns_sql})
                            SELECT {columns_sql} FROM "{temp_table}"
                            ON CONFLICT ({conflict_sql}) DO UPDATE SET {update_sql}
                        """
                    else:
                        upsert_sql = f"""
                            INSERT INTO "{self.table_name}" ({columns_sql})
                            SELECT {columns_sql} FROM "{temp_table}"
                            ON CONFLICT ({conflict_sql}) DO NOTHING
                        """
                    cur.execute(upsert_sql)
                    row_count = cur.rowcount
            return row_count
        finally:
            if os.path.exists(temp_file):
                os.remove(temp_file)
