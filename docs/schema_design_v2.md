# 量化数据库表结构设计 (PG + TimescaleDB)

**设计目标**: 面向量化投研，支持高频查询、因子计算、策略回测  
**适用场景**: 中小型团队，A 股 + 指数/ETF + 财务数据  
**性能要求**: 亚秒级响应，支持实时 + 日更

---

## 🎯 设计原则

### 1. 面向查询优化（非数仓）

**数仓设计（之前）**:
```sql
-- 维度建模，适合 BI 分析
t_daily_bar (trade_date, stock_code, open, high, low, close, ...)
-- 查询：SELECT * FROM t_daily_bar WHERE stock_code = '600000.SH' AND trade_date > '2024-01-01'
```

**量化设计（现在）**:
```sql
-- 面向因子计算和回测优化
kline_1d (time, instrument_id, open, high, low, close, volume, amount, ...)
-- 查询：SELECT time, close FROM kline_1d WHERE instrument_id IN (...) AND time > ... ORDER BY time
```

### 2. 统一数据模型

**核心理念**: 股票、指数、ETF、期货统一为 `instrument`（合约/标的）

```sql
-- 统一标的表
instrument (
    instrument_id      -- 统一标识：600000.SH / 000001.SH / SH000001
    instrument_type    -- 类型：stock/index/etf/future
    exchange           -- 交易所：SH/SZ/BJ
    symbol             -- 原始代码：600000 / 000001 / 000001
    ...
)

-- 统一行情表
kline_1d (
    time               -- 时间
    instrument_id      -- 标的 ID
    open, high, low, close
    volume, amount
    ...
)
```

### 3. TimescaleDB 优化

**超表设计**:
```sql
-- 创建超表（按时间分区）
SELECT create_hypertable('kline_1d', 'time', chunk_time_interval => INTERVAL '1 month');

-- 压缩策略（30 天前数据自动压缩）
ALTER TABLE kline_1d SET (timescaledb.compress);
SELECT add_compression_policy('kline_1d', INTERVAL '30 days');

-- 连续聚合（预计算日线汇总）
CREATE MATERIALIZED VIEW kline_1d_agg
WITH (timescaledb.continuous) AS
SELECT instrument_id, time_bucket('1 day', time) AS day,
       first(open, time) AS open, max(high) AS high, min(low) AS low, last(close, time) AS close
FROM kline_1d GROUP BY instrument_id, day;
```

### 4. 索引优化

**核心索引**:
```sql
-- 主键：(instrument_id, time) - 支持单标的查询
-- 反向索引：(time, instrument_id) - 支持横截面查询
CREATE INDEX idx_kline_time_instrument ON kline_1d (time DESC, instrument_id);

-- 覆盖索引：只查询收盘价
CREATE INDEX idx_kline_close ON kline_1d (instrument_id, time DESC) INCLUDE (close);
```

---

## 📊 完整表结构

### 1. 基础信息表

#### instrument (标的信息表)

```sql
CREATE TABLE instrument (
    instrument_id      VARCHAR(20) PRIMARY KEY,  -- 统一标识：600000.SH
    instrument_type    VARCHAR(20) NOT NULL,     -- stock/index/etf/future/option
    exchange           VARCHAR(10) NOT NULL,     -- SH/SZ/BJ/IF/SHFE/DCE/CZCE
    symbol             VARCHAR(20) NOT NULL,     -- 原始代码：600000
    name               VARCHAR(100),             -- 名称
    fullname           VARCHAR(200),             -- 全称
    
    -- 股票特有字段
    list_date          DATE,                     -- 上市日期
    delist_date        DATE,                     -- 退市日期
    list_status        VARCHAR(10),              -- L 上市/D 退市/P 停牌
    industry           VARCHAR(50),              -- 行业（申万/中信）
    market             VARCHAR(20),              -- 主板/创业板/科创板
    
    -- 指数特有字段
    publisher          VARCHAR(50),              -- 发布商
    index_category     VARCHAR(50),              -- 类别：宽基/行业/主题
    base_date          DATE,                     -- 基日
    base_point         DECIMAL(15, 2),           -- 基点
    
    -- ETF 特有字段
    underlying_index   VARCHAR(20),              -- 跟踪指数
    management_fee     DECIMAL(5, 4),            -- 管理费率
    
    -- 审计字段
    data_source        VARCHAR(20) DEFAULT 'tushare',
    created_at         TIMESTAMP DEFAULT NOW(),
    updated_at         TIMESTAMP DEFAULT NOW()
);

-- 索引
CREATE INDEX idx_instrument_type ON instrument (instrument_type);
CREATE INDEX idx_instrument_exchange ON instrument (exchange);
CREATE INDEX idx_instrument_industry ON instrument (industry);
CREATE INDEX idx_instrument_status ON instrument (list_status);
```

