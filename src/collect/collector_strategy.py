"""采集器策略模块"""
import re
from pathlib import Path
from typing import List, Optional

from .context import PlanInfo
from .database import Columns, Periods

from src.utils.logger import get_logger

logger = get_logger(__name__)


class CollectorStrategy:
    """采集器策略
    
    负责策略相关的逻辑，包括：
    - 计划的创建和获取
    - 步骤的生成
    - 代码模式步骤生成
    - 时间线模式步骤生成
    - 处理文件模式步骤生成
    """

    def __init__(self, collector):
        """初始化策略
        
        Args:
            collector: 采集器实例
        """
        self.collector = collector

    def get_or_create_plan(self, task_name: str):
        """获取或创建计划
        
        根据任务名称和策略配置获取或创建计划。
        
        Args:
            task_name: 任务名称
            
        Returns:
            (PlanInfo, bool): 计划信息和是否为新计划
        """
        matching = self.collector.strategy.get("matching", "code" if self.collector.process_dir else "timeline")
        code_pattern = self.collector.strategy.get("code_pattern", self.collector.process_dir or "*")
        trade_date_pattern = self.collector.strategy.get("trade_date_pattern", "today")
        timeline_cut = self.collector.strategy.get("timeline_cut", "day")
        business_type = self.collector.strategy.get("business_type", "行情")

        row = self.collector._plan_dao.get_by_params(
            task_name, business_type, self.collector.source or "local", matching, code_pattern, trade_date_pattern, timeline_cut
        )

        if row:
            return PlanInfo(**row), False

        plan_id = self.collector._plan_dao.create(
            task_name,
            self.collector.source or "local",
            business_type,
            matching,
            code_pattern,
            trade_date_pattern,
            timeline_cut,
        )
        row = self.collector._plan_dao.get_by_id(plan_id)
        return PlanInfo(**row), True

    def generate_steps(self, plan_info: PlanInfo) -> List[dict]:
        """生成步骤
        
        根据计划信息和配置生成步骤。
        
        Args:
            plan_info: 计划信息
            
        Returns:
            List[dict]: 步骤列表
        """
        if self.collector.process_dir and not self.collector.reader_enabled:
            return self.generate_process_file_steps()
        if plan_info.matching_strategy == "code":
            return self.generate_code_steps(plan_info)
        return self.generate_timeline_steps(plan_info)

    def generate_code_steps(self, plan_info: PlanInfo) -> List[dict]:
        """生成代码模式步骤
        
        为代码模式生成步骤。
        
        Args:
            plan_info: 计划信息
            
        Returns:
            List[dict]: 步骤列表
        """
        steps = []
        timeline_cut = plan_info.timeline_cut_strategy
        start_date, end_date = self.collector.utils.parse_date_pattern(plan_info.trade_date_pattern)
        codes = self.collector.utils.resolve_code_pattern(plan_info.code_pattern)

        # 验证 timeline_cut 是否合法
        from src.config import VALID_TIMELINE_CUTS
        if timeline_cut not in VALID_TIMELINE_CUTS:
            raise ValueError(f"Invalid timeline_cut: '{timeline_cut}'. Must be one of: {sorted(VALID_TIMELINE_CUTS)}")
        
        if timeline_cut.endswith("m"):
            freq = int(timeline_cut[:-1])
            for code in codes:
                steps.append(
                    {
                        Columns.STEP_CODE: code,
                        Columns.STEP_FREQ: freq,
                        Columns.STEP_TIMELINE_START: start_date,
                        Columns.STEP_TIMELINE_END: end_date,
                    }
                )
        else:
            period = Periods.TIMELINE_CUT_MAP.get(timeline_cut, Periods.DAY)
            for code in codes:
                steps.append(
                    {
                        Columns.STEP_CODE: code,
                        Columns.STEP_PERIOD: period,
                        Columns.STEP_TIMELINE_START: start_date,
                        Columns.STEP_TIMELINE_END: end_date,
                    }
                )
        return steps

    def generate_timeline_steps(self, plan_info: PlanInfo) -> List[dict]:
        """生成时间线模式步骤
        
        为时间线模式生成步骤。
        
        Args:
            plan_info: 计划信息
            
        Returns:
            List[dict]: 步骤列表
        """
        # timeline模式下，code_pattern只能是*
        if plan_info.code_pattern != "*":
            from .collector import CollectorError
            raise CollectorError(f"timeline模式下code_pattern只能是'*'，当前值: {plan_info.code_pattern}")
        
        start_date, end_date = self.collector.utils.parse_date_pattern(plan_info.trade_date_pattern)
        dates = self.collector.utils.generate_dates(start_date, end_date, plan_info.timeline_cut_strategy)
        period = Periods.TIMELINE_CUT_MAP.get(plan_info.timeline_cut_strategy, Periods.DAY)
        steps = [{Columns.STEP_PERIOD: period, Columns.STEP_TIMELINE_DATE: value} for value in dates]
        logger.info(f"Generated {len(steps)} timeline steps for dates {start_date} to {end_date}")
        return steps

    def generate_process_file_steps(self) -> List[dict]:
        """生成处理文件模式步骤
        
        为处理文件模式生成步骤。
        
        Returns:
            List[dict]: 步骤列表
        """
        process_root = Path(self.collector.process_dir)
        if not process_root.exists():
            return []

        steps: list[dict] = []
        for csv_file in sorted(process_root.glob("*.csv")):
            if csv_file.stem.endswith("_mapped"):
                continue
            step = self.parse_process_file_step(csv_file)
            if step is None:
                logger.warning("Skipping process file with unsupported name: %s", csv_file)
                continue
            steps.append(step)
        return steps

    def parse_process_file_step(self, csv_file: Path) -> Optional[dict]:
        """解析处理文件步骤
        
        从CSV文件名解析步骤信息。
        
        Args:
            csv_file: CSV文件路径
            
        Returns:
            Optional[dict]: 步骤信息
        """
        from datetime import datetime
        
        stem = csv_file.stem
        if stem.endswith("_mapped"):
            return None

        parts = stem.split("__")
        if len(parts) < 3 or not re.fullmatch(r"step_\d+", parts[0]):
            return None

        last_token = parts[-1]
        body = parts[1:-1]
        step: dict = {"csv_file_path": str(csv_file)}

        if re.fullmatch(r"\d+m", last_token):
            freq = int(last_token[:-1])
            # 验证频率值是否合法
            valid_freqs = {1, 5, 15, 30, 60, 120}
            if freq not in valid_freqs:
                logger.warning(f"Invalid frequency value: {freq} in filename {csv_file.name}")
            step["freq"] = freq
        else:
            step["period"] = last_token

        if not body:
            return None

        timeline_token = body[-1]
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}_\d{4}-\d{2}-\d{2}", timeline_token):
            start_raw, end_raw = timeline_token.split("_", 1)
            step["timeline_start"] = datetime.strptime(start_raw, "%Y-%m-%d").date()
            step["timeline_end"] = datetime.strptime(end_raw, "%Y-%m-%d").date()
            code_parts = body[:-1]
            if code_parts:
                step["code"] = "__".join(code_parts)
            return step

        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", timeline_token):
            step["timeline_date"] = datetime.strptime(timeline_token, "%Y-%m-%d").date()
            code_parts = body[:-1]
            if code_parts:
                step["code"] = "__".join(code_parts)
            return step

        return None
