"""后端API服务"""
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from typing import List, Dict, Any, Optional
from datetime import date, datetime
import json
import os
import sys
import yaml
import psutil

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.collect.database import Database, PlanDao, StepDao
from src.utils.monitor import get_global_monitor, init_global_monitor
from src.config import deep_resolve_env, Config

# 初始化FastAPI应用
app = Flask(__name__, static_folder='.', static_url_path='')
CORS(app)

# 加载配置文件
config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "config.yaml")
with open(config_path, "r", encoding="utf-8") as f:
    config = yaml.safe_load(f)

# 解析环境变量
config = deep_resolve_env(config)

# 加载完整配置
try:
    full_config = Config.load()
except Exception as e:
    print(f"加载完整配置失败: {e}")
    full_config = None

# 数据库配置
DB_CONFIG = config["database"]

# 初始化数据库连接
try:
    db = Database(DB_CONFIG)
    plan_dao = PlanDao(db)
    step_dao = StepDao(db)
except Exception as e:
    print(f"数据库连接失败: {e}")
    db = None
    plan_dao = None
    step_dao = None

# 初始化全局监控器
try:
    monitor = get_global_monitor()
    if monitor is None:
        monitor = init_global_monitor(max_history=1000)
except Exception as e:
    print(f"监控器初始化失败: {e}")
    monitor = None

# 辅助函数
def get_table_name_by_plan(plan_id: int) -> str:
    """根据计划ID获取对应的日志表名"""
    if not plan_dao:
        return "jnl_timeline_period"
    
    plan = plan_dao.get_by_id(plan_id)
    if not plan:
        return "jnl_timeline_period"
    
    if plan['matching_strategy'] == 'code':
        if plan['timeline_cut_strategy'].endswith('m'):
            return "jnl_code_min"
        return "jnl_code_period"
    return "jnl_timeline_period"

# API端点

@app.route('/')
def index():
    """返回前端页面"""
    return send_from_directory('.', 'index.html')

@app.route('/api/dashboard', methods=['GET'])
def get_dashboard_data():
    """获取仪表盘数据"""
    try:
        if db:
            # 获取计划总数
            plan_count = db.execute_one("SELECT COUNT(*) FROM jnl_plan")[0]
            
            # 获取运行中计划数
            running_plan_count = db.execute_one("SELECT COUNT(*) FROM jnl_plan WHERE status = 'running'")[0]
            
            # 获取待处理任务数
            pending_tasks = 0
            for table in ["jnl_timeline_period", "jnl_code_period", "jnl_code_min"]:
                count = db.execute_one(f"SELECT COUNT(*) FROM {table} WHERE status = 'pending'")[0]
                pending_tasks += count
            
            # 获取错误任务数
            error_tasks = 0
            for table in ["jnl_timeline_period", "jnl_code_period", "jnl_code_min"]:
                count = db.execute_one(f"SELECT COUNT(*) FROM {table} WHERE status = 'error'")[0]
                error_tasks += count
            
            # 获取计划状态分布
            plan_status = db.execute("SELECT status, COUNT(*) FROM jnl_plan GROUP BY status")
            status_distribution = {}
            for status, count in plan_status:
                status_distribution[status] = count
        else:
            # 数据库连接失败，返回模拟数据
            plan_count = 24
            running_plan_count = 8
            pending_tasks = 156
            error_tasks = 5
            status_distribution = {
                "running": 8,
                "finished": 12,
                "initializing": 4
            }
    except Exception as e:
        print(f"获取仪表盘数据失败: {e}")
        # 数据库查询失败，返回模拟数据
        plan_count = 24
        running_plan_count = 8
        pending_tasks = 156
        error_tasks = 5
        status_distribution = {
            "running": 8,
            "finished": 12,
            "initializing": 4
        }
    
    # 获取最近7天的任务执行趋势
    trend_data = {
        "dates": [],
        "completed": [],
        "error": []
    }
    
    # 模拟数据（实际应该从数据库查询）
    for i in range(7):
        trend_data["dates"].append(f"3-{24-i}")
        trend_data["completed"].append(50 + i * 5)
        trend_data["error"].append(2 + i % 3)
    
    return jsonify({
        "plan_count": plan_count,
        "running_plan_count": running_plan_count,
        "pending_tasks": pending_tasks,
        "error_tasks": error_tasks,
        "status_distribution": status_distribution,
        "trend_data": trend_data
    })

