"""Tushare日线Mapper"""
import pandas as pd

from ..base import BaseMapper
from ...context import ExecutionContext, MapperStepContext


class TushareDailyMapper(BaseMapper):
    """Tushare日线数据映射器"""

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
        
        # 应用额外的字段映射和转换
        mapped = self.apply_common_transformers(
            mapped,
            field_mapping={
                "ts_code": "stock_code",
                "trade_date": "trade_date",
                "open": "open_price",
                "high": "high_price",
                "low": "low_price",
                "close": "close_price",
                "pre_close": "pre_close_price",
                "vol": "volume_qty",
                "amount": "turnover_amt",
                "change": "change_price",
                "pct_chg": "change_pct",
                "turnover_rate": "turnover_rate",
            },
            type_converters={
                "volume_qty": "int64",
                "turnover_amt": "float64",
                "change_price": "float64",
                "change_pct": "float64",
                "turnover_rate": "float64",
            },
            default_values={"data_source": "tushare", "adj_type": "3"},
        )
        mapped["trade_date"] = pd.to_datetime(mapped["trade_date"], format="%Y%m%d", errors="coerce").dt.date
        
        # 标记完成并传递映射后的数据
        mapper_step_ctx.ready(mapped)