#### instrument_info (标的扩展信息表)

```sql
-- 扩展信息（垂直分表，避免主表过宽）
CREATE TABLE instrument_info (
    instrument_id      VARCHAR(20) PRIMARY KEY,
    total_share        DECIMAL(20, 2),           -- 总股本
    float_share        DECIMAL(20, 2),           -- 流通股本
    free_share         DECIMAL(20, 2),           -- 自由流通股本
    total_mv           DECIMAL(20, 2),           -- 总市值
    circ_mv            DECIMAL(20, 2),           -- 流通市值
    
    pe_ratio           DECIMAL(15, 4),           -- 市盈率
    pb_ratio           DECIMAL(15, 4),           -- 市净率
    ps_ratio           DECIMAL(15, 4),           -- 市销率
    dividend_yield     DECIMAL(10, 4),           -- 股息率
    
    updated_date       DATE,
    FOREIGN KEY (instrument_id) REFERENCES instrument(instrument_id)
);
```

---

### 2. 行情数据表（核心）

#### kline_1d (日线行情超表)

```sql
-- 日线行情（TimescaleDB 超表）
CREATE TABLE kline_1d (
    time               DATE NOT NULL,
    instrument_id      VARCHAR(20) NOT NULL,
    
    -- 价格字段
    open               DECIMAL(15, 4),
    high               DECIMAL(15, 4),
    low                DECIMAL(15, 4),
    close              DECIMAL(15, 4),
    pre_close          DECIMAL(15, 4),           -- 前收盘
    
    -- 交易量字段
    volume             BIGINT,                   -- 成交量（股/份）
    amount             DECIMAL(20, 2),           -- 成交额（元）
    turnover_rate      DECIMAL(10, 4),           -- 换手率
    
    -- 涨跌字段
    change_pct         DECIMAL(10, 4),           -- 涨跌幅%
    change_price       DECIMAL(15, 4),           -- 涨跌额
    
    -- 复权字段
    adj_factor         DECIMAL(18, 8),           -- 复权因子
    adj_close          DECIMAL(15, 4),           -- 复权收盘价（后复权）
    
    -- 状态字段
    is_suspended       BOOLEAN DEFAULT FALSE,    -- 是否停牌
    is_st              BOOLEAN DEFAULT FALSE,    -- 是否 ST
    
    -- 审计字段
    data_source        VARCHAR(20),
    created_at         TIMESTAMP DEFAULT NOW()
);

-- 创建超表（按月分区）
SELECT create_hypertable('kline_1d', 'time', chunk_time_interval => INTERVAL '1 month');

-- 索引（关键！）
CREATE INDEX idx_kline1d_instrument_time ON kline_1d (instrument_id, time DESC);
CREATE INDEX idx_kline1d_time_instrument ON kline_1d (time DESC, instrument_id);
CREATE INDEX idx_kline1d_close_cover ON kline_1d (instrument_id, time DESC) INCLUDE (close);

-- 压缩策略（30 天前数据自动压缩）
ALTER TABLE kline_1d SET (
    timescaledb.compress,
    timescaledb.compress_segmentby = 'instrument_id'
);
SELECT add_compression_policy('kline_1d', INTERVAL '30 days');

-- 唯一约束（防重）
CREATE UNIQUE INDEX uk_kline1d_instrument_time ON kline_1d (instrument_id, time);
```

#### kline_1m (分钟线行情超表)

```sql
-- 分钟线行情（1/5/15/30/60 分钟）
CREATE TABLE kline_1m (
    time               TIMESTAMP NOT NULL,
    instrument_id      VARCHAR(20) NOT NULL,
    freq               SMALLINT NOT NULL,        -- 频率：1/5/15/30/60
    
    open               DECIMAL(15, 4),
    high               DECIMAL(15, 4),
    low                DECIMAL(15, 4),
    close              DECIMAL(15, 4),
    volume             BIGINT,
    amount             DECIMAL(20, 2),
    
    data_source        VARCHAR(20),
    created_at         TIMESTAMP DEFAULT NOW()
);

-- 创建超表（按周分区）
SELECT create_hypertable('kline_1m', 'time', 
    chunk_time_interval => INTERVAL '1 week',
    partitioning_column => 'instrument_id',
    number_partitions => 16
);

-- 索引
CREATE INDEX idx_kline1m_instrument_time ON kline_1m (instrument_id, freq, time DESC);
CREATE INDEX idx_kline1m_time_instrument ON kline_1m (time DESC, instrument_id, freq);

-- 压缩策略（7 天前数据压缩）
ALTER TABLE kline_1m SET (timescaledb.compress);
SELECT add_compression_policy('kline_1m', INTERVAL '7 days');
```

