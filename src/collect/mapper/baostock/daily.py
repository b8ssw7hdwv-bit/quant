"""
Baostock 日线数据 Mapper

基于模板方法模式，只实现 _map_internal 核心逻辑
"""
import pandas as pd
import logging

from ..base import BaseMapper
from ...context import ExecutionContext, MapperStepContext

logger = logging.getLogger(__name__)


class BaostockDailyMapper(BaseMapper):
    """
    Baostock 日线数据映射器
    
    使用模板方法模式：
    - map() 方法由父类实现（包含字段映射/类型转换/验证）
    - 子类只需实现 _map_internal() 核心映射逻辑
    """

    def _map_internal(self, exec_ctx: ExecutionContext, mapper_step_ctx: MapperStepContext, mapped: pd.DataFrame) -> None:
        """
        实际数据映射逻辑（实现父类抽象方法）
        
        只负责业务特定的字段映射和转换
        
        Args:
            exec_ctx: 执行上下文
            mapper_step_ctx: Mapper 步骤上下文
            mapped: 经过通用转换后的数据
        """
        # 复制数据以避免修改原始数据
        mapped = mapped.copy()
        
        # 判断是指数数据还是股票数据
        is_index_data = self._is_index_dataframe(mapped)
        
        # 代码格式转换
        code_column = "index_code" if is_index_data else "code"
        if code_column in mapped.columns:
            mapped[code_column] = mapped[code_column].apply(self._convert_code)
            if not is_index_data:
                mapped["stock_code"] = mapped[code_column]
        
        # 日期格式转换
        if "trade_date" in mapped.columns:
            mapped["trade_date"] = pd.to_datetime(mapped["trade_date"], errors="coerce").dt.date
        
        # 计算派生字段
        mapped = self._calculate_derived_fields(mapped)
        
        # 添加数据源
        mapped["data_source"] = "baostock"
        
        # 标记完成并传递映射后的数据
        mapper_step_ctx.ready(mapped)

    def _calculate_derived_fields(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        计算派生字段
        
        Args:
            df: DataFrame
            
        Returns:
            pd.DataFrame
        """
        # 计算涨跌额
        if "close_price" in df.columns and "pre_close_price" in df.columns:
            df["change_price"] = (
                pd.to_numeric(df["close_price"], errors="coerce") - 
                pd.to_numeric(df["pre_close_price"], errors="coerce")
            )
        
        # 转换 adj_type
        if "adj_type" in df.columns:
            df["adj_type"] = df["adj_type"].astype(str).map(
                {"1": "1", "2": "2", "3": "3"}
            ).fillna("3")
        
        # 转换 is_suspended
        if "is_suspended" in df.columns:
            df["is_suspended"] = (
                df["is_suspended"]
                .astype(str)
                .map({"0": False, "1": True})
                .fillna(False)
                .astype(bool)
            )
        
        # 转换 is_st
        if "is_st" in df.columns:
            df["is_st"] = (
                df["is_st"]
                .astype(str)
                .map({"0": False, "1": True})
                .fillna(False)
                .astype(bool)
            )
        
        return df

    @staticmethod
    def _is_index_dataframe(df: pd.DataFrame) -> bool:
        """
        判断是否是指数数据
        
        Args:
            df: DataFrame
            
        Returns:
            bool
        """
        if df.empty or "code" not in df.columns:
            return False
        
        first_code = df["code"].iloc[0] if not df.empty else ""
        return (
            isinstance(first_code, str) and 
            first_code.startswith(("sh.", "sz.")) and 
            "peTTM" not in df.columns
        )

    @staticmethod
    def _convert_code(code: str) -> str:
        """
        转换代码格式：sh.600000 -> 600000.SH
        
        Args:
            code: Baostock 格式代码
            
        Returns:
            内部格式代码
        """
        import pandas as pd
        
        if pd.isna(code) or not isinstance(code, str):
            return code
        
        parts = code.split(".")
        if len(parts) == 2:
            return f"{parts[1]}.{parts[0].upper()}"
        
        return code
