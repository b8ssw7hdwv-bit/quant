"""Scheduler命令行管理工具"""
import argparse
import sys
from src.schedule.scheduler import Scheduler
from src.config import CONFIG


def list_jobs():
    """列出所有任务"""
    scheduler = Scheduler()
    scheduler.start()
    jobs = scheduler.list_jobs()
    
    if not jobs:
        print("No jobs found.")
        return
    
    print(f"{'Job ID':<40} {'Next Run Time':<25}")
    print("-" * 65)
    for job in jobs:
        next_run = job.next_run_time.strftime("%Y-%m-%d %H:%M:%S") if job.next_run_time else "N/A"
        print(f"{job.id:<40} {next_run:<25}")
    
    scheduler.stop()


def run_job(job_id):
    """立即运行指定任务"""
    scheduler = Scheduler()
    scheduler.start()
    
    job = scheduler.get_job(job_id)
    if not job:
        print(f"Job '{job_id}' not found.")
        scheduler.stop()
        return
    
    scheduler.run_job(job_id)
    print(f"Triggered job: {job_id}")
    
    scheduler.stop()


def remove_job(job_id):
    """删除指定任务"""
    scheduler = Scheduler()
    scheduler.start()
    
    job = scheduler.get_job(job_id)
    if not job:
        print(f"Job '{job_id}' not found.")
        scheduler.stop()
        return
    
    scheduler.remove_job(job_id)
    print(f"Removed job: {job_id}")
    
    scheduler.stop()


def pause_job(job_id):
    """暂停指定任务"""
    scheduler = Scheduler()
    scheduler.start()
    
    job = scheduler.get_job(job_id)
    if not job:
        print(f"Job '{job_id}' not found.")
        scheduler.stop()
        return
    
    scheduler.pause_job(job_id)
    print(f"Paused job: {job_id}")
    
    scheduler.stop()


def resume_job(job_id):
    """恢复指定任务"""
    scheduler = Scheduler()
    scheduler.start()
    
    job = scheduler.get_job(job_id)
    if not job:
        print(f"Job '{job_id}' not found.")
        scheduler.stop()
        return
    
    scheduler.resume_job(job_id)
    print(f"Resumed job: {job_id}")
    
    scheduler.stop()


def main():
    parser = argparse.ArgumentParser(description="Scheduler管理工具")
    subparsers = parser.add_subparsers(dest="command", help="命令")
    
    list_parser = subparsers.add_parser("list", help="列出所有任务")
    run_parser = subparsers.add_parser("run", help="立即运行任务")
    run_parser.add_argument("job_id", help="任务ID")
    remove_parser = subparsers.add_parser("remove", help="删除任务")
    remove_parser.add_argument("job_id", help="任务ID")
    pause_parser = subparsers.add_parser("pause", help="暂停任务")
    pause_parser.add_argument("job_id", help="任务ID")
    resume_parser = subparsers.add_parser("resume", help="恢复任务")
    resume_parser.add_argument("job_id", help="任务ID")
    
    args = parser.parse_args()
    
    if args.command == "list":
        list_jobs()
    elif args.command == "run":
        run_job(args.job_id)
    elif args.command == "remove":
        remove_job(args.job_id)
    elif args.command == "pause":
        pause_job(args.job_id)
    elif args.command == "resume":
        resume_job(args.job_id)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