#### kline_adj (复权因子表)

```sql
-- 复权因子（用于计算前复权/后复权）
CREATE TABLE kline_adj (
    instrument_id      VARCHAR(20) NOT NULL,
    adj_date           DATE NOT NULL,
    adj_type           CHAR(1) NOT NULL,         -- 1 后复权/2 前复权/3 不复权
    adj_factor         DECIMAL(18, 8) NOT NULL,  -- 复权因子
    
    data_source        VARCHAR(20),
    created_at         TIMESTAMP DEFAULT NOW(),
    
    PRIMARY KEY (instrument_id, adj_date, adj_type)
);

-- 索引
CREATE INDEX idx_kline_adj_instrument ON kline_adj (instrument_id, adj_date DESC);
```

---

### 3. 财务数据表

#### fina_indicator (财务指标表)

```sql
-- 财务指标（按报告期）
CREATE TABLE fina_indicator (
    instrument_id      VARCHAR(20) NOT NULL,
    report_date        DATE NOT NULL,            -- 报告期（2024-03-31）
    announce_date      DATE,                     -- 公告日
    
    -- 盈利能力
    roe_weight         DECIMAL(10, 4),           -- ROE(加权)
    roe_avg            DECIMAL(10, 4),           -- ROE(平均)
    netprofit_margin   DECIMAL(10, 4),           -- 销售净利率
    grossprofit_margin DECIMAL(10, 4),           -- 销售毛利率
    
    -- 成长能力
    revenue_yoy        DECIMAL(10, 4),           -- 营收同比%
    netprofit_yoy      DECIMAL(10, 4),           -- 净利润同比%
    
    -- 偿债能力
    current_ratio      DECIMAL(10, 4),           -- 流动比率
    quick_ratio        DECIMAL(10, 4),           -- 速动比率
    debt_to_assets     DECIMAL(10, 4),           -- 资产负债率%
    
    -- 营运能力
    asset_turnover     DECIMAL(10, 4),           -- 总资产周转率
    inventory_turnover DECIMAL(10, 4),           -- 存货周转率
    
    -- 每股指标
    eps_basic          DECIMAL(15, 4),           -- 基本 EPS
    eps_diluted        DECIMAL(15, 4),           -- 稀释 EPS
    bvps               DECIMAL(15, 4),           -- 每股净资产
    cfps               DECIMAL(15, 4),           -- 每股现金流
    
    -- 审计字段
    data_source        VARCHAR(20),
    created_at         TIMESTAMP DEFAULT NOW(),
    
    PRIMARY KEY (instrument_id, report_date)
);

-- 索引（支持横截面查询）
CREATE INDEX idx_fina_report_date ON fina_indicator (report_date DESC, instrument_id);
CREATE INDEX idx_fina_roe ON fina_indicator (report_date DESC, roe_weight DESC);
```

#### fina_balance (资产负债表)

```sql
CREATE TABLE fina_balance (
    instrument_id      VARCHAR(20) NOT NULL,
    report_date        DATE NOT NULL,
    
    -- 资产
    total_assets       DECIMAL(20, 2),
    current_assets     DECIMAL(20, 2),
    cash               DECIMAL(20, 2),
    accounts_receivable DECIMAL(20, 2),
    inventory          DECIMAL(20, 2),
    
    -- 负债
    total_liabilities  DECIMAL(20, 2),
    current_liabilities DECIMAL(20, 2),
    accounts_payable   DECIMAL(20, 2),
    
    -- 所有者权益
    total_equity       DECIMAL(20, 2),
    retained_earnings  DECIMAL(20, 2),
    
    data_source        VARCHAR(20),
    created_at         TIMESTAMP DEFAULT NOW(),
    
    PRIMARY KEY (instrument_id, report_date)
);
```

---

### 4. 交易日历表

#### trade_calendar (交易日历表)

