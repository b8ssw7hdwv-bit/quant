# 量化系统数据库部署指南

**版本**: v2.0  
**更新日期**: 2026-03-27  
**数据库**: PostgreSQL 14+ + TimescaleDB 2.x

---

## 一、环境要求

### 1.1 硬件要求

| 配置 | 最低要求 | 推荐配置 | 生产配置 |
|------|---------|---------|---------|
| CPU | 4 核 | 8 核 | 16 核+ |
| 内存 | 8GB | 16GB | 32GB+ |
| 磁盘 | 100GB SSD | 500GB SSD | 1TB+ NVMe SSD |
| 网络 | 1Gbps | 1Gbps | 10Gbps |

### 1.2 软件要求

| 软件 | 版本 | 说明 |
|------|------|------|
| **PostgreSQL** | 14+ | 推荐 15 或 16 |
| **TimescaleDB** | 2.x | 推荐最新版 |
| **操作系统** | Linux/macOS/Windows | 推荐 Ubuntu 22.04+ |
| **Python** | 3.10+ | 数据采集脚本使用 |

---

## 二、安装步骤

### 2.1 安装 PostgreSQL

#### Ubuntu/Debian

```bash
# 添加 PostgreSQL 官方源
sudo sh -c 'echo "deb http://apt.postgresql.org/pub/repos/apt $(lsb_release -cs)-pgdg main" > /etc/apt/sources.list.d/pgdg.list'

# 导入密钥
wget --quiet -O - https://www.postgresql.org/media/keys/ACCC4CF8.asc | sudo apt-key add -

# 安装 PostgreSQL 15
sudo apt-get update
sudo apt-get install -y postgresql-15 postgresql-contrib-15

# 启动服务
sudo systemctl enable postgresql
sudo systemctl start postgresql

# 验证安装
psql --version
```

#### macOS (Homebrew)

```bash
# 安装 PostgreSQL 15
brew install postgresql@15

# 启动服务
brew services start postgresql@15

# 验证安装
psql --version
```

### 2.2 安装 TimescaleDB

#### Ubuntu/Debian

```bash
# 添加 TimescaleDB 源
sudo add-apt-repository ppa:timescale/timescaledb-ppa
sudo apt-get update

# 安装 TimescaleDB
sudo apt-get install -y timescaledb-2-postgresql-15

# 配置 TimescaleDB
sudo timescaledb-tune --quiet --yes

# 重启 PostgreSQL
sudo systemctl restart postgresql
```

#### macOS (Homebrew)

```bash
# 安装 TimescaleDB
brew install timescaledb

# 在 postgresql.conf 中添加
echo "shared_preload_libraries = 'timescaledb'" >> /usr/local/var/postgresql/postgresql.conf

# 重启 PostgreSQL
brew services restart postgresql@15
```

### 2.3 验证 TimescaleDB

```bash
psql -U postgres -d postgres -c "SELECT timescaledb_version();"
```

---

## 三、数据库初始化

### 3.1 执行初始化脚本

```bash
# 切换到项目目录
cd /path/to/quant

# 执行初始化脚本（会删除旧数据库！）
psql -U postgres -f sql/init_database.sql
```

### 3.2 初始化脚本说明

**文件**: `sql/init_database.sql`

**包含内容**:
1. 删除旧数据库（⚠️ 谨慎执行）
2. 创建新数据库
3. 创建用户和权限（可选）
4. 启用扩展（TimescaleDB 等）
5. 性能参数优化
6. 创建监控函数
7. 配置自动维护
8. 安全配置建议

### 3.3 手动执行（可选）

如果不想使用脚本，可以手动执行：

```sql
-- 1. 创建数据库
CREATE DATABASE quant
    WITH ENCODING = 'UTF8'
    LC_COLLATE = 'en_US.UTF-8'
    LC_CTYPE = 'en_US.UTF-8'
    TEMPLATE = template0;

-- 2. 连接数据库
\c quant

-- 3. 启用 TimescaleDB
CREATE EXTENSION IF NOT EXISTS timescaledb CASCADE;

-- 4. 启用其他扩展
CREATE EXTENSION IF NOT EXISTS pg_stat_statements;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS btree_gin;

-- 5. 验证扩展
SELECT extname, extversion FROM pg_extension ORDER BY extname;
```

