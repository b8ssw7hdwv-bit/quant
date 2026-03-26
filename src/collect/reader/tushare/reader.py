"""Tushare Reader实现"""
import pandas as pd
import tushare as ts

from ..base import BaseReader
from ...context import ExecutionContext


class TushareReader(BaseReader):
    """Tushare数据读取器"""

    _initialized = False

    def __init__(self, config: dict):
        super().__init__(config)
        if not self.mock_mode and not TushareReader._initialized:
            token = config.get("token") or config.get("config", {}).get("token")
            if token:
                ts.set_token(token)
            TushareReader._initialized = True

    def _read_internal(self, exec_ctx: ExecutionContext) -> None:
        """
        实际数据读取逻辑（实现父类抽象方法）
        
        只负责调用 Tushare API，不包含：
        - 重试逻辑（父类 _read_with_retry 处理）
        - 流控（父类 read 方法处理）
        - Mock 模式（父类 read 方法处理）
        
        子类必须在方法开始时调用 exec_ctx.begin_step() 获取上下文
        并在方法结束前调用 reader_step_ctx.ready() 来标记完成
        
        Args:
            exec_ctx: 执行上下文
        """
        # 获取步骤上下文
        reader_step_ctx = exec_ctx.begin_step()
        if reader_step_ctx is None:
            return

        step_info = reader_step_ctx.get_step_info()
        
        # 构建请求参数
        params = {}
        if step_info.code:
            params["code"] = step_info.code
        if step_info.period:
            params["period"] = step_info.period
        if step_info.freq:
            params["freq"] = step_info.freq
        if step_info.timeline_date:
            params["trade_date"] = step_info.timeline_date.strftime("%Y%m%d")
        if step_info.timeline_start:
            params["start_date"] = step_info.timeline_start.strftime("%Y%m%d")
        if step_info.timeline_end:
            params["end_date"] = step_info.timeline_end.strftime("%Y%m%d")
        
        # 执行读取
        if self.reader_type == "daily_stock":
            df = self.read_daily_stock(params)
        elif self.reader_type == "daily_index":
            df = self.read_daily_index(params)
        else:
            df = pd.DataFrame()
        
        # 标记完成
        reader_step_ctx.ready(df)

    def read_daily_stock(self, params: dict) -> pd.DataFrame:
        pro = ts.pro_api()
        trade_date = params.get("trade_date")
        ts_code = params.get("code")
        start_date = params.get("start_date")
        end_date = params.get("end_date")

        if trade_date:
            return pro.daily(trade_date=trade_date)
        if ts_code:
            return pro.daily(ts_code=ts_code, start_date=start_date, end_date=end_date)
        return pd.DataFrame()

    def read_daily_index(self, params: dict) -> pd.DataFrame:
        pro = ts.pro_api()
        ts_code = params.get("code", "000001.SH")
        return pro.index_daily(ts_code=ts_code, start_date=params.get("start_date"), end_date=params.get("end_date"))