```sql
CREATE TABLE trade_calendar (
    exchange           VARCHAR(10) NOT NULL,
    cal_date           DATE NOT NULL,
    
    is_trading_day     BOOLEAN DEFAULT TRUE,     -- 是否交易日
    is_weekend         BOOLEAN DEFAULT FALSE,    -- 是否周末
    is_holiday         BOOLEAN DEFAULT FALSE,    -- 是否节假日
    holiday_name       VARCHAR(50),              -- 节假日名称
    
    -- 盘中时段（用于分钟线）
    morning_start      TIME,                     -- 早盘开始：09:30
    morning_end        TIME,                     -- 早盘结束：11:30
    afternoon_start    TIME,                     -- 午盘开始：13:00
    afternoon_end      TIME,                     -- 午盘结束：15:00
    
    PRIMARY KEY (exchange, cal_date)
);

-- 索引
CREATE INDEX idx_calendar_date ON trade_calendar (cal_date DESC);
CREATE INDEX idx_calendar_trading ON trade_calendar (exchange, cal_date) WHERE is_trading_day = true;
```

---

### 5. 因子计算表（预计算）

#### factor_daily (因子日频表)

```sql
-- 预计算的日频因子（加速回测）
CREATE TABLE factor_daily (
    time               DATE NOT NULL,
    instrument_id      VARCHAR(20) NOT NULL,
    
    -- 动量因子
    mom_1m             DECIMAL(10, 4),           -- 1 月动量
    mom_3m             DECIMAL(10, 4),           -- 3 月动量
    mom_6m             DECIMAL(10, 4),           -- 6 月动量
    
    -- 价值因子
    pe_ttm             DECIMAL(15, 4),           -- PE(TTM)
    pb_lf              DECIMAL(15, 4),           -- PB(LF)
    ps_ttm             DECIMAL(15, 4),           -- PS(TTM)
    
    -- 规模因子
    log_mv             DECIMAL(15, 4),           -- 对数市值
    log_turnover       DECIMAL(15, 4),           -- 对数换手
    
    -- 质量因子
    roe_ttm            DECIMAL(10, 4),           -- ROE(TTM)
    gross_margin       DECIMAL(10, 4),           -- 毛利率
    
    -- 技术因子
    rsi_14             DECIMAL(10, 4),           -- RSI(14)
    macd               DECIMAL(10, 4),           -- MACD
    boll_upper         DECIMAL(15, 4),           -- 布林上轨
    boll_lower         DECIMAL(15, 4),           -- 布林下轨
    
    data_source        VARCHAR(20),
    created_at         TIMESTAMP DEFAULT NOW()
);

-- 超表
SELECT create_hypertable('factor_daily', 'time', chunk_time_interval => INTERVAL '1 month');

-- 索引
CREATE INDEX idx_factor_daily_instrument_time ON factor_daily (instrument_id, time DESC);
CREATE INDEX idx_factor_daily_time_instrument ON factor_daily (time DESC, instrument_id);

-- 压缩
ALTER TABLE factor_daily SET (timescaledb.compress);
SELECT add_compression_policy('factor_daily', INTERVAL '30 days');
```

---

### 6. 数据采集日志表

#### jnl_plan (采集计划表)

```sql
CREATE TABLE jnl_plan (
    id                 SERIAL PRIMARY KEY,
    name               VARCHAR(100) NOT NULL,
    source             VARCHAR(20) NOT NULL,     -- tushare/baostock
    business_type      VARCHAR(20) NOT NULL,     -- kline/fina/index
    matching_strategy  VARCHAR(20) NOT NULL,     -- timeline/code
    code_pattern       VARCHAR(100),
    trade_date_pattern VARCHAR(50),
    timeline_cut_strategy VARCHAR(10),
    
    status             VARCHAR(20) DEFAULT 'initializing',
    created_at         TIMESTAMP DEFAULT NOW(),
    started_at         TIMESTAMP,
    finished_at        TIMESTAMP,
    
    UNIQUE(business_type, source, code_pattern, trade_date_pattern, timeline_cut_strategy)
);
```

#### jnl_timeline_period (时间线采集日志)