---

## 四、性能参数配置

### 4.1 内存优化

在 `postgresql.conf` 中配置：

```ini
# 共享缓冲区（物理内存的 25%）
shared_buffers = 2GB

# 有效缓存大小（物理内存的 75%）
effective_cache_size = 6GB

# 工作内存（复杂查询）
work_mem = 256MB

# 维护工作内存（VACUUM/CREATE INDEX）
maintenance_work_mem = 1GB
```

### 4.2 并行查询

```ini
# 每个查询的并行工作线程数
max_parallel_workers_per_gather = 4

# 最大并行工作线程数
max_parallel_workers = 8

# 维护操作并行线程数
max_parallel_maintenance_workers = 4
```

### 4.3 写入优化

```ini
# WAL 缓冲区
wal_buffers = 64MB

# Checkpoint 完成目标
checkpoint_completion_target = 0.9

# 随机页面成本（SSD 调低）
random_page_cost = 1.1

# 并发 I/O 数（SSD 调高）
effective_io_concurrency = 200
```

### 4.4 TimescaleDB 优化

```ini
# 后台工作线程数
timescaledb.max_background_workers = 16
```

### 4.5 应用配置

在 `postgresql.conf` 中针对量化数据库的配置：

```ini
# 数据库级配置（在 init_database.sql 中设置）
ALTER DATABASE quant SET autovacuum_vacuum_threshold = 50;
ALTER DATABASE quant SET autovacuum_analyze_threshold = 50;
ALTER DATABASE quant SET autovacuum_vacuum_scale_factor = 0.1;
ALTER DATABASE quant SET autovacuum_analyze_scale_factor = 0.05;
```

---

## 五、创建表结构

### 5.1 执行 DDL 脚本

```bash
# 执行表结构 DDL
psql -U martin -d quant -f sql/schema_v2.sql
```

### 5.2 验证表结构

```bash
# 查看所有表
psql -U martin -d quant -c "\dt"

# 查看所有索引
psql -U martin -d quant -c "\di"

# 查看所有物化视图
psql -U martin -d quant -c "\dm"

# 查看所有函数
psql -U martin -d quant -c "\df"
```

### 5.3 验证 TimescaleDB 超表

```bash
# 查看超表
psql -U martin -d quant -c "SELECT * FROM timescaledb_information.hypertables;"

# 查看 chunk
psql -U martin -d quant -c "SELECT * FROM timescaledb_information.chunks;"

# 查看压缩策略
psql -U martin -d quant -c "SELECT * FROM timescaledb_information.compression_policies;"
```

---

## 六、监控和维护

### 6.1 监控函数

初始化脚本创建的监控函数：

```sql
-- 查看数据库大小
SELECT show_database_size();

-- 查看表大小
SELECT show_table_size('bar_daily');

-- 查看索引使用情况
SELECT show_index_usage();
```

### 6.2 性能监控

```sql
-- 慢查询监控（>1 秒）
SELECT * FROM pg_stat_statements WHERE mean_time > 1000 ORDER BY mean_time DESC;

-- 锁等待监控
SELECT * FROM pg_locks WHERE NOT granted;

-- 长时间运行的查询
SELECT * FROM pg_stat_activity WHERE state = 'active' AND now() - query_start > interval '5 minutes';

-- 缓存命中率
SELECT
    sum(heap_blks_hit) / (sum(heap_blks_hit) + sum(heap_blks_read)) AS ratio
FROM pg_statio_user_tables;
```

### 6.3 自动维护

```sql
-- 手动 VACUUM（通常不需要）
VACUUM ANALYZE bar_daily;

-- 查看 VACUUM 状态
SELECT * FROM pg_stat_progress_vacuum;

-- 查看表统计信息
SELECT relname, n_live_tup, n_dead_tup, last_vacuum, last_analyze
FROM pg_stat_user_tables
WHERE relname IN ('bar_daily', 'bar_daily_indicator');
```

### 6.4 备份策略

#### 完整备份

```bash
# 备份数据库
pg_dump -U martin -d quant -F c -b -v -f quant_backup.dump

# 恢复数据库
pg_restore -U martin -d quant -v quant_backup.dump
```

#### 定时备份（crontab）

