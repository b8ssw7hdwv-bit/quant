"""Scheduler Web控制台"""
from flask import Flask, render_template_string, jsonify, request
import sys
import os
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.schedule.scheduler import Scheduler
from src.schedule.state import TaskStateManager
from src.config import CONFIG

app = Flask(__name__)

_scheduler = None
_state_manager = None

def get_scheduler():
    global _scheduler
    if _scheduler is None:
        _scheduler = Scheduler()
        _scheduler.start()
    return _scheduler

def get_state_manager():
    global _state_manager
    if _state_manager is None:
        _state_manager = TaskStateManager({
            "host": CONFIG.database.host,
            "port": CONFIG.database.port,
            "database": CONFIG.database.database,
            "user": CONFIG.database.user,
            "password": CONFIG.database.password
        })
    return _state_manager

HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>Scheduler 控制台</title>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body { 
            font-family: -apple-system, BlinkMacSystemFont, 'SF Pro Display', 'SF Pro Text', 'Helvetica Neue', sans-serif; 
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }
        .container { max-width: 1200px; margin: 0 auto; }
        h1 { 
            color: white; 
            margin-bottom: 20px; 
            font-weight: 600;
            text-shadow: 0 2px 10px rgba(0,0,0,0.2);
        }
        .card { 
            background: rgba(255, 255, 255, 0.25);
            backdrop-filter: blur(20px);
            -webkit-backdrop-filter: blur(20px);
            border-radius: 20px;
            padding: 24px;
            margin-bottom: 20px;
            border: 1px solid rgba(255, 255, 255, 0.3);
            box-shadow: 0 8px 32px rgba(0, 0, 0, 0.1);
        }
        .card h2 {
            color: #333;
            margin-bottom: 16px;
            font-size: 18px;
            font-weight: 600;
        }
        .tabs { display: flex; gap: 8px; margin-bottom: 20px; }
        .tab { 
            padding: 12px 24px; 
            background: rgba(255, 255, 255, 0.2);
            border: none; 
            border-radius: 12px;
            cursor: pointer;
            color: rgba(255,255,255,0.8);
            font-size: 14px;
            font-weight: 500;
            transition: all 0.3s ease;
        }
        .tab:hover { background: rgba(255, 255, 255, 0.3); }
        .tab.active { 
            background: rgba(255, 255, 255, 0.95);
            color: #667eea;
            box-shadow: 0 4px 15px rgba(0,0,0,0.1);
        }
        table { width: 100%; border-collapse: collapse; background: rgba(255,255,255,0.5); border-radius: 12px; overflow: hidden; }
        th, td { padding: 14px 16px; text-align: left; border-bottom: 1px solid rgba(0,0,0,0.05); }
        th { 
            background: rgba(255,255,255,0.8); 
            font-weight: 600;
            color: #555;
            font-size: 13px;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            cursor: pointer;
        }
        th:hover { background: rgba(255,255,255,0.95); }
        td { color: #333; font-size: 14px; }
        tr:hover td { background: rgba(255,255,255,0.5); }
        .status-success { color: #10b981; font-weight: 600; }
        .status-failed { color: #ef4444; font-weight: 600; }
        .status-running { color: #f59e0b; font-weight: 600; }
        .status-pending { color: #6b7280; }
        .btn { 
            padding: 8px 16px; 
            border: none; 
            border-radius: 10px; 
            cursor: pointer; 
            margin-right: 8px;
            font-size: 13px;
            font-weight: 500;
            transition: all 0.2s ease;
        }
        .btn-run { background: linear-gradient(135deg, #10b981, #059669); color: white; }
        .btn-remove { background: linear-gradient(135deg, #ef4444, #dc2626); color: white; }
        .btn:hover { transform: translateY(-2px); box-shadow: 0 4px 12px rgba(0,0,0,0.15); }
        .error { color: #ef4444; font-size: 12px; max-width: 250px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
        .toolbar { display: flex; gap: 12px; margin-bottom: 16px; align-items: center; flex-wrap: wrap; }
        .toolbar select, .toolbar input { 
            padding: 10px 14px; 
            border: none; 
            border-radius: 10px;
            background: rgba(255,255,255,0.8);
            font-size: 14px;
            outline: none;
        }
        .pagination { display: flex; gap: 6px; margin-top: 16px; align-items: center; justify-content: center; }
        .pagination button { 
            padding: 8px 14px; 
            border: none; 
            border-radius: 8px;
            background: rgba(255,255,255,0.6);
            cursor: pointer;
            font-size: 13px;
            transition: all 0.2s;
        }
        .pagination button:hover:not(:disabled) { background: rgba(255,255,255,0.9); }
        .pagination button:disabled { opacity: 0.4; cursor: not-allowed; }
        .pagination button.active { background: #667eea; color: white; }
        .info { color: rgba(255,255,255,0.9); font-size: 14px; }
        
        /* Modal */
        .modal-overlay {
            position: fixed;
            top: 0; left: 0; right: 0; bottom: 0;
            background: rgba(0,0,0,0.5);
            backdrop-filter: blur(4px);
            display: none;
            justify-content: center;
            align-items: center;
            z-index: 1000;
        }
        .modal-overlay.show { display: flex; }
        .modal {
            background: rgba(255,255,255,0.95);
            backdrop-filter: blur(20px);
            border-radius: 24px;
            padding: 32px;
            max-width: 400px;
            width: 90%;
            text-align: center;
            box-shadow: 0 20px 60px rgba(0,0,0,0.2);
        }
        .modal h3 { color: #333; margin-bottom: 12px; font-size: 18px; }
        .modal p { color: #666; margin-bottom: 24px; font-size: 15px; }
        .modal-buttons { display: flex; gap: 12px; justify-content: center; }
        .modal .btn-cancel {
            background: linear-gradient(135deg, #e5e7eb, #d1d5db);
            color: #374151;
        }
        .modal .btn-confirm {
            background: linear-gradient(135deg, #667eea, #764ba2);
            color: white;
        }
        
        /* Toast */
        .toast {
            position: fixed;
            bottom: 30px;
            left: 50%;
            transform: translateX(-50%) translateY(100px);
            background: rgba(0,0,0,0.8);
            backdrop-filter: blur(10px);
            color: white;
            padding: 14px 28px;
            border-radius: 12px;
            font-size: 14px;
            opacity: 0;
            transition: all 0.3s ease;
            z-index: 1001;
        }
        .toast.show { opacity: 1; transform: translateX(-50%) translateY(0); }
        .toast.success { background: linear-gradient(135deg, #10b981, #059669); }
        .toast.error { background: linear-gradient(135deg, #ef4444, #dc2626); }
    </style>
</head>
<body>
    <div class="container">
        <h1>Scheduler Web 控制台</h1>
        
        <div class="tabs">
            <button class="tab active" onclick="showTab('jobs')">调度任务</button>
            <button class="tab" onclick="showTab('history')">执行历史</button>
        </div>
        
        <div id="jobs" class="card">
            <h2>调度任务列表</h2>
            <div class="toolbar">
                <span class="info" id="jobs-info"></span>
            </div>
            <table>
                <thead>
                    <tr>
                        <th>任务ID</th>
                        <th>下次运行时间</th>
                        <th>操作</th>
                    </tr>
                </thead>
                <tbody id="jobs-body">
                </tbody>
            </table>
            <div class="pagination" id="jobs-pagination"></div>
        </div>
        
        <div id="history" class="card" style="display:none;">
            <h2>任务执行历史</h2>
            <div style="display:flex;gap:20px;">
                <div style="flex:1;min-width:500px;">
                    <div class="toolbar">
                        <select id="status-filter" onchange="loadHistory()">
                            <option value="">全部状态</option>
                            <option value="success">成功</option>
                            <option value="failed">失败</option>
                            <option value="running">运行中</option>
                        </select>
                        <span class="info" id="history-info"></span>
                    </div>
                    <table>
                        <thead>
                            <tr>
                                <th onclick="sortBy('task_name')">任务名 ↕</th>
                                <th onclick="sortBy('status')">状态 ↕</th>
                                <th onclick="sortBy('record_count')">记录数 ↕</th>
                                <th onclick="sortBy('last_run_time')">运行时间 ↕</th>
                            </tr>
                        </thead>
                        <tbody id="history-body">
                        </tbody>
                    </table>
                    <div class="pagination" id="history-pagination"></div>
                </div>
                <div style="width:450px;min-width:350px;background:rgba(255,255,255,0.6);border-radius:12px;padding:20px;">
                    <h3 style="margin-bottom:16px;color:#333;">执行详情</h3>
                    <div id="detail-panel" style="color:#555;font-size:13px;line-height:1.8;">
                        <p style="color:#999;">点击左侧记录查看详情</p>
                    </div>
                </div>
            </div>
        </div>
    </div>
    
    <!-- Modal -->
    <div class="modal-overlay" id="modal">
        <div class="modal">
            <h3 id="modal-title">确认操作</h3>
            <p id="modal-message">确定要执行此操作吗？</p>
            <div class="modal-buttons">
                <button class="btn btn-cancel" onclick="closeModal()">取消</button>
                <button class="btn btn-confirm" id="modal-confirm">确定</button>
            </div>
        </div>
    </div>
    
    <!-- Toast -->
    <div class="toast" id="toast"></div>
    
    <script>
        let currentTab = 'jobs';
        window.jobsPage = 1;
        window.historyPage = 1;
        let selectedHistoryId = null;
        let allHistoryData = {};
        
        function showDetail(id) {
            selectedHistoryId = id;
            const state = allHistoryData[id];
            if (!state) return;
            
            // reload to highlight row
            loadHistory();
            
            let html = '';
            html += '<p><strong>任务:</strong> ' + state.task_name + '</p>';
            html += '<p><strong>状态:</strong> <span class="status-' + state.status + '">' + state.status + '</span></p>';
            html += '<p><strong>记录数:</strong> ' + state.record_count + '</p>';
            html += '<p><strong>运行时间:</strong> ' + (state.last_run_time || '-') + '</p>';
            
            if (state.context) {
                try {
                    const ctx = JSON.parse(state.context);
                    html += '<hr style="border:none;border-top:1px solid rgba(0,0,0,0.1);margin:12px 0;">';
                    html += '<p><strong>基本信息</strong></p>';
                    if (ctx.task_name) html += '<p>• 任务名: ' + ctx.task_name + '</p>';
                    if (ctx.source) html += '<p>• 数据源: ' + ctx.source + '</p>';
                    if (ctx.mode) html += '<p>• 执行模式: ' + ctx.mode + '</p>';
                    if (ctx.work_dir) html += '<p>• 工作目录: ' + ctx.work_dir + '</p>';
                    
                    if (ctx.reader) {
                        html += '<p><strong>Reader</strong></p>';
                        if (ctx.reader.raw_file) html += '<p>• 原始文件: ' + ctx.reader.raw_file + '</p>';
                        if (ctx.reader.record_count) html += '<p>• 读取记录数: ' + ctx.reader.record_count + '</p>';
                        if (ctx.reader.start_time) html += '<p>• 开始时间: ' + ctx.reader.start_time + '</p>';
                        if (ctx.reader.end_time) html += '<p>• 结束时间: ' + ctx.reader.end_time + '</p>';
                        if (ctx.reader.error) html += '<p style="color:red;">• 错误: ' + ctx.reader.error + '</p>';
                    }
                    
                    if (ctx.mapper) {
                        html += '<p><strong>Mapper</strong></p>';
                        if (ctx.mapper.raw_file) html += '<p>• 原始文件: ' + ctx.mapper.raw_file + '</p>';
                        if (ctx.mapper.mapped_file) html += '<p>• 处理后文件: ' + ctx.mapper.mapped_file + '</p>';
                        if (ctx.mapper.raw_record_count) html += '<p>• 原始记录数: ' + ctx.mapper.raw_record_count + '</p>';
                        if (ctx.mapper.mapped_record_count) html += '<p>• 处理后记录数: ' + ctx.mapper.mapped_record_count + '</p>';
                        if (ctx.mapper.failed_count) html += '<p>• 失败数: ' + ctx.mapper.failed_count + '</p>';
                        if (ctx.mapper.start_time) html += '<p>• 开始时间: ' + ctx.mapper.start_time + '</p>';
                        if (ctx.mapper.end_time) html += '<p>• 结束时间: ' + ctx.mapper.end_time + '</p>';
                        if (ctx.mapper.error) html += '<p style="color:red;">• 错误: ' + ctx.mapper.error + '</p>';
                    }
                    
                    if (ctx.writer) {
                        html += '<p><strong>Writer</strong></p>';
                        if (ctx.writer.mapped_file) html += '<p>• 映射文件: ' + ctx.writer.mapped_file + '</p>';
                        if (ctx.writer.imported_record_count) html += '<p>• 写入记录数: ' + ctx.writer.imported_record_count + '</p>';
                        if (ctx.writer.failed_count) html += '<p>• 失败数: ' + ctx.writer.failed_count + '</p>';
                        if (ctx.writer.start_time) html += '<p>• 开始时间: ' + ctx.writer.start_time + '</p>';
                        if (ctx.writer.end_time) html += '<p>• 结束时间: ' + ctx.writer.end_time + '</p>';
                        if (ctx.writer.error) html += '<p style="color:red;">• 错误: ' + ctx.writer.error + '</p>';
                    }
                    
                    if (ctx.error) {
                        html += '<p style="color:red;"><strong>错误:</strong> ' + ctx.error + '</p>';
                    }
                } catch(e) {
                    html += '<p><strong>原始上下文:</strong></p>';
                    html += '<pre style="font-size:11px;background:rgba(0,0,0,0.05);padding:8px;border-radius:4px;overflow:auto;">' + state.context + '</pre>';
                }
            }
            
            if (state.last_error) {
                html += '<hr style="border:none;border-top:1px solid rgba(0,0,0,0.1);margin:12px 0;">';
                html += '<p style="color:red;"><strong>错误:</strong> ' + state.last_error + '</p>';
            }
            
            document.getElementById('detail-panel').innerHTML = html;
        }
        let historySort = 'last_run_time';
        let historySortDesc = true;
        const pageSize = 10;
        
        function showTab(tab) {
            currentTab = tab;
            document.getElementById('jobs').style.display = tab === 'jobs' ? 'block' : 'none';
            document.getElementById('history').style.display = tab === 'history' ? 'block' : 'none';
            document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
            event.target.classList.add('active');
            if (tab === 'jobs') loadJobs();
            if (tab === 'history') loadHistory();
        }
        
        function loadJobs() {
            fetch('/api/jobs?page=' + window.jobsPage)
                .then(r => r.json())
                .then(d => {
                    document.getElementById('jobs-info').textContent = '共 ' + d.total + ' 个任务';
                    let html = '';
                    d.jobs.forEach(job => {
                        html += '<tr><td>' + job.id + '</td><td>' + (job.next_run_time || 'N/A') + '</td><td>' +
                            '<button class="btn btn-run" data-action="run" data-id="' + job.id + '">立即运行</button>' +
                            '<button class="btn btn-remove" data-action="remove" data-id="' + job.id + '">删除</button></td></tr>';
                    });
                    document.getElementById('jobs-body').innerHTML = html || '<tr><td colspan="3" style="text-align:center;color:#666;">暂无任务</td></tr>';
                    
                    // pagination
                    const totalPages = Math.ceil(d.total / pageSize);
                    renderJobsPagination(totalPages, window.jobsPage);
                    
                    // bind events
                    document.querySelectorAll('#jobs-body .btn').forEach(btn => {
                        btn.onclick = () => {
                            const action = btn.dataset.action;
                            const id = btn.dataset.id;
                            if (action === 'run') showModal('执行任务', '确定要立即运行任务 "' + id + '" 吗？', () => runJob(id));
                            else if (action === 'remove') showModal('删除任务', '确定要删除任务 "' + id + '" 吗？', () => removeJob(id));
                        };
                    });
                });
        }
        
        function loadHistory() {
            const status = document.getElementById('status-filter').value;
            fetch('/api/history?page=' + window.historyPage + '&sort=' + historySort + '&desc=' + historySortDesc + '&status=' + status)
                .then(r => r.json())
                .then(d => {
                    document.getElementById('history-info').textContent = '共 ' + d.total + ' 条记录';
                    let html = '';
                    d.states.forEach(state => {
                        html += '<tr onclick="showDetail(' + state.id + ')" style="cursor:pointer;' + (selectedHistoryId === state.id ? 'background:rgba(102,126,234,0.1);' : '') + '"><td>' + state.task_name + '</td><td class="status-' + state.status + '">' + state.status + 
                            '</td><td>' + state.record_count + '</td><td>' + (state.last_run_time || '') + '</td></tr>';
                        allHistoryData[state.id] = state;
                    });
                    document.getElementById('history-body').innerHTML = html || '<tr><td colspan="6" style="text-align:center;color:#666;">暂无记录</td></tr>';
                    
                    const totalPages = Math.ceil(d.total / pageSize);
                    renderHistoryPagination(totalPages, window.historyPage);
                });
        }
        
        function renderJobsPagination(totalPages, currentPage) {
            let phtml = '<span style="margin-right:10px;color:rgba(255,255,255,0.7);">第' + currentPage + '/' + totalPages + '页</span>';
            phtml += '<button ' + (currentPage <= 1 ? 'disabled' : '') + ' onclick="window.jobsPage=1;loadJobs();">首页</button>' +
                '<button ' + (currentPage <= 1 ? 'disabled' : '') + ' onclick="window.jobsPage=' + (currentPage-1) + ';loadJobs();">上一页</button>';
            for (let i = Math.max(1, currentPage-2); i <= Math.min(totalPages, currentPage+2); i++) {
                phtml += '<button class="' + (i === currentPage ? 'active' : '') + '" onclick="window.jobsPage=' + i + ';loadJobs();">' + i + '</button>';
            }
            phtml += '<button ' + (currentPage >= totalPages ? 'disabled' : '') + ' onclick="window.jobsPage=' + (currentPage+1) + ';loadJobs();">下一页</button>' +
                '<button ' + (currentPage >= totalPages ? 'disabled' : '') + ' onclick="window.jobsPage=' + totalPages + ';loadJobs();">末页</button>';
            document.getElementById('jobs-pagination').innerHTML = phtml;
        }
        
        function renderHistoryPagination(totalPages, currentPage) {
            let phtml = '<span style="margin-right:10px;color:rgba(255,255,255,0.7);">第' + currentPage + '/' + totalPages + '页</span>';
            phtml += '<button ' + (currentPage <= 1 ? 'disabled' : '') + ' onclick="window.historyPage=1;loadHistory();">首页</button>' +
                '<button ' + (currentPage <= 1 ? 'disabled' : '') + ' onclick="window.historyPage=' + (currentPage-1) + ';loadHistory();">上一页</button>';
            for (let i = Math.max(1, currentPage-2); i <= Math.min(totalPages, currentPage+2); i++) {
                phtml += '<button class="' + (i === currentPage ? 'active' : '') + '" onclick="window.historyPage=' + i + ';loadHistory();">' + i + '</button>';
            }
            phtml += '<button ' + (currentPage >= totalPages ? 'disabled' : '') + ' onclick="window.historyPage=' + (currentPage+1) + ';loadHistory();">下一页</button>' +
                '<button ' + (currentPage >= totalPages ? 'disabled' : '') + ' onclick="window.historyPage=' + totalPages + ';loadHistory();">末页</button>';
            document.getElementById('history-pagination').innerHTML = phtml;
        }
        
        function sortBy(field) {
            if (historySort === field) historySortDesc = !historySortDesc;
            else { historySort = field; historySortDesc = true; }
            loadHistory();
        }
        
        function runJob(jobId) {
            fetch('/api/job/run/' + encodeURIComponent(jobId), {method: 'POST'})
                .then(r => r.json())
                .then(d => {
                    showToast(d.message, d.success ? 'success' : 'error');
                    loadJobs();
                    setTimeout(loadHistory, 1000);
                });
        }
        
        function removeJob(jobId) {
            fetch('/api/job/remove/' + encodeURIComponent(jobId), {method: 'POST'})
                .then(r => r.json())
                .then(d => {
                    showToast(d.message, d.success ? 'success' : 'error');
                    loadJobs();
                });
        }
        
        function showModal(title, message, onConfirm) {
            document.getElementById('modal-title').textContent = title;
            document.getElementById('modal-message').textContent = message;
            document.getElementById('modal-confirm').onclick = () => { closeModal(); onConfirm(); };
            document.getElementById('modal').classList.add('show');
        }
        
        function closeModal() {
            document.getElementById('modal').classList.remove('show');
        }
        
        function showToast(message, type) {
            const toast = document.getElementById('toast');
            toast.textContent = message;
            toast.className = 'toast ' + type + ' show';
            setTimeout(() => toast.classList.remove('show'), 3000);
        }
        
        loadJobs();
    </script>
</body>
</html>
"""

@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)

@app.route('/api/jobs')
def list_jobs():
    page = int(request.args.get('page', 1))
    scheduler = get_scheduler()
    jobs = scheduler.list_jobs()
    total = len(jobs)
    offset = (page - 1) * 10
    jobs_page = jobs[offset:offset+10]
    job_list = []
    for job in jobs_page:
        next_run = job.next_run_time.strftime("%Y-%m-%d %H:%M:%S") if job.next_run_time else None
        job_list.append({"id": job.id, "next_run_time": next_run})
    return jsonify({"jobs": job_list, "total": total})

@app.route('/api/history')
def get_history():
    import urllib.parse
    page = int(request.args.get('page', 1))
    sort = request.args.get('sort', 'run_time')
    desc = request.args.get('desc', 'true') == 'true'
    status = urllib.parse.unquote(request.args.get('status', ''))
    
    state_manager = get_state_manager()
    
    offset = (page - 1) * 10
    sort_col = sort if sort in ['task_name', 'status', 'record_count', 'run_time'] else 'run_time'
    order = "DESC" if desc else "ASC"
    
    records = state_manager.get_history(status=status, limit=10, offset=offset)
    total = state_manager.get_history_count(status=status)
    
    states = []
    for r in records:
        context_json = json.dumps(r.context) if r.context else ""
        states.append({
            "id": r.id,
            "task_name": r.task_name,
            "status": r.status,
            "record_count": r.record_count,
            "last_run_time": r.run_time.strftime("%Y-%m-%d %H:%M:%S") if r.run_time else None,
            "last_error": r.error,
            "context": context_json
        })
    
    return jsonify({"states": states, "total": total, "page": page})

@app.route('/api/job/run/<job_id>', methods=['POST'])
def run_job(job_id):
    import urllib.parse
    import threading
    import time
    job_id = urllib.parse.unquote(job_id)
    try:
        # 直接在后台线程中运行任务
        def run_task():
            from src.run_scheduler import run_collect_job
            from src.config import CONFIG
            
            for collect in CONFIG.get_enabled_collects():
                if collect.name == job_id:
                    run_collect_job(job_id)
                    break
        
        thread = threading.Thread(target=run_task)
        thread.start()
        
        # 等待任务完成 (max 60 seconds)
        thread.join()
        
        return jsonify({"success": True, "message": f"任务已执行完成"})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)})

@app.route('/api/job/remove/<job_id>', methods=['POST'])
def remove_job(job_id):
    import urllib.parse
    job_id = urllib.parse.unquote(job_id)
    scheduler = get_scheduler()
    try:
        scheduler.remove_job(job_id)
        return jsonify({"success": True, "message": f"任务已删除"})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)})

def run(host='0.0.0.0', port=5000):
    app.run(host=host, port=port, debug=False)

if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--host', default='0.0.0.0')
    parser.add_argument('--port', type=int, default=5000)
    args = parser.parse_args()
    run(args.host, args.port)