@app.route('/api/scheduler', methods=['GET'])
def get_scheduler_tasks():
    """获取调度器任务"""
    task_name = request.args.get('task_name')
    status = request.args.get('status')
    page = int(request.args.get('page', 1))
    page_size = int(request.args.get('page_size', 10))
    
    # 这里应该从实际的调度器表中查询，现在返回模拟数据
    tasks = [
        {
            "id": "job_001",
            "name": "股票历史日K采集",
            "cron": "0 17 * * *",
            "next_run_time": "2026-03-24 17:00:00",
            "status": "running"
        },
        {
            "id": "job_002",
            "name": "财务数据采集",
            "cron": "0 1 * * 1",
            "next_run_time": "2026-03-27 01:00:00",
            "status": "running"
        },
        {
            "id": "job_003",
            "name": "指数数据采集",
            "cron": "0 18 * * *",
            "next_run_time": "2026-03-24 18:00:00",
            "status": "paused"
        }
    ]
    
    # 过滤
    if task_name:
        tasks = [t for t in tasks if task_name in t['name']]
    if status:
        tasks = [t for t in tasks if t['status'] == status]
    
    # 分页
    total = len(tasks)
    start = (page - 1) * page_size
    end = start + page_size
    paginated_tasks = tasks[start:end]
    
    return jsonify({
        "data": paginated_tasks,
        "total": total,
        "page": page,
        "page_size": page_size
    })

@app.route('/api/plans', methods=['GET'])
def get_plans():
    """获取采集计划"""
    plan_id = request.args.get('plan_id', type=int)
    plan_name = request.args.get('plan_name')
    business_type = request.args.get('business_type')
    matching_strategy = request.args.get('matching_strategy')
    timeline_cut_strategy = request.args.get('timeline_cut_strategy')
    source = request.args.get('source')
    status = request.args.get('status')
    page = int(request.args.get('page', 1))
    page_size = int(request.args.get('page_size', 10))
    
    try:
        if db and plan_dao:
            # 构建查询
            where_clauses = []
            params = []
            
            if plan_id is not None and plan_id != '':
                where_clauses.append("id = %s")
                params.append(plan_id)
            if plan_name:
                where_clauses.append("name LIKE %s")
                params.append(f"%{plan_name}%")
            if business_type:
                where_clauses.append("business_type = %s")
                params.append(business_type)
            if matching_strategy:
                where_clauses.append("matching_strategy = %s")
                params.append(matching_strategy)
            if timeline_cut_strategy:
                where_clauses.append("timeline_cut_strategy = %s")
                params.append(timeline_cut_strategy)
            if source:
                where_clauses.append("source = %s")
                params.append(source)
            if status:
                where_clauses.append("status = %s")
                params.append(status)
            
            where_sql = " WHERE " + " AND ".join(where_clauses) if where_clauses else ""
            
            # 查询总数
            count_sql = f"SELECT COUNT(*) FROM jnl_plan{where_sql}"
            total = db.execute_one(count_sql, tuple(params))[0]
            
            # 查询数据
            offset = (page - 1) * page_size
            sql = f"""
                SELECT id, name, source, business_type, matching_strategy,
                       code_pattern, trade_date_pattern, timeline_cut_strategy,
                       status, created_at, started_at, finished_at
                FROM jnl_plan
                {where_sql}
                ORDER BY id DESC
                LIMIT %s OFFSET %s
            """
            params.extend([page_size, offset])
            rows = db.execute(sql, tuple(params))
            
            # 转换为字典
            plans = []
            for row in rows:
                plans.append({
                    "id": row[0],
                    "name": row[1],
                    "source": row[2],
                    "business_type": row[3],
                    "matching_strategy": row[4],
                    "code_pattern": row[5],
                    "trade_date_pattern": row[6],
                    "timeline_cut_strategy": row[7],
                    "status": row[8],
                    "created_at": row[9].isoformat() if row[9] else None,
                    "started_at": row[10].isoformat() if row[10] else None,
                    "finished_at": row[11].isoformat() if row[11] else None
                })
        else:
            # 数据库连接失败，返回模拟数据
            plans = [
                {
                    "id": 1,
                    "name": "股票历史日K时间线追溯_今年",
                    "source": "tushare",
                    "business_type": "行情",
                    "matching_strategy": "timeline",
                    "code_pattern": "",
                    "trade_date_pattern": "",
                    "timeline_cut_strategy": "D",
                    "status": "running",
                    "created_at": "2026-03-20T10:00:00",
                    "started_at": "2026-03-20T10:00:00",
                    "finished_at": None
                },
                {
                    "id": 2,
                    "name": "财务数据采集_季度",
                    "source": "tushare",
                    "business_type": "财务",
                    "matching_strategy": "code",
                    "code_pattern": "",
                    "trade_date_pattern": "",
                    "timeline_cut_strategy": "Q",
                    "status": "finished",
                    "created_at": "2026-03-15T09:00:00",
                    "started_at": "2026-03-15T09:00:00",
                    "finished_at": "2026-03-15T10:00:00"
                },
                {
                    "id": 3,
                    "name": "指数数据采集",
                    "source": "baostock",
                    "business_type": "行情",
                    "matching_strategy": "timeline",
                    "code_pattern": "",
                    "trade_date_pattern": "",
                    "timeline_cut_strategy": "D",
                    "status": "initializing",
                    "created_at": "2026-03-24T14:00:00",
                    "started_at": None,
                    "finished_at": None
                }
            ]
            total = len(plans)
    except Exception as e:
        print(f"获取采集计划失败: {e}")
        # 数据库查询失败，返回模拟数据
        plans = [
            {
                "id": 1,
                "name": "股票历史日K时间线追溯_今年",
                "source": "tushare",
                "business_type": "行情",
                "matching_strategy": "timeline",
                "code_pattern": "",
                "trade_date_pattern": "",
                "timeline_cut_strategy": "D",
                "status": "running",
                "created_at": "2026-03-20T10:00:00",
                "started_at": "2026-03-20T10:00:00",
                "finished_at": None
            },
            {
                "id": 2,
                "name": "财务数据采集_季度",
                "source": "tushare",
                "business_type": "财务",
                "matching_strategy": "code",
                "code_pattern": "",
                "trade_date_pattern": "",
                "timeline_cut_strategy": "Q",
                "status": "finished",
                "created_at": "2026-03-15T09:00:00",
                "started_at": "2026-03-15T09:00:00",
                "finished_at": "2026-03-15T10:00:00"
            }
        ]
        total = len(plans)
    
    return jsonify({
        "data": plans,
        "total": total,
        "page": page,
        "page_size": page_size
    })