```bash
# 编辑 crontab
crontab -e

# 添加每日备份（每天凌晨 2 点）
0 2 * * * pg_dump -U martin -d quant -F c -f /backup/quant_$(date +\%Y\%m\%d).dump

# 添加每周完整备份（每周日凌晨 3 点）
0 3 * * 0 pg_dump -U martin -d quant -F c -b -f /backup/quant_weekly_$(date +\%Y\%m\%d).dump
```

#### 备份验证

```bash
# 验证备份文件
pg_restore --list quant_backup.dump

# 测试恢复（到测试数据库）
createdb -U martin quant_test
pg_restore -U martin -d quant_test quant_backup.dump
```

---

## 七、故障排查

### 7.1 常见问题

#### TimescaleDB 未启用

```sql
-- 错误：function create_hypertable does not exist
-- 解决：确保 timescaledb 扩展已启用
CREATE EXTENSION IF NOT EXISTS timescaledb CASCADE;

-- 验证
SELECT timescaledb_version();
```

#### 内存不足

```sql
-- 错误：out of memory
-- 解决：降低 work_mem
ALTER DATABASE quant SET work_mem = '128MB';
```

#### 连接数过多

```sql
-- 错误：too many clients already
-- 解决：增加 max_connections 或使用连接池
SHOW max_connections;
-- 在 postgresql.conf 中增加
-- max_connections = 200
```

### 7.2 性能优化

#### 慢查询优化

```sql
-- 查看慢查询
SELECT query, mean_time, calls FROM pg_stat_statements ORDER BY mean_time DESC LIMIT 10;

-- 添加索引
CREATE INDEX idx_example ON bar_daily (trade_date DESC, asset_id);

-- 分析表
ANALYZE bar_daily;
```

#### 空间优化

```sql
-- 查看表空间使用
SELECT
    relname AS table_name,
    pg_size_pretty(pg_total_relation_size(relid)) AS total_size
FROM pg_catalog.pg_statio_user_tables
ORDER BY pg_total_relation_size(relid) DESC;

-- 压缩历史数据（TimescaleDB）
SELECT add_compression_policy('bar_daily', INTERVAL '90 days');
```

---

## 八、生产环境建议

### 8.1 高可用配置

1. **主从复制**: 配置流复制
2. **连接池**: 使用 PgBouncer
3. **负载均衡**: 使用 pgpool-II
4. **监控告警**: 使用 Prometheus + Grafana

### 8.2 安全配置

```ini
# postgresql.conf
password_encryption = 'scram-sha-256'
ssl = on
ssl_cert_file = 'server.crt'
ssl_key_file = 'server.key'

# pg_hba.conf
hostssl quant quant_user 192.168.1.0/24 scram-sha-256
```

### 8.3 监控工具

1. **pg_stat_statements**: SQL 性能分析
2. **pg_stat_activity**: 连接监控
3. **pg_locks**: 锁监控
4. **timescaledb_information**: TimescaleDB 监控

---

## 九、检查清单

### 9.1 部署前检查

- [ ] PostgreSQL 14+ 已安装
- [ ] TimescaleDB 2.x 已安装
- [ ] 磁盘空间充足（至少 100GB SSD）
- [ ] 内存充足（至少 16GB）
- [ ] 备份策略已配置

### 9.2 部署后检查

- [ ] 数据库已创建
- [ ] 扩展已启用
- [ ] 表结构已创建
- [ ] 索引已创建
- [ ] TimescaleDB 超表已配置
- [ ] 压缩策略已配置
- [ ] 监控函数可用
- [ ] 备份脚本已测试

### 9.3 性能检查

- [ ] 缓存命中率 > 95%
- [ ] 慢查询 < 10 个/天
- [ ] 死元组比例 < 10%
- [ ] 磁盘使用 < 80%

---

## 十、参考文档

- [PostgreSQL 官方文档](https://www.postgresql.org/docs/)
- [TimescaleDB 官方文档](https://docs.timescale.com/)
- [pg_stat_statements 文档](https://www.postgresql.org/docs/current/pgstatstatements.html)
- [PostgreSQL 性能优化指南](https://wiki.postgresql.org/wiki/Performance_Optimization)

---

**文档版本**: v2.0  
**更新日期**: 2026-03-27  
**维护人**: 量化团队
