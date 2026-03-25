"""
PostgreSQL Writer 实现

基于模板方法模式，只实现 _write_internal 核心逻辑
支持：
- COPY 命令（高性能）
- UPSERT（插入或更新）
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
    """
    PostgreSQL 数据写入器
    
    使用模板方法模式：
    - write() 方法由父类实现（包含数据准备/验证/错误处理）
    - 子类只需实现 _write_internal() 核心写入逻辑
    """

    def __init__(self, source: str, writer_subtype: str, config: dict):
        super().__init__(source, writer_subtype, config)
        
        # 数据库连接
        self._db = Database(config)
        
        # 表名
        self.table_name = config.get("table_name") or self._get_table_name_by_subtype(writer_subtype)
        
        # 冲突检查列（用于 UPSERT）
        self.conflict_columns = config.get("conflict_columns")
        
        logger.info(f"PostgresWriter initialized: table={self.table_name}")

    def _get_table_name_by_subtype(self, subtype: str) -> str:
        """根据子类型获取表名"""
        mapping = {
            "daily_stock": "t_daily_bar",
            "daily_index": "t_daily_index",
            "daily_indicator": "t_daily_indicator",
            "adj_factor": "t_adj_factor",
        }
        if not subtype:
            return "t_daily_bar"
        return mapping.get(subtype, f"t_{subtype}")

    def _prepare_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        数据准备（覆盖父类钩子方法）
        
        包括：
        1. 列顺序调整
        2. 类型转换
        3. 空值处理
        
        Args:
            df: 原始 DataFrame
            
        Returns:
            pd.DataFrame: 准备好的数据
        """
        result = df.copy()
        
        # 1. 列顺序调整
        expected_columns = self._get_expected_columns()
        if expected_columns:
            available_cols = [c for c in expected_columns if c in result.columns]
            if available_cols:
                result = result[available_cols]
        
        # 2. 类型转换
        result = self._convert_types(result)
        
        # 3. 空值处理
        result = self._handle_nulls(result)
        
        return result

    def _validate_before_write(self, df: pd.DataFrame) -> None:
        """
        写入前验证（覆盖父类钩子方法）
        
        检查必填列是否存在
        """
        required_columns = ['trade_date']
        
        for col in required_columns:
            if col not in df.columns:
                raise DatabaseWriteError(f"Required column '{col}' not found")

    def _write_internal(self, df: pd.DataFrame, table_name: str) -> int:
        """
        实际数据写入逻辑（实现父类抽象方法）
        
        使用临时表 + UPSERT 方案：
        1. 创建临时表
        2. COPY 数据到临时表（高速）
        3. INSERT ... ON CONFLICT DO UPDATE
        
        Args:
            df: 准备好的 DataFrame
            table_name: 目标表名
            
        Returns:
            int: 写入的记录数
        """
        # 确定冲突列
        if not self.conflict_columns:
            if 'stock_code' in df.columns:
                self.conflict_columns = ['trade_date', 'stock_code']
            elif 'index_code' in df.columns:
                self.conflict_columns = ['trade_date', 'index_code']
            else:
                self.conflict_columns = ['trade_date', 'code']
        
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
                    # 1. 创建临时表
                    cur.execute(f'CREATE TEMP TABLE "{temp_table}" (LIKE "{table_name}" INCLUDING DEFAULTS) ON COMMIT DROP')
                    
                    # 2. COPY 数据
                    with open(temp_file, 'r') as f:
                        cur.copy_expert(
                            f'COPY "{temp_table}" ({columns_sql}) FROM STDIN WITH (FORMAT CSV, DELIMITER \',\')', 
                            f
                        )
                    
                    # 3. UPSERT
                    if update_sql:
                        upsert_sql = f"""
                            INSERT INTO "{table_name}" ({columns_sql})
                            SELECT {columns_sql} FROM "{temp_table}"
                            ON CONFLICT ({conflict_sql}) DO UPDATE SET {update_sql}
                        """
                    else:
                        upsert_sql = f"""
                            INSERT INTO "{table_name}" ({columns_sql})
                            SELECT {columns_sql} FROM "{temp_table}"
                            ON CONFLICT ({conflict_sql}) DO NOTHING
                        """
                    
                    cur.execute(upsert_sql)
                    row_count = cur.rowcount or len(df)
            
            return row_count
            
        finally:
            if os.path.exists(temp_file):
                os.remove(temp_file)

    def _get_expected_columns(self) -> List[str]:
        """获取期望的列顺序"""
        columns = {
            "t_daily_bar": [
                "trade_date", "stock_code",
                "open_price", "high_price", "low_price", "close_price",
                "volume_qty", "turnover_amt",
                "pre_close_price", "change_price", "change_pct",
                "turnover_rate", "adj_type", "is_st", "is_suspended",
                "data_source", "jnl_plan_id", "jnl_step_id"
            ],
            "t_daily_index": [
                "trade_date", "index_code",
                "open_price", "high_price", "low_price", "close_price",
                "pre_close_price", "change_price", "change_pct",
                "volume_qty", "turnover_amt", "turnover_rate",
                "adj_type", "data_source", "jnl_plan_id", "jnl_step_id"
            ],
            "t_daily_indicator": [
                "trade_date", "stock_code",
                "close_price", "turnover_rate", "turnover_rate_f",
                "volume_ratio", "pe", "pe_ttm", "pb_ratio",
                "ps", "ps_ttm", "dv_ratio", "dv_ttm",
                "pcf_ncf_ttm", "total_share", "float_share",
                "free_share", "total_mv", "circ_mv",
                "data_source", "jnl_plan_id", "jnl_step_id"
            ]
        }
        return columns.get(self.table_name, [])

    def _convert_types(self, df: pd.DataFrame) -> pd.DataFrame:
        """转换数据类型"""
        # 日期列
        date_columns = ['trade_date', 'cal_date', 'end_date']
        for col in date_columns:
            if col in df.columns:
                df[col] = pd.to_datetime(df[col]).dt.date
        
        # 数值列
        numeric_columns = [
            'open_price', 'high_price', 'low_price', 'close_price',
            'pre_close_price', 'change_price', 'change_pct',
            'volume_qty', 'turnover_amt', 'turnover_rate',
            'pe', 'pe_ttm', 'pb_ratio', 'ps', 'ps_ttm'
        ]
        
        for col in numeric_columns:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce')
        
        # 布尔列
        bool_columns = ['is_st', 'is_suspended']
        for col in bool_columns:
            if col in df.columns:
                df[col] = df[col].astype(bool)
        
        return df

    def _handle_nulls(self, df: pd.DataFrame) -> pd.DataFrame:
        """处理空值"""
        # 数值列空值填充为 0
        numeric_columns = [
            'open_price', 'high_price', 'low_price', 'close_price',
            'volume_qty', 'turnover_amt'
        ]
        
        for col in numeric_columns:
            if col in df.columns:
                df[col] = df[col].fillna(0)
        
        # 字符串列空值填充为空字符串
        string_columns = ['data_source']
        for col in string_columns:
            if col in df.columns:
                df[col] = df[col].fillna('')
        
        return df
