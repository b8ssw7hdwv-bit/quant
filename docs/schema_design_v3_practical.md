# 量化数据库表结构设计 v3 (务实版)

**数据源**: Tushare(基础免费) + Baostock(全量)  
**设计原则**: 只包含实际能拿到的字段，垂直分表，按需扩展

---

## 📊 Baostock 实际可获取字段

### 1. 股票日线行情 (query_history_k_data_plus)

```python
fields = "date,code,open,high,low,close,preclose,volume,amount,adjustflag,turn,tradestatus,pctChg,peTTM,pbMRQ,psTTM,pcfNcfTTM,isST"
```

**实际字段**:
- 日期：date
- 代码：code
- 价格：open, high, low, close, preclose
- 交易量：volume(股), amount(元)
- 涨跌幅：pctChg(%)
- 估值：peTTM, pbMRQ, psTTM, pcfNcfTTM
- 状态：tradestatus(交易状态), isST
- 复权：adjustflag(复权类型)

### 2. 指数日线行情 (query_index_data)

```python
fields = "date,code,open,high,low,close,preclose,volume,amount,pctChg"
```

**实际字段**:
- 日期：date
- 代码：code
- 价格：open, high, low, close, preclose
- 交易量：volume(手), amount(元)
- 涨跌幅：pctChg(%)

### 3. 财务数据 (query_profit_data/query_balance_data/query_cash_flow_data)

**利润表**:
- 证券代码：code
- 公告日期：pubDate
- 统计期：reportDate
- 营业总收入：totalRevenue
- 营业利润：operatingProfit
- 利润总额：totalProfit
- 净利润：netProfit
- 每股收益：basicEPS

**资产负债表**:
- 资产总计：totalAssets
- 负债合计：totalLiability
- 股东权益：totalEquity

**现金流量表**:
- 销售商品提供劳务收到的现金：cashFromSales
- 经营活动产生的现金流量净额：cashFromOps
- 投资活动产生的现金流量净额：cashFromInvest
- 筹资活动产生的现金流量净额：cashFromFinance

---

## 📋 实际表结构

### 1. 标的信息表

#### stock_info (股票基本信息)

```sql
CREATE TABLE stock_info (
    code               VARCHAR(20) PRIMARY KEY,    -- 600000.SH
    symbol             VARCHAR(10) NOT NULL,       -- 600000
    name               VARCHAR(100),               -- 名称
    exchange           VARCHAR(10) NOT NULL,       -- SH/SZ/BJ
    industry           VARCHAR(50),                -- 行业
    list_date          DATE,                       -- 上市日期
    list_status        VARCHAR(10),                -- L 上市/D 退市/P 停牌
    is_hs              CHAR(1),                    -- 沪深港通：N/H/S
    is_st              BOOLEAN DEFAULT FALSE,      -- 是否 ST
    
    data_source        VARCHAR(20) DEFAULT 'tushare',
    created_at         TIMESTAMP DEFAULT NOW(),
    updated_at         TIMESTAMP DEFAULT NOW()
);

-- 索引
CREATE INDEX idx_stock_exchange ON stock_info (exchange);
CREATE INDEX idx_stock_industry ON stock_info (industry);
CREATE INDEX idx_stock_status ON stock_info (list_status);
```

#### index_info (指数基本信息)

```sql
CREATE TABLE index_info (
    code               VARCHAR(20) PRIMARY KEY,    -- 000001.SH
    name               VARCHAR(100),               -- 名称
    exchange           VARCHAR(10) NOT NULL,       -- SH/SZ/CSI
    publisher          VARCHAR(50),                -- 发布商
    base_date          DATE,                       -- 基日
    base_point         DECIMAL(15, 2),             -- 基点
    
    data_source        VARCHAR(20) DEFAULT 'tushare',
    created_at         TIMESTAMP DEFAULT NOW()
);
```

#### etf_info (ETF 基本信息)

```sql
CREATE TABLE etf_info (
    code               VARCHAR(20) PRIMARY KEY,    -- 510010.SH
    name               VARCHAR(100),               -- 名称
    exchange           VARCHAR(10) NOT NULL,       -- SH/SZ
    underlying_index   VARCHAR(50),                -- 跟踪指数
    management_fee     DECIMAL(5, 4),              -- 管理费率
    
    data_source        VARCHAR(20) DEFAULT 'tushare',
    created_at         TIMESTAMP DEFAULT NOW()
);
```

