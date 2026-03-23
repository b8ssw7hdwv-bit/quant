"""Baostock Reader实现"""
import baostock as bs
import pandas as pd
import os
from ..base import BaseReader
from ...context import ExecutionContext


class BaostockReader(BaseReader):
    """Baostock数据读取器"""

    _logged_in = False

    def __init__(self, source: str, reader_type: str, config: dict):
        super().__init__(source, reader_type, config)
        if not self.mock_mode and not BaostockReader._logged_in:
            bs.login()
            BaostockReader._logged_in = True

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
            params['date'] = step_info.timeline_date.strftime('%Y-%m-%d') if hasattr(step_info.timeline_date, 'strftime') else str(step_info.timeline_date)
        
        if step_info.timeline_start:
            params['start_date'] = step_info.timeline_start.strftime('%Y-%m-%d') if hasattr(step_info.timeline_start, 'strftime') else str(step_info.timeline_start)
        
        if step_info.timeline_end:
            params['end_date'] = step_info.timeline_end.strftime('%Y-%m-%d') if hasattr(step_info.timeline_end, 'strftime') else str(step_info.timeline_end)
        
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
        code = params.get("code")
        start_date = params.get("start_date")
        end_date = params.get("end_date")
        
        fields = "date,code,open,high,low,close,preclose,volume,amount,adjustflag,turn,tradestatus,pctChg,peTTM,pbMRQ,psTTM,pcfNcfTTM,isST"
        rs = bs.query_history_k_data_plus(
            code=code,
            fields=fields,
            start_date=start_date,
            end_date=end_date,
            frequency="d",
            adjustflag="3"
        )
        
        data_list = []
        while rs.next():
            data_list.append(rs.get_row_data())
        
        return pd.DataFrame(data_list, columns=rs.fields) if data_list else pd.DataFrame()

    def read_daily_index(self, params: dict) -> pd.DataFrame:
        """读取日线指数"""
        code = params.get("code", "sh.000001")
        start_date = params.get("start_date")
        end_date = params.get("end_date")
        
        fields = "date,code,open,high,low,close,preclose,volume,amount,pctChg"
        rs = bs.query_history_k_data_plus(
            code=code,
            fields=fields,
            start_date=start_date,
            end_date=end_date,
            frequency="d",
            adjustflag="3"
        )
        
        data_list = []
        while rs.next():
            data_list.append(rs.get_row_data())
        
        return pd.DataFrame(data_list, columns=rs.fields) if data_list else pd.DataFrame()