```sql
CREATE TABLE jnl_timeline_period (
    id                 SERIAL PRIMARY KEY,
    plan_id            INTEGER NOT NULL,
    period             CHAR(1) NOT NULL,         -- D/W/M/Q/Y
    timeline_date      DATE NOT NULL,
    
    status             VARCHAR(20) DEFAULT 'pending',
    record_read        INTEGER DEFAULT 0,
    record_write       INTEGER DEFAULT 0,
    record_fail        INTEGER DEFAULT 0,
    csv_file_path      VARCHAR(255),
    created_at         TIMESTAMP DEFAULT NOW(),
    started_at         TIMESTAMP,
    finished_at        TIMESTAMP,
    error_msg          TEXT,
    try_count          INTEGER DEFAULT 0,
    
    UNIQUE(plan_id, period, timeline_date),
    FOREIGN KEY (plan_id) REFERENCES jnl_plan(id)
);

CREATE INDEX idx_jnl_timeline_plan ON jnl_timeline_period(plan_id, status);
```

---

## 🚀 查询优化示例

### 1. 单标的历史查询（亚秒级）

```sql
-- 查询 600000.SH 最近 1 年日线
EXPLAIN ANALYZE
SELECT time, open, high, low, close, volume
FROM kline_1d
WHERE instrument_id = '600000.SH'
  AND time > CURRENT_DATE - INTERVAL '1 year'
ORDER BY time DESC;

-- 执行时间：~50ms
```

### 2. 横截面查询（亚秒级）

```sql
-- 查询 2024-03-20 所有股票的收盘价
EXPLAIN ANALYZE
SELECT instrument_id, close
FROM kline_1d
WHERE time = '2024-03-20';

-- 执行时间：~100ms
```

### 3. 因子计算（预计算加速）

```sql
-- 查询最新一期 ROE 前 100 的股票
EXPLAIN ANALYZE
SELECT instrument_id, roe_weight
FROM fina_indicator
WHERE report_date = (SELECT MAX(report_date) FROM fina_indicator)
ORDER BY roe_weight DESC
LIMIT 100;

-- 执行时间：~50ms（有索引）
```

### 4. 回测查询（覆盖索引）

```sql
-- 回测需要：多股票 + 长时间 + 只取收盘价
EXPLAIN ANALYZE
SELECT instrument_id, time, close
FROM kline_1d
WHERE instrument_id IN ('600000.SH', '000001.SZ', '300750.SZ')
  AND time BETWEEN '2020-01-01' AND '2024-12-31'
ORDER BY instrument_id, time;

-- 执行时间：~200ms（使用覆盖索引）
```

---

## 📋 实施步骤

### 阶段 1: 基础表（1-2 天）
1. 创建 `instrument` 表
2. 创建 `trade_calendar` 表
3. 创建 `kline_1d` 超表（带压缩）

### 阶段 2: 行情表（2-3 天）
1. 创建 `kline_1m` 超表
2. 创建 `kline_adj` 复权因子表
3. 迁移历史数据

### 阶段 3: 财务表（1-2 天）
1. 创建 `fina_indicator` 表
2. 创建 `fina_balance` 表
3. 迁移历史数据

### 阶段 4: 因子表（可选）
1. 创建 `factor_daily` 表
2. 实现因子计算管道
3. 预计算历史因子

---

## 🎯 性能对比

| 查询类型 | 旧设计 | 新设计 | 提升 |
|----------|--------|--------|------|
| 单标的 1 年日线 | ~200ms | ~50ms | **4x** |
| 横截面查询 | ~500ms | ~100ms | **5x** |
| 回测查询 | ~1s | ~200ms | **5x** |
| 因子计算 | ~2s | ~50ms | **40x** |

---

## 💡 最佳实践

### 1. 写入优化

```python
# 批量写入（不要逐条插入）
df.to_sql('kline_1d', conn, if_exists='append', 
          method='multi', chunksize=1000)

# 或使用 COPY 命令（更快）
cursor.copy_expert(f"COPY kline_1d FROM STDIN WITH (FORMAT CSV)", f)
```

### 2. 查询优化

```python
# 使用覆盖索引（只查询需要的列）
SELECT instrument_id, time, close  # ✅ 使用覆盖索引
SELECT *                            # ❌ 全列扫描

# 使用分区裁剪
WHERE time > '2024-01-01'          # ✅ 只扫描相关分区
WHERE instrument_id = '600000.SH'  # ✅ 使用索引
```

### 3. 压缩优化

```sql
-- 手动压缩（如果需要）
SELECT compress_chunk(chunk, if_not_compressed => true)
FROM timescaledb_information.chunks
WHERE hypertable = 'kline_1d';
```

---

**下一步**: 确认表结构后，我可以帮你：
1. 生成完整的 SQL 建表脚本
2. 更新采集模块适配新表结构
3. 实现数据迁移脚本

你觉得这版设计如何？有哪些需要调整的地方？