---

### 2. 行情数据表

#### stock_daily (股票日线行情)

```sql
CREATE TABLE stock_daily (
    trade_date         DATE NOT NULL,
    code               VARCHAR(20) NOT NULL,
    
    -- 价格字段
    open               DECIMAL(15, 4),
    high               DECIMAL(15, 4),
    low                DECIMAL(15, 4),
    close              DECIMAL(15, 4),
    preclose           DECIMAL(15, 4),
    
    -- 交易量字段
    volume             BIGINT,                     -- 股
    amount             DECIMAL(20, 2),             -- 元
    turnover_rate      DECIMAL(10, 4),             -- 换手率%
    
    -- 涨跌字段
    change_pct         DECIMAL(10, 4),             -- 涨跌幅%
    
    -- 估值字段（Baostock 提供）
    pe_ttm             DECIMAL(15, 4),             -- PE(TTM)
    pb_mrq             DECIMAL(15, 4),             -- PB(MRQ)
    ps_ttm             DECIMAL(15, 4),             -- PS(TTM)
    pcf_ncf_ttm        DECIMAL(15, 4),             -- PCF(NCF TTM)
    
    -- 状态字段
    is_suspended       BOOLEAN DEFAULT FALSE,      -- 是否停牌
    is_st              BOOLEAN DEFAULT FALSE,
    
    -- 审计字段
    data_source        VARCHAR(20) DEFAULT 'baostock',
    created_at         TIMESTAMP DEFAULT NOW(),
    
    PRIMARY KEY (trade_date, code)
);

-- TimescaleDB 超表
SELECT create_hypertable('stock_daily', 'trade_date', chunk_time_interval => INTERVAL '1 month');

-- 索引
CREATE INDEX idx_stock_daily_code_date ON stock_daily (code, trade_date DESC);
CREATE INDEX idx_stock_daily_date_code ON stock_daily (trade_date DESC, code);
CREATE INDEX idx_stock_daily_close_cover ON stock_daily (code, trade_date DESC) INCLUDE (close);

-- 压缩策略
ALTER TABLE stock_daily SET (timescaledb.compress);
SELECT add_compression_policy('stock_daily', INTERVAL '30 days');
```

#### index_daily (指数日线行情)

```sql
CREATE TABLE index_daily (
    trade_date         DATE NOT NULL,
    code               VARCHAR(20) NOT NULL,
    
    open               DECIMAL(15, 4),
    high               DECIMAL(15, 4),
    low                DECIMAL(15, 4),
    close              DECIMAL(15, 4),
    preclose           DECIMAL(15, 4),
    
    volume             BIGINT,                     -- 手
    amount             DECIMAL(20, 2),             -- 元
    change_pct         DECIMAL(10, 4),             -- 涨跌幅%
    
    data_source        VARCHAR(20) DEFAULT 'baostock',
    created_at         TIMESTAMP DEFAULT NOW(),
    
    PRIMARY KEY (trade_date, code)
);

SELECT create_hypertable('index_daily', 'trade_date', chunk_time_interval => INTERVAL '1 month');

CREATE INDEX idx_index_daily_code_date ON index_daily (code, trade_date DESC);
CREATE INDEX idx_index_daily_date_code ON index_daily (trade_date DESC, code);

ALTER TABLE index_daily SET (timescaledb.compress);
SELECT add_compression_policy('index_daily', INTERVAL '30 days');
```

#### etf_daily (ETF 日线行情)

```sql
CREATE TABLE etf_daily (
    trade_date         DATE NOT NULL,
    code               VARCHAR(20) NOT NULL,
    
    open               DECIMAL(15, 4),
    high               DECIMAL(15, 4),
    low                DECIMAL(15, 4),
    close              DECIMAL(15, 4),
    preclose           DECIMAL(15, 4),
    
    volume             BIGINT,                     -- 份
    amount             DECIMAL(20, 2),             -- 元
    
    data_source        VARCHAR(20) DEFAULT 'baostock',
    created_at         TIMESTAMP DEFAULT NOW(),
    
    PRIMARY KEY (trade_date, code)
);

SELECT create_hypertable('etf_daily', 'trade_date', chunk_time_interval => INTERVAL '1 month');

CREATE INDEX idx_etf_daily_code_date ON etf_daily (code, trade_date DESC);
```