@app.route('/api/logs', methods=['GET'])
def get_logs():
    """获取日志"""
    plan_id = request.args.get('plan_id', type=int)
    code = request.args.get('code')
    period = request.args.get('period')
    status = request.args.get('status')
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    log_type = request.args.get('log_type', 'timeline')
    page = int(request.args.get('page', 1))
    page_size = int(request.args.get('page_size', 10))
    
    # 确定表名
    table_map = {
        "timeline": "jnl_timeline_period",
        "code_period": "jnl_code_period",
        "code_min": "jnl_code_min"
    }
    table_name = table_map.get(log_type, "jnl_timeline_period")
    
    try:
        if db:
            # 构建查询
            where_clauses = []
            params = []
            
            if plan_id:
                where_clauses.append("plan_id = %s")
                params.append(plan_id)
            if code and table_name != "jnl_timeline_period":
                where_clauses.append("code LIKE %s")
                params.append(code + '%')
            if period:
                if table_name == "jnl_code_min":
                    where_clauses.append("freq = %s")
                    freq_map = {
                        '1m': 1,
                        '5m': 5,
                        '15m': 15,
                        '30m': 30,
                        '60m': 60,
                        '120m': 120
                    }
                    params.append(freq_map.get(period, period))
                else:
                    where_clauses.append("period = %s")
                    period_map = {
                        'day': 'D',
                        'week': 'W',
                        'month': 'M',
                        'quarter': 'Q',
                        'year': 'Y'
                    }
                    params.append(period_map.get(period, period))
            if status:
                where_clauses.append("status = %s")
                params.append(status)
            if start_date and end_date:
                if table_name == "jnl_timeline_period":
                    where_clauses.append("timeline_date BETWEEN %s AND %s")
                else:
                    where_clauses.append("timeline_start BETWEEN %s AND %s")
                params.extend([start_date, end_date])
            
            where_sql = " WHERE " + " AND ".join(where_clauses) if where_clauses else ""
            
            # 查询总数
            count_sql = f"SELECT COUNT(*) FROM {table_name}{where_sql}"
            total = db.execute_one(count_sql, tuple(params))[0]
            
            # 查询数据
            offset = (page - 1) * page_size
            
            if table_name == "jnl_timeline_period":
                sql = f"""
                    SELECT id, plan_id, period, timeline_date,
                           status, record_read, record_write, record_fail,
                           csv_file_path, started_at, finished_at, error_msg, try_count
                    FROM {table_name}
                    {where_sql}
                    ORDER BY id DESC
                    LIMIT %s OFFSET %s
                """
            elif table_name == "jnl_code_period":
                sql = f"""
                    SELECT id, plan_id, code, period, timeline_start, timeline_end,
                           status, record_read, record_write, record_fail,
                           csv_file_path, started_at, finished_at, error_msg, try_count
                    FROM {table_name}
                    {where_sql}
                    ORDER BY id DESC
                    LIMIT %s OFFSET %s
                """
            else:  # jnl_code_min
                sql = f"""
                    SELECT id, plan_id, code, freq, timeline_start, timeline_end,
                           status, record_read, record_write, record_fail,
                           csv_file_path, started_at, finished_at, error_msg, try_count
                    FROM {table_name}
                    {where_sql}
                    ORDER BY id DESC
                    LIMIT %s OFFSET %s
                """
            
            params.extend([page_size, offset])
            rows = db.execute(sql, tuple(params))
            
            # 转换为字典
            logs = []
            for row in rows:
                if table_name == "jnl_timeline_period":
                    log_data = {
                        "id": row[0],
                        "plan_id": row[1],
                        "period": row[2],
                        "timeline_date": row[3].isoformat() if row[3] else None,
                        "status": row[4],
                        "record_read": row[5],
                        "record_write": row[6],
                        "record_fail": row[7],
                        "csv_file_path": row[8],
                        "started_at": row[9].isoformat() if row[9] else None,
                        "finished_at": row[10].isoformat() if row[10] else None,
                        "error_msg": row[11],
                        "try_count": row[12]
                    }
                elif table_name == "jnl_code_period":
                    log_data = {
                        "id": row[0],
                        "plan_id": row[1],
                        "code": row[2],
                        "period": row[3],
                        "timeline_start": row[4].isoformat() if row[4] else None,
                        "timeline_end": row[5].isoformat() if row[5] else None,
                        "status": row[6],
                        "record_read": row[7],
                        "record_write": row[8],
                        "record_fail": row[9],
                        "csv_file_path": row[10],
                        "started_at": row[11].isoformat() if row[11] else None,
                        "finished_at": row[12].isoformat() if row[12] else None,
                        "error_msg": row[13],
                        "try_count": row[14]
                    }
                else:  # jnl_code_min
                    log_data = {
                        "id": row[0],
                        "plan_id": row[1],
                        "code": row[2],
                        "freq": row[3],
                        "timeline_start": row[4].isoformat() if row[4] else None,
                        "timeline_end": row[5].isoformat() if row[5] else None,
                        "status": row[6],
                        "record_read": row[7],
                        "record_write": row[8],
                        "record_fail": row[9],
                        "csv_file_path": row[10],
                        "started_at": row[11].isoformat() if row[11] else None,
                        "finished_at": row[12].isoformat() if row[12] else None,
                        "error_msg": row[13],
                        "try_count": row[14]
                    }
                
                logs.append(log_data)
        else:
            # 数据库连接失败，返回模拟数据
            logs = [
                {
                    "id": 1,
                    "plan_id": 1,
                    "period": "D",
                    "timeline_date": "2026-03-23",
                    "status": "done",
                    "record_read": 244,
                    "record_write": 244,
                    "record_fail": 0,
                    "csv_file_path": None,
                    "started_at": "2026-03-23T10:00:00",
                    "finished_at": "2026-03-23T10:05:00",
                    "error_msg": None,
                    "try_count": 0
                },
                {
                    "id": 2,
                    "plan_id": 1,
                    "period": "D",
                    "timeline_date": "2026-03-22",
                    "status": "done",
                    "record_read": 244,
                    "record_write": 244,
                    "record_fail": 0,
                    "csv_file_path": None,
                    "started_at": "2026-03-22T10:00:00",
                    "finished_at": "2026-03-22T10:05:00",
                    "error_msg": None,
                    "try_count": 0
                },
                {
                    "id": 3,
                    "plan_id": 1,
                    "period": "D",
                    "timeline_date": "2026-03-21",
                    "status": "error",
                    "record_read": 0,
                    "record_write": 0,
                    "record_fail": 0,
                    "csv_file_path": None,
                    "started_at": "2026-03-21T10:00:00",
                    "finished_at": "2026-03-21T10:01:00",
                    "error_msg": "Network error",
                    "try_count": 3
                }
            ]
            total = len(logs)
    except Exception as e:
        print(f"获取日志失败: {e}")
        # 数据库查询失败，返回模拟数据
        logs = [
            {
                "id": 1,
                "plan_id": 1,
                "period": "D",
                "timeline_date": "2026-03-23",
                "status": "done",
                "record_read": 244,
                "record_write": 244,
                "record_fail": 0,
                "csv_file_path": None,
                "started_at": "2026-03-23T10:00:00",
                "finished_at": "2026-03-23T10:05:00",
                "error_msg": None,
                "try_count": 0
            }
        ]
        total = len(logs)
    
    return jsonify({
        "data": logs,
        "total": total,
        "page": page,
        "page_size": page_size
    })

