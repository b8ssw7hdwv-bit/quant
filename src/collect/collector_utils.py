"""采集器工具模块"""
import os
from datetime import date, datetime, timedelta
from typing import List

from .database import Tables, Columns, Status

from src.utils.logger import get_logger

logger = get_logger(__name__)


class CollectorUtils:
    """采集器工具
    
    负责工具方法，包括：
    - 工作目录获取
    - 日期模式解析
    - 日期令牌解析
    - 日期生成
    - 最后交易日查找
    - 代码模式解析
    - 步骤批量插入
    """

    def __init__(self, collector):
        """初始化工具
        
        Args:
            collector: 采集器实例
        """
        self.collector = collector

    def get_work_dir(self, date_str: str = None) -> str:
        """获取工作目录
        
        根据配置和日期获取工作目录。
        
        Args:
            date_str: 日期字符串
            
        Returns:
            str: 工作目录路径
        """
        reader_type = self.collector.reader.reader_type if self.collector.reader else "process"
        source = self.collector.source or "local"
        return os.path.join(self.collector.work_dir_root, self.collector.task_name, source, reader_type)

    def parse_date_pattern(self, pattern: str):
        """解析日期模式
        
        解析各种日期模式，如"today"、"today-1"、"20230101"、"20230101~20230131"等。
        
        Args:
            pattern: 日期模式
            
        Returns:
            (date, date): 开始日期和结束日期
        """
        today = date.today()
        if pattern == "today":
            return (today, today)

        if "~" in pattern:
            start_raw, end_raw = pattern.split("~", 1)
            start_date = self.resolve_date_token(start_raw, today, is_start=True)
            end_date = self.resolve_date_token(end_raw, today, is_start=False)
            return (start_date, end_date)

        try:
            value = datetime.strptime(pattern, "%Y%m%d").date()
            return (value, value)
        except ValueError:
            if pattern == "today-1":
                return (today - timedelta(days=1), today - timedelta(days=1))
            return (today, today)

    def resolve_date_token(self, token: str, today: date, is_start: bool):
        """解析日期令牌
        
        解析各种日期令牌，如"today"、"today-1"、"toyear"、"tomonth"、"toweek"等。
        
        Args:
            token: 日期令牌
            today: 今天的日期
            is_start: 是否为开始日期
            
        Returns:
            date: 解析后的日期
        """
        if not token:
            return date(1970, 1, 1) if is_start else today
        if token == "today":
            return today
        if token == "today-1":
            return today - timedelta(days=1)
        if token == "toyear":
            return date(today.year, 1, 1)
        if token == "tomonth":
            return date(today.year, today.month, 1)
        if token == "toweek":
            return today - timedelta(days=today.weekday())
        return datetime.strptime(token, "%Y%m%d").date()

    def generate_dates(self, start_date: date, end_date: date, timeline_cut: str):
        """生成日期列表
        
        根据时间切片策略生成日期列表。
        
        Args:
            start_date: 开始日期
            end_date: 结束日期
            timeline_cut: 时间切片策略
            
        Returns:
            List[date]: 日期列表
        """
        dates = []
        current = start_date
        
        # 获取交易日历
        trading_days = set()
        if timeline_cut != "day":
            trading_days = self.collector._db.get_all_trading_days()
        
        while current <= end_date:
            if timeline_cut == "day":
                # day模式：直接添加日期
                dates.append(current)
                current += timedelta(days=1)
            elif timeline_cut == "week":
                # week模式：找到本周的最后一个交易日
                week_end = current + timedelta(days=6)
                if week_end > end_date:
                    week_end = end_date
                # 找到该周期内的最后一个交易日
                last_trading_day = self.find_last_trading_day(current, week_end, trading_days)
                if last_trading_day:
                    dates.append(last_trading_day)
                current = week_end + timedelta(days=1)
            elif timeline_cut == "month":
                # month模式：找到本月的最后一个交易日
                if current.month == 12:
                    month_end = date(current.year + 1, 1, 1) - timedelta(days=1)
                else:
                    month_end = date(current.year, current.month + 1, 1) - timedelta(days=1)
                if month_end > end_date:
                    month_end = end_date
                last_trading_day = self.find_last_trading_day(current, month_end, trading_days)
                if last_trading_day:
                    dates.append(last_trading_day)
                # 移动到下个月
                if current.month == 12:
                    current = date(current.year + 1, 1, 1)
                else:
                    current = date(current.year, current.month + 1, 1)
            elif timeline_cut == "quarter":
                # quarter模式：找到本季度的最后一个交易日
                quarter_end_month = ((current.month - 1) // 3 + 1) * 3
                if quarter_end_month == 12:
                    quarter_end = date(current.year + 1, 1, 1) - timedelta(days=1)
                else:
                    quarter_end = date(current.year, quarter_end_month + 1, 1) - timedelta(days=1)
                if quarter_end > end_date:
                    quarter_end = end_date
                last_trading_day = self.find_last_trading_day(current, quarter_end, trading_days)
                if last_trading_day:
                    dates.append(last_trading_day)
                # 移动到下一季度
                next_quarter_month = quarter_end_month + 1
                if next_quarter_month > 12:
                    current = date(current.year + 1, 1, 1)
                else:
                    current = date(current.year, next_quarter_month, 1)
            elif timeline_cut == "year":
                # year模式：找到本年的最后一个交易日
                year_end = date(current.year, 12, 31)
                if year_end > end_date:
                    year_end = end_date
                last_trading_day = self.find_last_trading_day(current, year_end, trading_days)
                if last_trading_day:
                    dates.append(last_trading_day)
                # 移动到下一年
                current = date(current.year + 1, 1, 1)
            else:
                current += timedelta(days=1)
        return dates

    def find_last_trading_day(self, start_date: date, end_date: date, trading_days: set) -> date:
        """找到指定日期范围内的最后一个交易日
        
        Args:
            start_date: 开始日期
            end_date: 结束日期
            trading_days: 交易日集合
            
        Returns:
            date: 最后一个交易日
        """
        current = end_date
        while current >= start_date:
            if current in trading_days:
                return current
            current -= timedelta(days=1)
        return None

    def resolve_code_pattern(self, pattern: str) -> List[str]:
        """解析代码模式
        
        解析代码模式，返回匹配的代码列表。
        
        Args:
            pattern: 代码模式
            
        Returns:
            List[str]: 代码列表
        """
        is_index = self.collector.reader and "index" in self.collector.reader.reader_type
        # 使用 Database 类提供的方法获取代码列表
        return self.collector._db.get_codes_by_pattern(pattern, is_index=is_index)

    def batch_insert_steps(self, plan_info, steps: List[dict]):
        """批量插入步骤
        
        使用高性能批量插入方式插入步骤。
        
        Args:
            plan_info: 计划信息
            steps: 步骤列表
        """
        trading_days = set()
        # 只有在 timeline_cut == "day" 时才过滤非交易日
        # 对于 week/month/quarter/year，timeline_date 是周期结束日期，不一定是交易日
        if plan_info.business_type == "行情" and plan_info.matching_strategy == "timeline" and plan_info.timeline_cut_strategy == "day":
            trading_days = self.collector._db.get_all_trading_days()

        if self.collector.process_dir and not self.collector.reader_enabled:
            # 处理文件模式
            for step in steps:
                if Columns.STEP_TIMELINE_DATE in step:
                    self.collector._step_dao.insert_step(
                        Tables.JNL_TIMELINE_PERIOD,
                        plan_info.id,
                        period=step[Columns.STEP_PERIOD],
                        timeline_date=step[Columns.STEP_TIMELINE_DATE],
                        csv_file_path=step[Columns.STEP_CSV_FILE_PATH],
                        status=Status.PENDING,
                    )
                elif Columns.STEP_FREQ in step:
                    self.collector._step_dao.insert_step(
                        Tables.JNL_CODE_MIN,
                        plan_info.id,
                        code=step[Columns.STEP_CODE],
                        freq=step[Columns.STEP_FREQ],
                        timeline_start=step[Columns.STEP_TIMELINE_START],
                        timeline_end=step[Columns.STEP_TIMELINE_END],
                        csv_file_path=step[Columns.STEP_CSV_FILE_PATH],
                        status=Status.PENDING,
                    )
                else:
                    self.collector._step_dao.insert_step(
                        Tables.JNL_CODE_PERIOD,
                        plan_info.id,
                        code=step[Columns.STEP_CODE],
                        period=step[Columns.STEP_PERIOD],
                        timeline_start=step[Columns.STEP_TIMELINE_START],
                        timeline_end=step[Columns.STEP_TIMELINE_END],
                        csv_file_path=step[Columns.STEP_CSV_FILE_PATH],
                        status=Status.PENDING,
                    )
            return

        if plan_info.matching_strategy == "code":
            # 代码模式：使用批量插入
            table_name = Tables.JNL_CODE_MIN if plan_info.timeline_cut_strategy.endswith("m") else Tables.JNL_CODE_PERIOD
            for step in steps:
                step[Columns.STATUS] = Status.PENDING
            self.collector._step_dao.batch_insert_steps(table_name, plan_info.id, steps)
            return

        # 时间线模式：使用批量插入（过滤非交易日）
        steps_to_insert = []
        for step in steps:
            # 只有当trading_days不为空时才过滤
            if trading_days and plan_info.business_type == "行情" and step[Columns.STEP_TIMELINE_DATE] not in trading_days:
                continue
            step_with_status = {**step, Columns.STATUS: Status.PENDING}
            steps_to_insert.append(step_with_status)
        
        if steps_to_insert:
            self.collector._step_dao.batch_insert_steps(Tables.JNL_TIMELINE_PERIOD, plan_info.id, steps_to_insert)