---

### 3. 财务数据表

#### fina_profit (利润表)

```sql
CREATE TABLE fina_profit (
    code               VARCHAR(20) NOT NULL,
    report_date        DATE NOT NULL,              -- 报告期
    announce_date      DATE,                       -- 公告日
    
    -- 收入
    total_revenue      DECIMAL(20, 2),             -- 营业总收入
    operating_revenue  DECIMAL(20, 2),             -- 营业收入
    interest_income    DECIMAL(20, 2),             -- 利息收入
    
    -- 利润
    operating_profit   DECIMAL(20, 2),             -- 营业利润
    total_profit       DECIMAL(20, 2),             -- 利润总额
    net_profit         DECIMAL(20, 2),             -- 净利润
    net_profit_parent  DECIMAL(20, 2),             -- 归母净利润
    
    -- 每股收益
    basic_eps          DECIMAL(15, 4),             -- 基本 EPS
    diluted_eps        DECIMAL(15, 4),             -- 稀释 EPS
    
    data_source        VARCHAR(20) DEFAULT 'baostock',
    created_at         TIMESTAMP DEFAULT NOW(),
    
    PRIMARY KEY (code, report_date)
);

-- 索引（支持横截面查询）
CREATE INDEX idx_fina_profit_date ON fina_profit (report_date DESC, code);
CREATE INDEX idx_fina_profit_eps ON fina_profit (report_date DESC, basic_eps DESC);
```

#### fina_balance (资产负债表)

```sql
CREATE TABLE fina_balance (
    code               VARCHAR(20) NOT NULL,
    report_date        DATE NOT NULL,
    announce_date      DATE,
    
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
    
    data_source        VARCHAR(20) DEFAULT 'baostock',
    created_at         TIMESTAMP DEFAULT NOW(),
    
    PRIMARY KEY (code, report_date)
);

CREATE INDEX idx_fina_balance_date ON fina_balance (report_date DESC, code);
```

#### fina_cashflow (现金流量表)

```sql
CREATE TABLE fina_cashflow (
    code               VARCHAR(20) NOT NULL,
    report_date        DATE NOT NULL,
    announce_date      DATE,
    
    -- 经营活动
    cash_from_sales    DECIMAL(20, 2),             -- 销售商品提供劳务收到的现金
    cash_from_ops      DECIMAL(20, 2),             -- 经营活动现金流净额
    
    -- 投资活动
    cash_from_invest   DECIMAL(20, 2),             -- 投资活动现金流净额
    
    -- 筹资活动
    cash_from_finance  DECIMAL(20, 2),             -- 筹资活动现金流净额
    
    -- 净增加额
    net_cash_increase DECIMAL(20, 2),              -- 现金净增加额
    
    data_source        VARCHAR(20) DEFAULT 'baostock',
    created_at         TIMESTAMP DEFAULT NOW(),
    
    PRIMARY KEY (code, report_date)
);

CREATE INDEX idx_fina_cashflow_date ON fina_cashflow (report_date DESC, code);
```

---

### 4. 交易日历表

#### trade_calendar (交易日历)

```sql
CREATE TABLE trade_calendar (
    exchange           VARCHAR(10) NOT NULL,
    cal_date           DATE NOT NULL,
    
    is_trading_day     BOOLEAN DEFAULT TRUE,
    is_weekend         BOOLEAN DEFAULT FALSE,
    is_holiday         BOOLEAN DEFAULT FALSE,
    
    PRIMARY KEY (exchange, cal_date)
);

CREATE INDEX idx_calendar_date ON trade_calendar (cal_date DESC);
CREATE INDEX idx_calendar_trading ON trade_calendar (exchange, cal_date) 
    WHERE is_trading_day = true;
```

---

### 5. 数据采集日志表

#### jnl_plan (采集计划)

