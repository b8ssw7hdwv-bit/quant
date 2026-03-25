"""采集器实现"""
import logging
import os
import re
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import date, datetime
from pathlib import Path
from typing import List, Optional

from .context import ExecutionContext, MapperStepContext, PlanInfo, StepInfo, WriterStepContext, _InternalStepContext
from .database import Database, PlanDao, StepDao
from .mapper import MapperFactory
from .reader import ReaderFactory
from .writer import WriterFactory


logger = logging.getLogger(__name__)


class CollectorError(Exception):
    """采集器基础异常"""


class Collector:
    """数据采集器 - 基于 StepContext 的执行方式"""

    def __init__(self, config: dict):
        self.config = config
        self.task_name = config.get("name")
        self.mode = config.get("mode", "sync")
        self.async_mode = config.get("async_mode", "thread_pool")
        self.concurrent = config.get("concurrent", self.mode == "async")
        self.work_dir_root = config.get("work_dir", "work")
        self.poll_interval = config.get("poll_interval", 5)
        self.process_dir = config.get("process_dir", "")
        self.thread_pool = config.get("thread_pool", {})
        self.max_retries = config.get("max_retries", 3)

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

        self.reader = ReaderFactory.get(self.source, reader_cfg.get("type", ""), reader_cfg) if reader_cfg.get("source") else None
        self.mapper = MapperFactory.get(mapper_cfg.get("type", ""), mapper_cfg)
        self.writer = WriterFactory.get(writer_cfg_with_db.get("type", "pg"), writer_cfg_with_db)

        self.reader_enabled = reader_cfg.get("enable", True) and self.reader is not None
        self.mapper_enabled = mapper_cfg.get("enable", True)
        self.writer_enabled = writer_cfg.get("enable", True)

    def _get_work_dir(self, date_str: str = None) -> str:
        reader_type = self.reader.reader_type if self.reader else "process"
        source = self.source or "local"
        return os.path.join(self.work_dir_root, self.task_name, source, reader_type)

    def execute(self, task_name: str = None) -> dict:
        task_name = task_name or self.task_name
        plan_info = None

        try:
            plan_info, is_new = self._get_or_create_plan(task_name)
            if not plan_info:
                return {"error": "Failed to create plan"}

            if is_new:
                steps = self._generate_steps(plan_info)
                if steps:
                    self._batch_insert_steps(plan_info, steps)
                self._plan_dao.update_status(plan_info.id, "running")
            elif plan_info.status in {"initializing", "finished", "error"}:
                self._plan_dao.update_status(plan_info.id, "running")

            exec_ctx = ExecutionContext(
                plan_info,
                self._db,
                self._step_dao,
                self.mode,
                self._get_work_dir(),
                self.max_retries,
            )
            recovered = exec_ctx.recover_processing_steps()
            if recovered:
                logger.warning("Recovered %s processing steps for plan %s", recovered, plan_info.id)

            if not self.reader_enabled and not self.mapper_enabled:
                self._plan_dao.update_status(plan_info.id, "error")
                return {"success": 0, "failed": 0, "total": 0, "message": "Reader is disabled and Mapper is disabled"}

            result = self._execute_loop(exec_ctx)
            pending_count = exec_ctx.get_pending_count()
            processing_count = exec_ctx.get_processing_count()
            error_count = exec_ctx.get_error_count()

            if pending_count == 0 and processing_count == 0:
                if error_count == 0:
                    self._plan_dao.update_status(plan_info.id, "finished")
                else:
                    self._plan_dao.update_status(plan_info.id, "error")
            else:
                self._plan_dao.update_status(plan_info.id, "running")

            result["pending"] = pending_count
            result["processing"] = processing_count
            result["error"] = error_count
            return result
        except Exception as exc:
            if plan_info is not None:
                try:
                    self._plan_dao.update_status(plan_info.id, "error")
                except Exception:
                    logger.exception("Failed to update plan %s status to error", plan_info.id)
            logger.exception("Collector execution failed")
            return {"error": str(exc)}

    def execute_with_context(self, task_name: str = None) -> dict:
        return self.execute(task_name)

    def _get_or_create_plan(self, task_name: str):
        matching = self.strategy.get("matching", "code" if self.process_dir else "timeline")
        code_pattern = self.strategy.get("code_pattern", self.process_dir or "*")
        trade_date_pattern = self.strategy.get("trade_date_pattern", "today")
        timeline_cut = self.strategy.get("timeline_cut", "day")
        business_type = self.strategy.get("business_type", "行情")

        row = self._plan_dao.get_by_params(
            task_name, business_type, self.source or "local", matching, code_pattern, trade_date_pattern, timeline_cut
        )

        if row:
            return PlanInfo(**row), False

        plan_id = self._plan_dao.create(
            task_name,
            self.source or "local",
            business_type,
            matching,
            code_pattern,
            trade_date_pattern,
            timeline_cut,
        )
        row = self._plan_dao.get_by_id(plan_id)
        return PlanInfo(**row), True

    def _generate_steps(self, plan_info: PlanInfo) -> List[dict]:
        if self.process_dir and not self.reader_enabled:
            return self._generate_process_file_steps()
        if plan_info.matching_strategy == "code":
            return self._generate_code_steps(plan_info)
        return self._generate_timeline_steps(plan_info)

    def _generate_code_steps(self, plan_info: PlanInfo) -> List[dict]:
        steps = []
        timeline_cut = plan_info.timeline_cut_strategy
        start_date, end_date = self._parse_date_pattern(plan_info.trade_date_pattern)
        codes = self._resolve_code_pattern(plan_info.code_pattern)

        if timeline_cut.endswith("m"):
            freq = int(timeline_cut[:-1])
            for code in codes:
                steps.append(
                    {
                        "code": code,
                        "freq": freq,
                        "timeline_start": start_date,
                        "timeline_end": end_date,
                    }
                )
        else:
            period_map = {"day": "D", "week": "W", "month": "M", "quarter": "Q", "year": "Y"}
            period = period_map.get(timeline_cut, "D")
            for code in codes:
                steps.append(
                    {
                        "code": code,
                        "period": period,
                        "timeline_start": start_date,
                        "timeline_end": end_date,
                    }
                )
        return steps

    def _generate_timeline_steps(self, plan_info: PlanInfo) -> List[dict]:
        start_date, end_date = self._parse_date_pattern(plan_info.trade_date_pattern)
        dates = self._generate_dates(start_date, end_date, plan_info.timeline_cut_strategy)
        period_map = {"day": "D", "week": "W", "month": "M", "quarter": "Q", "year": "Y"}
        period = period_map.get(plan_info.timeline_cut_strategy, "D")
        return [{"period": period, "timeline_date": value} for value in dates]

    def _generate_process_file_steps(self) -> List[dict]:
        process_root = Path(self.process_dir)
        if not process_root.exists():
            return []

        steps: list[dict] = []
        for csv_file in sorted(process_root.glob("*.csv")):
            if csv_file.stem.endswith("_mapped"):
                continue
            step = self._parse_process_file_step(csv_file)
            if step is None:
                logger.warning("Skipping process file with unsupported name: %s", csv_file)
                continue
            steps.append(step)
        return steps

    def _parse_process_file_step(self, csv_file: Path) -> Optional[dict]:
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
            step["freq"] = int(last_token[:-1])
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

    def _parse_date_pattern(self, pattern: str):
        from datetime import timedelta

        today = date.today()
        if pattern == "today":
            return (today, today)

        if "~" in pattern:
            start_raw, end_raw = pattern.split("~", 1)
            start_date = self._resolve_date_token(start_raw, today, is_start=True)
            end_date = self._resolve_date_token(end_raw, today, is_start=False)
            return (start_date, end_date)

        try:
            value = datetime.strptime(pattern, "%Y%m%d").date()
            return (value, value)
        except ValueError:
            if pattern == "today-1":
                return (today - timedelta(days=1), today - timedelta(days=1))
            return (today, today)

    def _resolve_date_token(self, token: str, today: date, is_start: bool):
        from datetime import timedelta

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

    def _generate_dates(self, start_date: date, end_date: date, timeline_cut: str):
        from datetime import timedelta

        dates = []
        current = start_date
        while current <= end_date:
            dates.append(current)
            if timeline_cut == "day":
                current += timedelta(days=1)
            elif timeline_cut == "week":
                current += timedelta(days=7)
            elif timeline_cut == "month":
                current = date(current.year + (current.month // 12), (current.month % 12) + 1, 1)
            elif timeline_cut == "quarter":
                month = current.month + 3
                current = date(current.year + ((month - 1) // 12), ((month - 1) % 12) + 1, 1)
            elif timeline_cut == "year":
                current = date(current.year + 1, 1, 1)
            else:
                current += timedelta(days=1)
        return dates

    def _resolve_code_pattern(self, pattern: str) -> List[str]:
        table_name = "base_index" if self.reader and "index" in self.reader.reader_type else "base_stock"
        code_column = "code"

        if not self._db.table_exists(table_name):
            if pattern == "*":
                raise CollectorError(f"Universe table '{table_name}' is required for code_pattern='*'")
            return [pattern]

        if pattern == "*":
            sql = f"SELECT {code_column} FROM {table_name} ORDER BY {code_column}"
            rows = self._db.execute(sql) or []
            return [row[0] for row in rows]

        like_pattern = None
        if pattern.startswith("*."):
            suffix = pattern[2:]
            like_pattern = f"%.{suffix}"
        elif "*" in pattern:
            like_pattern = pattern.replace("*", "%")

        if like_pattern is not None:
            sql = f"SELECT {code_column} FROM {table_name} WHERE {code_column} LIKE %s ORDER BY {code_column}"
            rows = self._db.execute(sql, (like_pattern,)) or []
            return [row[0] for row in rows]
        return [pattern]

    def _batch_insert_steps(self, plan_info: PlanInfo, steps: List[dict]):
        """批量插入步骤（使用高性能批量插入）"""
        trading_days = set()
        if plan_info.business_type == "行情" and plan_info.matching_strategy == "timeline":
            trading_days = set(self._step_dao.get_all_trading_days())

        if self.process_dir and not self.reader_enabled:
            # 处理文件模式
            for step in steps:
                if "timeline_date" in step:
                    self._step_dao.insert_step(
                        "jnl_timeline_period",
                        plan_info.id,
                        period=step["period"],
                        timeline_date=step["timeline_date"],
                        csv_file_path=step["csv_file_path"],
                        status="pending",
                    )
                elif "freq" in step:
                    self._step_dao.insert_step(
                        "jnl_code_min",
                        plan_info.id,
                        code=step["code"],
                        freq=step["freq"],
                        timeline_start=step["timeline_start"],
                        timeline_end=step["timeline_end"],
                        csv_file_path=step["csv_file_path"],
                        status="pending",
                    )
                else:
                    self._step_dao.insert_step(
                        "jnl_code_period",
                        plan_info.id,
                        code=step["code"],
                        period=step["period"],
                        timeline_start=step["timeline_start"],
                        timeline_end=step["timeline_end"],
                        csv_file_path=step["csv_file_path"],
                        status="pending",
                    )
            return

        if plan_info.matching_strategy == "code":
            # 代码模式：使用批量插入
            table_name = "jnl_code_min" if plan_info.timeline_cut_strategy.endswith("m") else "jnl_code_period"
            for step in steps:
                step["status"] = "pending"
            self._step_dao.batch_insert_steps(table_name, plan_info.id, steps)
            return

        # 时间线模式：使用批量插入（过滤非交易日）
        steps_to_insert = []
        for step in steps:
            if plan_info.business_type == "行情" and trading_days and step["timeline_date"] not in trading_days:
                continue
            step_with_status = {**step, "status": "pending"}
            steps_to_insert.append(step_with_status)
        
        if steps_to_insert:
            self._step_dao.batch_insert_steps("jnl_timeline_period", plan_info.id, steps_to_insert)

    def _execute_loop(self, exec_ctx: ExecutionContext) -> dict:
        if self.mode == "async" and self.concurrent and self.async_mode in {"thread", "thread_pool"}:
            return self._execute_async_thread_pool(exec_ctx)
        if self.mode == "async" and self.async_mode == "daemon":
            return self._execute_process_only(exec_ctx, threaded=self.concurrent)
        return self._execute_sync(exec_ctx)

    def _execute_sync(self, exec_ctx: ExecutionContext) -> dict:
        result = {"success": 0, "failed": 0, "total": 0}

        while True:
            try:
                if self.reader_enabled:
                    self.reader.read(exec_ctx)
                    if not exec_ctx.has_current_step():
                        break
                    internal = exec_ctx.detach_current_step()
                else:
                    internal = exec_ctx.claim_next_step()
                    if internal is None:
                        break
                    exec_ctx.end_step()

                result["total"] += 1
                self._process_internal_step(exec_ctx, internal)
                result["success"] += 1
            except Exception as exc:
                logger.error("Step failed: %s", exc)
                result["failed"] += 1
        return result

    def _execute_async_thread_pool(self, exec_ctx: ExecutionContext) -> dict:
        result = {"success": 0, "failed": 0, "total": 0}
        max_workers = self.thread_pool.get("max_size", self.thread_pool.get("core_size", 4))
        max_workers = max(1, max_workers)
        futures = set()

        with ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix=self.thread_pool.get("thread_name_prefix", "collect")) as executor:
            while True:
                if self.reader_enabled:
                    self.reader.read(exec_ctx)
                    if not exec_ctx.has_current_step():
                        break
                    internal = exec_ctx.detach_current_step()
                else:
                    internal = exec_ctx.claim_next_step()
                    if internal is None:
                        break
                    exec_ctx.end_step()

                result["total"] += 1
                futures.add(executor.submit(self._process_internal_step, exec_ctx, internal))

                if len(futures) >= max_workers:
                    done, futures = wait(futures, return_when=FIRST_COMPLETED)
                    for future in done:
                        try:
                            future.result()
                            result["success"] += 1
                        except Exception:
                            result["failed"] += 1

            for future in futures:
                try:
                    future.result()
                    result["success"] += 1
                except Exception:
                    result["failed"] += 1
        return result

    def _execute_process_only(self, exec_ctx: ExecutionContext, threaded: bool = False) -> dict:
        return self._execute_sync(exec_ctx) if not threaded else self._execute_async_thread_pool(exec_ctx)

    def _process_internal_step(self, exec_ctx: ExecutionContext, internal: _InternalStepContext) -> None:
        step_exec_ctx = exec_ctx.bind_step(internal)
        mapper_ctx = MapperStepContext(internal)
        writer_ctx = WriterStepContext(internal)
        try:
            if self.mapper_enabled:
                self.mapper.map(step_exec_ctx, mapper_ctx)
            if self.writer_enabled:
                self.writer.write(step_exec_ctx, writer_ctx)
        except Exception as exc:
            internal.mark_error(str(exc))
            raise


class CollectorFactory:
    """采集器工厂"""

    @classmethod
    def create(cls, config: dict) -> Collector:
        return Collector(config)