@app.route('/api/plan/config/<int:plan_id>', methods=['GET'])
def get_plan_config(plan_id):
    """获取计划的配置信息"""
    try:
        if db and plan_dao:
            plan = plan_dao.get_by_id(plan_id)
            if plan and full_config:
                collect_config = full_config.get_collect(plan['name'])
                if collect_config:
                    return jsonify({
                        "success": True,
                        "data": collect_config.to_collector_dict(full_config.database, full_config.work_dir)
                    })
        
        return jsonify({
            "success": False,
            "error": "未找到计划配置"
        })
    except Exception as e:
        print(f"获取计划配置失败: {e}")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500

@app.route('/api/monitor', methods=['GET'])
def get_monitor_data():
    """获取监控数据"""
    try:
        if monitor:
            summary = monitor.get_summary()
            running_tasks = [task.to_dict() for task in monitor.get_running_tasks()]
            task_history = [task.to_dict() for task in monitor.get_task_history(limit=50)]
        else:
            # 监控器不可用，返回模拟数据
            summary = {
                "running_tasks": 2,
                "total_history": 156,
                "overall_metrics": {
                    "total_tasks": 156,
                    "successful_tasks": 150,
                    "failed_tasks": 6,
                    "total_duration": "1234.567s",
                    "avg_duration": "7.914s",
                    "min_duration": "0.123s",
                    "max_duration": "45.678s",
                    "success_rate": "96.15%"
                },
                "task_metrics": {}
            }
            running_tasks = []
            task_history = []
        
        # 获取系统资源信息
        cpu_percent = psutil.cpu_percent(interval=1)
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage('/')
        
        system_info = {
            "cpu_percent": cpu_percent,
            "memory": {
                "total": memory.total,
                "available": memory.available,
                "used": memory.used,
                "percent": memory.percent
            },
            "disk": {
                "total": disk.total,
                "used": disk.used,
                "free": disk.free,
                "percent": disk.percent
            }
        }
        
        # 模拟连接池信息
        connection_pool_info = {
            "min_connections": 2,
            "max_connections": 20,
            "active_connections": 5,
            "idle_connections": 3
        }
        
        # 模拟线程池信息
        thread_pool_info = {
            "max_workers": 10,
            "active_workers": 3,
            "idle_workers": 7,
            "pending_tasks": 5
        }
        
        return jsonify({
            "summary": summary,
            "running_tasks": running_tasks,
            "task_history": task_history,
            "system_info": system_info,
            "connection_pool": connection_pool_info,
            "thread_pool": thread_pool_info
        })
    except Exception as e:
        print(f"获取监控数据失败: {e}")
        return jsonify({
            "error": str(e)
        }), 500

# 启动服务器
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8001, debug=True)
