"""采集器执行器模块"""
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime

from .context import ExecutionContext, _InternalStepContext
from src.utils.logger import get_logger, log_execution_time, StructuredLog
from src.utils.alert import get_global_alert_manager

logger = get_logger(__name__)

# 获取全局告警管理器
_alert_manager = get_global_alert_manager()


class CollectorExecutor:
    """采集器执行器
    
    负责执行相关的逻辑，包括：
    - 执行循环
    - 同步执行
    - 异步线程池执行
    - 内部步骤处理
    """

    def __init__(self, collector):
        """初始化执行器
        
        Args:
            collector: 采集器实例
        """
        self.collector = collector

    def execute_loop(self, exec_ctx: ExecutionContext) -> dict:
        """执行循环
        
        根据配置选择执行模式：
        - 异步线程池模式
        - 后台进程模式
        - 同步模式
        
        Args:
            exec_ctx: 执行上下文
            
        Returns:
            执行结果
        """
        if self.collector.mode == "async" and self.collector.concurrent and self.collector.async_mode in {"thread", "thread_pool"}:
            return self.execute_async_thread_pool(exec_ctx)
        if self.collector.mode == "async" and self.collector.async_mode == "daemon":
            return self.execute_process_only(exec_ctx, threaded=self.collector.concurrent)
        return self.execute_sync(exec_ctx)

    def execute_sync(self, exec_ctx: ExecutionContext) -> dict:
        """同步执行
        
        同步执行步骤，一个步骤完成后再执行下一个步骤。
        
        Args:
            exec_ctx: 执行上下文
            
        Returns:
            执行结果
        """
        result = {"success": 0, "failed": 0, "total": 0}

        while True:
            internal = None
            try:
                if self.collector.reader_enabled:
                    logger.debug("Reading data with reader...")
                    self.collector.reader.read(exec_ctx)
                    if not exec_ctx._has_current_step():
                        logger.debug("No current step available, breaking loop")
                        break
                    logger.debug("Detaching current step...")
                    internal = exec_ctx._detach_current_step()
                else:
                    logger.debug("Claiming next step...")
                    internal = exec_ctx._claim_next_step()
                    if internal is None:
                        logger.debug("No next step available, breaking loop")
                        break
                    logger.debug("Ending step...")
                    exec_ctx.end_step()

                logger.debug("Processing internal step...")
                result["total"] += 1
                self.process_internal_step(exec_ctx, internal)
                result["success"] += 1
                logger.debug("Step processed successfully")
            except Exception as exc:
                logger.error("Step failed: %s", exc)
                result["failed"] += 1
                
                # 检查是否有当前步骤或已获取的 internal 步骤
                if internal:
                    # 标记已获取的步骤为错误
                    try:
                        internal.mark_error(str(exc))
                    except Exception as mark_error_exc:
                        logger.error("Failed to mark step as error: %s", mark_error_exc)
                elif exec_ctx._has_current_step():
                    # 标记当前步骤为错误
                    try:
                        current_internal = exec_ctx._detach_current_step()
                        if current_internal:
                            current_internal.mark_error(str(exc))
                    except Exception as mark_error_exc:
                        logger.error("Failed to mark current step as error: %s", mark_error_exc)
                
                # 检查失败策略
                if self.collector.failure_strategy == "terminate":
                    logger.error("Failure strategy is 'terminate', stopping execution")
                    break
                
                # 检查最大失败次数
                if result["failed"] >= self.collector.max_failures:
                    logger.error(f"Maximum failures ({self.collector.max_failures}) reached, stopping execution")
                    break
        return result

    def execute_async_thread_pool(self, exec_ctx: ExecutionContext) -> dict:
        """异步线程池执行
        
        使用线程池并发执行步骤。
        
        Args:
            exec_ctx: 执行上下文
            
        Returns:
            执行结果
        """
        result = {"success": 0, "failed": 0, "total": 0}
        max_workers = self.collector.thread_pool.get("max_size", self.collector.thread_pool.get("core_size", 4))
        max_workers = max(1, max_workers)
        futures = set()

        with ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix=self.collector.thread_pool.get("thread_name_prefix", "collect")) as executor:
            while True:
                internal = None
                try:
                    if self.collector.reader_enabled:
                        logger.debug("Reading data with reader...")
                        self.collector.reader.read(exec_ctx)
                        if not exec_ctx._has_current_step():
                            logger.debug("No current step available, breaking loop")
                            break
                        logger.debug("Detaching current step...")
                        internal = exec_ctx._detach_current_step()
                    else:
                        logger.debug("Claiming next step...")
                        internal = exec_ctx._claim_next_step()
                        if internal is None:
                            logger.debug("No next step available, breaking loop")
                            break
                        logger.debug("Ending step...")
                        exec_ctx.end_step()

                    result["total"] += 1
                    futures.add(executor.submit(self.process_internal_step, exec_ctx, internal))

                    if len(futures) >= max_workers:
                        done, futures = wait(futures, return_when=FIRST_COMPLETED)
                        for future in done:
                            try:
                                future.result()
                                result["success"] += 1
                            except Exception as exc:
                                logger.error("Step failed: %s", exc)
                                result["failed"] += 1
                                
                                # 检查失败策略
                                if self.collector.failure_strategy == "terminate":
                                    logger.error("Failure strategy is 'terminate', stopping execution")
                                    raise
                                
                                # 检查最大失败次数
                                if result["failed"] >= self.collector.max_failures:
                                    logger.error(f"Maximum failures ({self.collector.max_failures}) reached, stopping execution")
                                    raise
                except Exception as exc:
                    logger.error("Step failed: %s", exc)
                    result["failed"] += 1
                    
                    # 检查是否有当前步骤或已获取的 internal 步骤
                    if internal:
                        # 标记已获取的步骤为错误
                        try:
                            internal.mark_error(str(exc))
                        except Exception as mark_error_exc:
                            logger.error("Failed to mark step as error: %s", mark_error_exc)
                    elif exec_ctx._has_current_step():
                        # 标记当前步骤为错误
                        try:
                            current_internal = exec_ctx._detach_current_step()
                            if current_internal:
                                current_internal.mark_error(str(exc))
                        except Exception as mark_error_exc:
                            logger.error("Failed to mark current step as error: %s", mark_error_exc)
                    
                    # 检查失败策略
                    if self.collector.failure_strategy == "terminate":
                        logger.error("Failure strategy is 'terminate', stopping execution")
                        raise
                    
                    # 检查最大失败次数
                    if result["failed"] >= self.collector.max_failures:
                        logger.error(f"Maximum failures ({self.collector.max_failures}) reached, stopping execution")
                        raise

            for future in futures:
                try:
                    future.result()
                    result["success"] += 1
                except Exception as exc:
                    logger.error("Step failed: %s", exc)
                    result["failed"] += 1
                    
                    # 检查失败策略
                    if self.collector.failure_strategy == "terminate":
                        logger.error("Failure strategy is 'terminate', stopping execution")
                        raise
                    
                    # 检查最大失败次数
                    if result["failed"] >= self.collector.max_failures:
                        logger.error(f"Maximum failures ({self.collector.max_failures}) reached, stopping execution")
                        raise
        return result

    def execute_process_only(self, exec_ctx: ExecutionContext, threaded: bool = False) -> dict:
        """仅处理模式执行
        
        根据threaded参数选择同步或异步执行。
        
        Args:
            exec_ctx: 执行上下文
            threaded: 是否使用线程池
            
        Returns:
            执行结果
        """
        return self.execute_sync(exec_ctx) if not threaded else self.execute_async_thread_pool(exec_ctx)

    @log_execution_time
    def process_internal_step(self, exec_ctx: ExecutionContext, internal: _InternalStepContext) -> None:
        """处理内部步骤
        
        处理单个步骤的映射和写入操作。
        
        Args:
            exec_ctx: 执行上下文
            internal: 内部步骤上下文
        """
        step_exec_ctx = exec_ctx._bind_step(internal)
        mapper_ctx = step_exec_ctx.get_mapper_step_context()
        writer_ctx = step_exec_ctx.get_writer_step_context()
        
        step_info = internal.get_step_info()
        step_id = f"step_{step_info.id}_{datetime.now().strftime('%H%M%S')}"
        
        try:
            # 记录步骤开始
            StructuredLog.log_task_start(
                "Step processing",
                task_id=step_id,
                extra_data={
                    "step_id": step_info.id,
                    "table_name": internal.get_table_name(),
                    "code": step_info.code,
                    "period": step_info.period,
                    "timeline_date": str(step_info.timeline_date)
                }
            )
            logger.debug("开始处理步骤: ID=%s, 表=%s, 代码=%s, 周期=%s, 日期=%s",
                      step_info.id, internal._get_table_name(), step_info.code, 
                      step_info.period, step_info.timeline_date)

            if self.collector.mapper_enabled:
                logger.debug("执行数据映射...")
                self.collector.mapper.map(step_exec_ctx, mapper_ctx)
                logger.debug("数据映射完成")
            if self.collector.writer_enabled:
                logger.debug("执行数据写入...")
                self.collector.writer.write(step_exec_ctx, writer_ctx)
                logger.debug("数据写入完成")
            
            # 记录步骤成功
            StructuredLog.log_task_end(
                "Step processing",
                task_id=step_id,
                success=True,
                extra_data={"step_id": step_info.id}
            )
            logger.debug("步骤处理成功: ID=%s", step_info.id)
        except Exception as exc:
            error_msg = str(exc)
            internal.mark_error(error_msg)
            
            # 记录步骤失败
            StructuredLog.log_task_end(
                "Step processing",
                task_id=step_id,
                success=False,
                extra_data={
                    "step_id": step_info.id,
                    "error": error_msg
                }
            )
            logger.error("步骤处理失败: ID=%s, 错误: %s", step_info.id, error_msg)
            
            # 发送步骤失败告警
            _alert_manager.task_failed(
                task_name="Step processing",
                task_id=step_id,
                error_message=error_msg
            )
            
            raise
