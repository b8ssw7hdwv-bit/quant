-- ============================================================================
-- 量化系统数据库初始化脚本
-- ============================================================================
-- 文档：notebooks/概要设计.md
-- 生成日期：2026-03-27
-- 版本：v2.0
-- 
-- 数据库：PostgreSQL 14+ + TimescaleDB 2.x
-- 用途：数据库初始化、性能优化、扩展启用
-- ============================================================================

-- 执行方式：
-- psql -U postgres -f sql/init_database.sql

-- ============================================================================
-- 1. 删除旧数据库（谨慎执行）
-- ============================================================================

-- 注意：执行前请确认备份！
-- SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = 'quant';

DROP DATABASE IF EXISTS quant;

-- ============================================================================
-- 2. 创建数据库
-- ============================================================================

-- 创建数据库（UTF8 编码）
CREATE DATABASE quant
    WITH ENCODING = 'UTF8'
    LC_COLLATE = 'en_US.UTF-8'
    LC_CTYPE = 'en_US.UTF-8'
    TEMPLATE = template0;

-- 注释
COMMENT ON DATABASE quant IS '量化投研系统数据库';

-- ============================================================================
-- 3. 创建用户和权限（可选）
-- ============================================================================

-- 创建量化系统用户
-- DO $$
-- BEGIN
--     IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'quant_user') THEN
--         CREATE ROLE quant_user WITH LOGIN PASSWORD 'your_password_here';
--     END IF;
-- END
-- $$;

-- 授权
-- GRANT ALL PRIVILEGES ON DATABASE quant TO quant_user;

-- ============================================================================
-- 4. 连接数据库
-- ============================================================================

\c quant

-- ============================================================================
-- 5. 启用扩展
-- ============================================================================

-- TimescaleDB（时序数据核心扩展）
CREATE EXTENSION IF NOT EXISTS timescaledb CASCADE;

-- 其他推荐扩展
CREATE EXTENSION IF NOT EXISTS pg_stat_statements;  -- SQL 性能分析
CREATE EXTENSION IF NOT EXISTS pg_trgm;             -- 模糊查询优化
CREATE EXTENSION IF NOT EXISTS btree_gin;           -- GiST 索引支持

-- 验证扩展
SELECT extname, extversion FROM pg_extension ORDER BY extname;

-- ============================================================================
-- 6. 创建 Schema（可选）
-- ============================================================================

-- 创建业务 Schema
-- CREATE SCHEMA IF NOT EXISTS quant AUTHORIZATION quant_user;
-- SET search_path TO quant, public;

-- ============================================================================
-- 7. 性能参数优化
-- ============================================================================

-- 注意：以下参数建议在 postgresql.conf 中配置，此处仅为会话级设置

-- 内存优化
SET shared_buffers = '2GB';              -- 共享缓冲区（物理内存的 25%）
SET effective_cache_size = '6GB';        -- 有效缓存大小（物理内存的 75%）
SET work_mem = '256MB';                  -- 工作内存（复杂查询）
SET maintenance_work_mem = '1GB';        -- 维护工作内存（VACUUM/CREATE INDEX）

-- 并行查询
SET max_parallel_workers_per_gather = 4; -- 每个查询的并行工作线程数
SET max_parallel_workers = 8;            -- 最大并行工作线程数
SET max_parallel_maintenance_workers = 4;-- 维护操作并行线程数

-- 写入优化
SET wal_buffers = '64MB';                -- WAL 缓冲区
SET checkpoint_completion_target = 0.9;  -- Checkpoint 完成目标
SET random_page_cost = 1.1;              -- 随机页面成本（SSD 调低）
SET effective_io_concurrency = 200;      -- 并发 I/O 数（SSD 调高）

-- TimescaleDB 优化
SET timescaledb.max_background_workers = 16;  -- 后台工作线程数

-- 验证设置
SHOW shared_buffers;
SHOW effective_cache_size;
SHOW work_mem;
SHOW max_parallel_workers_per_gather;

-- ============================================================================
-- 8. 创建监控函数
-- ============================================================================

