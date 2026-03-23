"""采集器实现"""
import os
from datetime import datetime, date
from typing import Optional, List
import logging
from concurrent.futures import ThreadPoolExecutor

from .database import Database, PlanDao, StepDao
from .reader import ReaderFactory
from .mapper import MapperFactory
from .writer import WriterFactory
from .context import ExecutionContext, PlanInfo, StepInfo


logger = logging.getLogger(__name__)


class CollectorError(Exception):
    """采集器基础异常"""
    pass


class Collector:
    """数据采集器 - 基于 StepContext 的执行方式"""

    def __init__(self, config: dict):
        self.config = config
        self.task_name = config.get("name")
        self.mode = config.get("mode", "sync")
        self.async_mode = config.get("async_mode", "thread")
        self.work_dir_root = config.get("work_dir", "work")
        self.poll_interval = config.get("poll_interval", 5)

        self.strategy = config.get("strategy", {})
        
        reader_cfg = config.get("reader", {})
        self.source = reader_cfg.get("source", "")
        mapper_cfg = config.get("mapper", {})
        writer_cfg = config.get("writer", {})

        db_cfg = config.get("database", {})
        writer_cfg_with_db = {**writer_cfg, **db_cfg}

        self._db = Database(db_cfg)
        self._plan_dao = PlanDao(self._db)
        self._step_dao = StepDao(self._db)

        self.reader = ReaderFactory.get(self.source, reader_cfg.get("type", ""), reader_cfg)
        self.mapper = MapperFactory.get(mapper_cfg.get("type", ""), mapper_cfg)
        self.writer = WriterFactory.get(writer_cfg_with_db.get("type", "pg"), writer_cfg_with_db)
        
        # 检查 enable 字段
        self.reader_enabled = reader_cfg.get("enable", True)
        self.mapper_enabled = mapper_cfg.get("enable", True)

    def _get_work_dir(self, date_str: str = None) -> str:
        """获取工作目录: work/task_name/source/type/"""
        return os.path.join(self.work_dir_root, self.task_name, self.source, self.reader.reader_type)

    def execute(self, task_name: str = None) -> dict:
        """
        基于上下文的执行方式
        1. 查询/创建 jnl_plan
        2. 解析配置生成步骤列表，批量插入日志表
        3. 创建 ExecutionContext
        4. 循环调用 reader.read(execution_context) 处理每个步骤
        5. 更新 plan 状态
        """
        task_name = task_name or self.task_name
        
        try:
            plan_info, is_new = self._get_or_create_plan(task_name)
            if not plan_info:
                return {"error": "Failed to create plan"}
            
            if is_new:
                steps = self._generate_steps(plan_info)
                if steps:
                    self._batch_insert_steps(plan_info, steps)
                    self._plan_dao.update_status(plan_info.id, 'running')
            
            if plan_info.status == 'initializing':
                self._plan_dao.update_status(plan_info.id, 'running')
            
            plan_info.status = 'running'
            exec_ctx = ExecutionContext(plan_info, self._db, self._step_dao, self.mode)
            
            pending_count = exec_ctx.get_pending_count()
            if pending_count == 0 and not is_new:
                self._plan_dao.update_status(plan_info.id, 'finished')
                return {"success": 0, "failed": 0, "total": 0, "message": "No pending steps"}
            
            result = self._execute_loop(exec_ctx)
            
            # 检查是否还有待处理的步骤
            pending_count = exec_ctx.get_pending_count()
            if pending_count == 0:
                self._plan_dao.update_status(plan_info.id, 'finished')
                logger.info(f"Plan {plan_info.id} completed successfully")
            else:
                # 还有待处理的步骤，保持运行状态
                logger.info(f"Plan {plan_info.id} has {pending_count} pending steps, keeping status as running")
            
            return result
        except Exception as e:
            logger.error(f"Collector execution failed: {e}")
            return {"error": str(e)}

    def execute_with_context(self, task_name: str = None) -> dict:
        """向后兼容别名"""
        return self.execute(task_name)

    def _get_or_create_plan(self, task_name: str):
        """查询或创建 jnl_plan"""
        matching = self.strategy.get('matching', 'timeline')
        code_pattern = self.strategy.get('code_pattern', '*')
        trade_date_pattern = self.strategy.get('trade_date_pattern', 'today')
        timeline_cut = self.strategy.get('timeline_cut', 'day')
        business_type = self.strategy.get('business_type', '行情')
        
        row = self._plan_dao.get_by_params(
            business_type, self.source, code_pattern, trade_date_pattern, timeline_cut
        )
        
        if row:
            return PlanInfo(
                id=row["id"],
                name=row["name"],
                source=row["source"],
                business_type=row["business_type"],
                matching_strategy=row["matching_strategy"],
                code_pattern=row["code_pattern"],
                trade_date_pattern=row["trade_date_pattern"],
                timeline_cut_strategy=row["timeline_cut_strategy"],
                status=row["status"],
                created_at=row["created_at"],
                started_at=row["started_at"],
                finished_at=row["finished_at"]
            ), False
        
        plan_id = self._plan_dao.create(
            task_name, self.source, business_type, matching,
            code_pattern, trade_date_pattern, timeline_cut
        )
        
        row = self._plan_dao.get_by_id(plan_id)
        
        return PlanInfo(
            id=row["id"],
            name=row["name"],
            source=row["source"],
            business_type=row["business_type"],
            matching_strategy=row["matching_strategy"],
            code_pattern=row["code_pattern"],
            trade_date_pattern=row["trade_date_pattern"],
            timeline_cut_strategy=row["timeline_cut_strategy"],
            status=row["status"],
            created_at=row["created_at"],
            started_at=row["started_at"],
            finished_at=row["finished_at"]
        ), True

    def _generate_steps(self, plan_info: PlanInfo) -> List[dict]:
        """生成步骤列表"""
        if plan_info.matching_strategy == 'code':
            return self._generate_code_steps(plan_info)
        else:
            return self._generate_timeline_steps(plan_info)

    def _generate_code_steps(self, plan_info: PlanInfo) -> List[dict]:
        """生成编码步骤"""
        steps = []
        
        timeline_cut = plan_info.timeline_cut_strategy
        start_date, end_date = self._parse_date_pattern(plan_info.trade_date_pattern)
        
        codes = self._resolve_code_pattern(plan_info.code_pattern)
        
        if timeline_cut.endswith('m'):
            freq = int(timeline_cut[:-1])
            for code in codes:
                steps.append({
                    'code': code,
                    'freq': freq,
                    'timeline_start': start_date,
                    'timeline_end': end_date
                })
        else:
            period_map = {'day': 'D', 'week': 'W', 'month': 'M', 'quarter': 'Q', 'year': 'Y'}
            period = period_map.get(timeline_cut, 'D')
            for code in codes:
                steps.append({
                    'code': code,
                    'period': period,
                    'timeline_start': start_date,
                    'timeline_end': end_date
                })
        
        return steps

    def _generate_timeline_steps(self, plan_info: PlanInfo) -> List[dict]:
        """生成时间线步骤"""
        steps = []
        
        timeline_cut = plan_info.timeline_cut_strategy
        start_date, end_date = self._parse_date_pattern(plan_info.trade_date_pattern)
        
        dates = self._generate_dates(start_date, end_date, timeline_cut)
        
        period_map = {'day': 'D', 'week': 'W', 'month': 'M', 'quarter': 'Q', 'year': 'Y'}
        period = period_map.get(timeline_cut, 'D')
        
        for d in dates:
            steps.append({
                'period': period,
                'timeline_date': d
            })
        
        return steps

    def _parse_date_pattern(self, pattern: str):
        """解析日期模式"""
        from datetime import timedelta
        today = date.today()
        
        if pattern == 'today':
            return (today, today)
        
        if '~' in pattern:
            parts = pattern.split('~')
            start = parts[0] if parts[0] else None
            end = parts[1] if parts[1] else None
            
            if start == 'toyear':
                start_date = date(today.year, 1, 1)
            elif start == 'tomonth':
                start_date = date(today.year, today.month, 1)
            elif start == 'toweek':
                start_date = today - timedelta(days=today.weekday())
            elif start:
                start_date = datetime.strptime(start, '%Y%m%d').date()
            else:
                start_date = date(1970, 1, 1)
            
            if end == 'today-1':
                end_date = today - timedelta(days=1)
            elif end == 'today':
                end_date = today
            elif end:
                end_date = datetime.strptime(end, '%Y%m%d').date()
            else:
                end_date = today
            
            return (start_date, end_date)
        
        try:
            d = datetime.strptime(pattern, '%Y%m%d').date()
            return (d, d)
        except:
            return (today, today)

    def _generate_dates(self, start_date: date, end_date: date, timeline_cut: str):
        """生成日期列表"""
        from datetime import timedelta
        
        dates = []
        current = start_date
        
        while current <= end_date:
            dates.append(current)
            
            if timeline_cut == 'day':
                current += timedelta(days=1)
            elif timeline_cut == 'week':
                current += timedelta(days=7)
            elif timeline_cut == 'month':
                if current.month == 12:
                    current = date(current.year + 1, 1, 1)
                else:
                    current = date(current.year, current.month + 1, 1)
            elif timeline_cut == 'quarter':
                month = ((current.month - 1) // 3 + 1) * 3 + 1
                if month > 12:
                    current = date(current.year + 1, month - 12, 1)
                else:
                    current = date(current.year, month, 1)
            elif timeline_cut == 'year':
                current = date(current.year + 1, 1, 1)
            else:
                current += timedelta(days=1)
        
        return dates

    def _resolve_code_pattern(self, pattern: str) -> List[str]:
        """解析代码模式"""
        if pattern == '*':
            return ['600000.SH', '000001.SZ']
        
        return [pattern]

    def _batch_insert_steps(self, plan_info: PlanInfo, steps: List[dict]):
        """批量插入步骤"""
        # 对于行情类型，一次性加载所有交易日到内存
        trading_days = set()
        if plan_info.business_type == '行情' and plan_info.matching_strategy == 'timeline':
            trading_days = set(self._step_dao.get_all_trading_days())
            logger.info(f"Loaded {len(trading_days)} trading days into memory")
        
        if plan_info.matching_strategy == 'code':
            timeline_cut = plan_info.timeline_cut_strategy
            if timeline_cut.endswith('m'):
                table_name = 'jnl_code_min'
                for step in steps:
                    self._step_dao.insert_step(table_name, plan_info.id, **{
                        'code': step['code'],
                        'freq': step['freq'],
                        'timeline_start': step['timeline_start'],
                        'timeline_end': step['timeline_end'],
                        'status': 'pending'
                    })
            else:
                table_name = 'jnl_code_period'
                for step in steps:
                    self._step_dao.insert_step(table_name, plan_info.id, **{
                        'code': step['code'],
                        'period': step['period'],
                        'timeline_start': step['timeline_start'],
                        'timeline_end': step['timeline_end'],
                        'status': 'pending'
                    })
        else:
            table_name = 'jnl_timeline_period'
            for step in steps:
                # 对于行情类型，检查是否为交易日
                if plan_info.business_type == '行情' and trading_days:
                    timeline_date = step['timeline_date']
                    if timeline_date not in trading_days:
                        logger.info(f"Skip non-trading day: {timeline_date}")
                        continue
                elif plan_info.business_type == '行情' and not trading_days:
                    # 如果没有加载到交易日数据，不进行过滤
                    logger.warning("No trading days loaded from t_trading_calendar, skipping trading day check")
                
                self._step_dao.insert_step(table_name, plan_info.id, **{
                    'period': step['period'],
                    'timeline_date': step['timeline_date'],
                    'status': 'pending'
                })

    def _execute_loop(self, exec_ctx: ExecutionContext) -> dict:
        """执行循环 - read/map/write 均无返回值，通过 context 交互"""
        result = {
            'success': 0,
            'failed': 0,
            'total': 0
        }
        
        work_dir = self._get_work_dir()
        os.makedirs(work_dir, exist_ok=True)
        
        # 检查是否有可用的组件
        if not self.reader_enabled and not self.mapper_enabled:
            logger.info("No components enabled, exiting loop")
            result['message'] = "Reader is disabled and Mapper is disabled"
            return result
        
        while True:
            try:
                # 只有reader启用时才执行read
                if self.reader_enabled:
                    self.reader.read(exec_ctx)
                else:
                    # reader未启用时，尝试获取当前步骤（可能是异步处理的步骤）
                    if not exec_ctx.has_current_step():
                        # 尝试获取状态为 processing 的步骤
                        if not exec_ctx.get_processing_step():
                            logger.info("No processing steps available, exiting loop")
                            break
                
                if not exec_ctx.has_current_step():
                    break
                
                result['total'] += 1
                
                # 只有mapper启用时才执行map
                if self.mapper_enabled:
                    mapper_step_ctx = exec_ctx.get_mapper_step_context()
                    self.mapper.map(exec_ctx, mapper_step_ctx)
                
                # 始终执行writer（如果有数据需要写入）
                writer_step_ctx = exec_ctx.get_writer_step_context()
                self.writer.write(exec_ctx, writer_step_ctx)
                
                result['success'] += 1
                
                exec_ctx.end_step()
                
            except StopIteration:
                break
            except Exception as e:
                logger.error(f"Step failed: {e}")
                result['failed'] += 1
                exec_ctx.end_step()
        
        return result

    def _process_async_step(self, exec_ctx: ExecutionContext):
        """处理异步步骤 - Mapper + Writer"""
        try:
            mapper_step_ctx = exec_ctx.get_mapper_step_context()
            self.mapper.map(exec_ctx, mapper_step_ctx)
            
            writer_step_ctx = exec_ctx.get_writer_step_context()
            self.writer.write(exec_ctx, writer_step_ctx)
        except Exception as e:
            logger.error(f"Async step failed: {e}")
            exec_ctx.mark_current_step_error(str(e))


class CollectorFactory:
    """采集器工厂"""

    @classmethod
    def create(cls, config: dict) -> Collector:
        return Collector(config)