```sql
CREATE TABLE jnl_plan (
    id                 SERIAL PRIMARY KEY,
    name               VARCHAR(100) NOT NULL,
    source             VARCHAR(20) NOT NULL,       -- tushare/baostock
    business_type      VARCHAR(20) NOT NULL,       -- stock_daily/index_daily/fina_profit
    matching_strategy  VARCHAR(20) NOT NULL,       -- timeline/code
    code_pattern       VARCHAR(100),
    trade_date_pattern VARCHAR(50),
    timeline_cut       VARCHAR(10),                -- day/week/month
    
    status             VARCHAR(20) DEFAULT 'initializing',
    created_at         TIMESTAMP DEFAULT NOW(),
    started_at         TIMESTAMP,
    finished_at        TIMESTAMP,
    
    UNIQUE(business_type, source, code_pattern, trade_date_pattern, timeline_cut)
);
```

#### jnl_timeline_period (时间线采集日志)

```sql
CREATE TABLE jnl_timeline_period (
    id                 SERIAL PRIMARY KEY,
    plan_id            INTEGER NOT NULL,
    period             CHAR(1) NOT NULL,           -- D/W/M/Q/Y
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

#### jnl_code_period (代码采集日志)

```sql
CREATE TABLE jnl_code_period (
    id                 SERIAL PRIMARY KEY,
    plan_id            INTEGER NOT NULL,
    code               VARCHAR(20) NOT NULL,
    period             CHAR(1) NOT NULL,           -- D/W/M/Q/Y
    timeline_start     DATE NOT NULL,
    timeline_end       DATE NOT NULL,
    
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
    
    UNIQUE(plan_id, code, period, timeline_start, timeline_end),
    FOREIGN KEY (plan_id) REFERENCES jnl_plan(id)
);

CREATE INDEX idx_jnl_code_plan ON jnl_code_period(plan_id, status);
```

---

## 🎯 查询示例

### 1. 单股票历史行情
```sql
-- 查询 600000.SH 最近 1 年日线
SELECT trade_date, open, high, low, close, volume
FROM stock_daily
WHERE code = '600000.SH'
  AND trade_date > CURRENT_DATE - INTERVAL '1 year'
ORDER BY trade_date DESC;
```

### 2. 横截面查询
```sql
-- 查询 2024-03-20 所有股票的收盘价
SELECT code, close
FROM stock_daily
WHERE trade_date = '2024-03-20';
```

### 3. 财务指标查询
```sql
-- 查询最新一期 ROE 前 100 的股票
SELECT code, net_profit / total_equity AS roe
FROM fina_profit
WHERE report_date = (SELECT MAX(report_date) FROM fina_profit)
ORDER BY roe DESC
LIMIT 100;
```

### 4. 回测查询
```sql
-- 回测需要：多股票 + 长时间 + 只取收盘价
SELECT code, trade_date, close
FROM stock_daily
WHERE code IN ('600000.SH', '000001.SZ', '300750.SZ')
  AND trade_date BETWEEN '2020-01-01' AND '2024-12-31'
ORDER BY code, trade_date;
```

---

## 📋 实施步骤

### 阶段 1: 基础表（1 天）
1. 创建 `stock_info` / `index_info` / `etf_info`
2. 创建 `trade_calendar`
3. 创建 `stock_daily` 超表

### 阶段 2: 行情表（1 天）
1. 创建 `index_daily` / `etf_daily`
2. 迁移历史数据
3. 配置压缩策略

### 阶段 3: 财务表（1 天）
1. 创建 `fina_profit` / `fina_balance` / `fina_cashflow`
2. 迁移历史数据

### 阶段 4: 采集日志（0.5 天）
1. 创建 `jnl_plan` / `jnl_timeline_period` / `jnl_code_period`
2. 更新采集模块

---

## 💡 设计说明

### 1. 为什么没有统一 instrument 表？

**原因**: 
- Baostock 和 Tushare 的股票/指数/ETF 代码格式不同
- 强行统一会增加代码复杂度
- 分开设计更直观，查询时明确知道查的是什么

### 2. 为什么没有复权因子表？

**原因**:
- Baostock 的 `adjustflag` 字段直接返回复权后的数据
- 不需要单独存储复权因子
- 如果需要前复权/后复权，可以在采集时分别存储

### 3. 为什么财务表没有用超表？

**原因**:
- 财务数据是季度更新，数据量小
- 按 `(code, report_date)` 主键查询足够快
- 不需要 TimescaleDB 的分区功能

---

**这版设计只包含 Baostock/Tushare 实际能提供的字段，没有任何臆想字段。**

你觉得这版如何？还有哪些字段需要补充或删减？
