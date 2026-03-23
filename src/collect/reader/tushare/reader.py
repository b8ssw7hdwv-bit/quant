"""Tushare Reader实现"""
import tushare as ts
import pandas as pd
import os
from ..base import BaseReader
from ...context import ExecutionContext


class TushareReader(BaseReader):
    """Tushare数据读取器"""

    _initialized = False

    def __init__(self, source: str, reader_type: str, config: dict):
        super().__init__(source, reader_type, config)
        if not self.mock_mode and not TushareReader._initialized:
            token = config.get("token")
            if token:
                ts.set_token(token)
            TushareReader._initialized = True

    def read(self, exec_ctx: ExecutionContext) -> None:
        """读取数据"""
        reader_step_ctx = exec_ctx.begin_step()
        
        if reader_step_ctx is None:
            return
        
        step_info = reader_step_ctx.get_step_info()
        params = self._build_params(step_info)
        
        if self.mock_mode:
            df = self._read_from_mock(params)
        else:
            if self.reader_type == "daily_stock":
                df = self.read_daily_stock(params)
            elif self.reader_type == "daily_index":
                df = self.read_daily_index(params)
            else:
                df = pd.DataFrame()
        
        reader_step_ctx.set_data_frame(df)
        reader_step_ctx.ready(len(df))
    
    def _build_params(self, step_info) -> dict:
        """从步骤信息构建请求参数"""
        params = {}
        
        if step_info.code:
            params['code'] = step_info.code
        
        if step_info.period:
            params['period'] = step_info.period
        
        if step_info.freq:
            params['freq'] = step_info.freq
        
        if step_info.timeline_date:
            params['trade_date'] = step_info.timeline_date.strftime('%Y%m%d') if hasattr(step_info.timeline_date, 'strftime') else str(step_info.timeline_date).replace('-', '')
        
        if step_info.timeline_start:
            params['start_date'] = step_info.timeline_start.strftime('%Y%m%d') if hasattr(step_info.timeline_start, 'strftime') else str(step_info.timeline_start).replace('-', '')
        
        if step_info.timeline_end:
            params['end_date'] = step_info.timeline_end.strftime('%Y%m%d') if hasattr(step_info.timeline_end, 'strftime') else str(step_info.timeline_end).replace('-', '')
        
        return params

    def _read_from_mock(self, params: dict) -> pd.DataFrame:
        """从配置的 mock 目录读取文件"""
        mock_dir = self.mock_data_dir
        
        if not os.path.exists(mock_dir):
            raise FileNotFoundError(f"Mock directory not found: {mock_dir}")
        
        if os.path.isfile(mock_dir):
            return pd.read_csv(mock_dir)
        
        csv_files = [f for f in os.listdir(mock_dir) if f.endswith('.csv')]
        if not csv_files:
            return pd.DataFrame()
        
        for csv_file in csv_files:
            file_path = os.path.join(mock_dir, csv_file)
            df = pd.read_csv(file_path)
            if not df.empty:
                return df
        
        return pd.DataFrame()

    def read_daily_stock(self, params: dict) -> pd.DataFrame:
        """读取日线股票"""
        pro = ts.pro_api()
        trade_date = params.get("trade_date")
        ts_code = params.get("code")
        start_date = params.get("start_date")
        end_date = params.get("end_date")

        if trade_date:
            return pro.daily(trade_date=trade_date)
        elif ts_code:
            return pro.daily(ts_code=ts_code, start_date=start_date, end_date=end_date)
        
        return pd.DataFrame()

    def read_daily_index(self, params: dict) -> pd.DataFrame:
        """读取日线指数"""
        pro = ts.pro_api()
        ts_code = params.get("code", "000001.SH")
        start_date = params.get("start_date")
        end_date = params.get("end_date")
        
        return pro.index_daily(ts_code=ts_code, start_date=start_date, end_date=end_date)