-- 查看表大小
CREATE OR REPLACE FUNCTION show_table_size(table_name TEXT)
RETURNS TABLE (
    schema_name TEXT,
    table_name TEXT,
    row_count BIGINT,
    table_size TEXT,
    indexes_size TEXT,
    total_size TEXT
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        table_schema::TEXT,
        table_name::TEXT,
        (xpath('/row/cnt/text()', xml_count))[1]::text::bigint AS row_count,
        pg_size_pretty(pg_total_relation_size(table_name::regclass)) AS table_size,
        pg_size_pretty(pg_indexes_size(table_name::regclass)) AS indexes_size,
        pg_size_pretty(pg_total_relation_size(table_name::regclass)) AS total_size
    FROM (
        SELECT table_name, table_schema,
               query_to_xml(format('SELECT COUNT(*) AS cnt FROM %I.%I', table_schema, table_name), false, true, '') AS xml_count
        FROM information_schema.tables
        WHERE table_name = show_table_size.table_name
           OR table_name IS NULL
    ) t
    ORDER BY row_count DESC;
END;
$$ LANGUAGE plpgsql;

-- 查看数据库大小
CREATE OR REPLACE FUNCTION show_database_size()
RETURNS TABLE (
    database_name TEXT,
    size TEXT
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        datname::TEXT,
        pg_size_pretty(pg_database_size(datname))::TEXT
    FROM pg_database
    ORDER BY pg_database_size(datname) DESC;
END;
$$ LANGUAGE plpgsql;

-- 查看索引使用情况
CREATE OR REPLACE FUNCTION show_index_usage()
RETURNS TABLE (
    table_name TEXT,
    index_name TEXT,
    index_size TEXT,
    index_definition TEXT
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        tablename::TEXT,
        indexname::TEXT,
        pg_size_pretty(pg_relation_size(indexname::regclass))::TEXT,
        indexdef::TEXT
    FROM pg_indexes
    WHERE schemaname = 'public'
    ORDER BY pg_relation_size(indexname::regclass) DESC;
END;
$$ LANGUAGE plpgsql;

-- ============================================================================
-- 9. 自动维护配置
-- ============================================================================

-- 启用自动 VACUUM（默认已启用）
-- ALTER DATABASE quant SET autovacuum = ON;

-- 配置 VACUUM 参数
ALTER DATABASE quant SET autovacuum_vacuum_threshold = 50;
ALTER DATABASE quant SET autovacuum_analyze_threshold = 50;
ALTER DATABASE quant SET autovacuum_vacuum_scale_factor = 0.1;
ALTER DATABASE quant SET autovacuum_analyze_scale_factor = 0.05;

-- TimescaleDB 压缩策略（需要 License）
-- SELECT enable_telemetry();  -- 启用遥测（可选）

-- ============================================================================
-- 10. 安全配置
-- ============================================================================

-- 限制超级用户访问
-- REVOKE ALL ON DATABASE quant FROM PUBLIC;

-- 启用密码加密
-- ALTER SYSTEM SET password_encryption = 'scram-sha-256';

-- 配置连接限制
-- ALTER DATABASE quant CONNECTION LIMIT 100;

-- ============================================================================
-- 11. 备份配置建议
-- ============================================================================

-- pg_dump 备份命令示例：
-- pg_dump -U martin -d quant -F c -b -v -f quant_backup.dump

-- pg_restore 恢复命令示例：
-- pg_restore -U martin -d quant -v quant_backup.dump

-- 定时备份脚本（crontab）：
-- 0 2 * * * pg_dump -U martin -d quant -F c -f /backup/quant_$(date +\%Y\%m\%d).dump

-- ============================================================================
-- 12. 监控告警配置建议
-- ============================================================================

-- 安装 pg_stat_statements 监控
-- SELECT * FROM pg_stat_statements ORDER BY total_time DESC LIMIT 10;

-- 监控慢查询（>1 秒）
-- SELECT * FROM pg_stat_statements WHERE mean_time > 1000 ORDER BY mean_time DESC;

-- 监控锁等待
-- SELECT * FROM pg_locks WHERE NOT granted;

-- 监控长时间运行的查询
-- SELECT * FROM pg_stat_activity WHERE state = 'active' AND now() - query_start > interval '5 minutes';

-- ============================================================================
-- 13. 验证安装
-- ============================================================================

-- 验证 TimescaleDB
SELECT timescaledb_version();

-- 验证数据库编码
SHOW server_encoding;
SHOW client_encoding;

-- 验证扩展
SELECT extname, extversion FROM pg_extension ORDER BY extname;

-- 验证函数
SELECT show_database_size();

-- ============================================================================
-- 14. 下一步
-- ============================================================================

-- 1. 执行表结构 DDL
-- psql -U martin -d quant -f sql/schema_v2.sql

-- 2. 验证表结构
-- psql -U martin -d quant -c "\dt"

-- 3. 验证索引
-- psql -U martin -d quant -c "\di"

-- 4. 验证 TimescaleDB 超表
-- psql -U martin -d quant -c "SELECT * FROM timescaledb_information.hypertables;"

-- ============================================================================
-- 完成
-- ============================================================================

-- 初始化完成！
-- 数据库：quant
-- 扩展：timescaledb, pg_stat_statements, pg_trgm, btree_gin
-- 优化：内存、并行查询、写入、TimescaleDB

-- 生产环境建议：
-- 1. 在 postgresql.conf 中配置持久化参数
-- 2. 配置定期备份
-- 3. 配置监控告警
-- 4. 定期执行 VACUUM ANALYZE
-- 5. 监控慢查询并优化
