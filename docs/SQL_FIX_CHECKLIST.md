# 概要设计.md SQL 格式修改清单

**修改日期**: 2026-03-27  
**文件**: `notebooks/概要设计.md`

---

## 一、语法错误修复

### 1.1 base_calendar_daily (行号：~665)

**修改前**:
```sql
CREATE TABLE base_calendar_daily (
    cal_date DATE PRIMARY KEY,                -- 日历日期
    is_open BOOLEAN DEFAULT FALSE,            -- 是否可交易
    is_weekend BOOLEAN DEFAULT FALSE,         -- 是否周末
    is_holiday BOOLEAN DEFAULT FALSE,         -- 是否假日
    holiday_name VARCHAR(100),                -- 节假日名称
    jnl_plan_id INTEGER,                      -- 同步计划 id
    jnl_step_id INTEGER,                      -- 同步步骤 id

    -- 采集用途
    data_source VARCHAR(20) NOT NULL,
    jnl_plan_id INTEGER,
    jnl_step_id INTEGER,
    created_at TIMESTAMP DEFAULT NOW(),
    update_at TIMESTAMP DEFAULT NOW(),
);
```

**修改后**:
```sql
CREATE TABLE base_calendar_daily (
    cal_date             DATE PRIMARY KEY,                -- 日历日期
    is_open              BOOLEAN DEFAULT FALSE,           -- 是否可交易
    is_weekend           BOOLEAN DEFAULT FALSE,           -- 是否周末
    is_holiday           BOOLEAN DEFAULT FALSE,           -- 是否假日
    holiday_name         VARCHAR(100),                    -- 节假日名称
    
    -- 采集用途
    data_source          VARCHAR(20) NOT NULL,
    jnl_plan_id          INTEGER,
    jnl_step_id          INTEGER,
    created_at           TIMESTAMP DEFAULT NOW(),
    update_at            TIMESTAMP DEFAULT NOW()
);
```

**修改点**:
- 删除 `jnl_plan_id` 和 `jnl_step_id` 的重复定义
- 删除最后多余的逗号
- 统一字段对齐

---

### 1.2 base_asset (行号：~628)

**修改前**:
```sql
    -- ETF
    underlying_index   VARCHAR(20),            -- 跟踪指数
    mgr_name                                   -- 基金管理人
    mgt_fee     DECIMAL(5, 4),                 -- 管理费率
```

**修改后**:
```sql
    -- ETF
    underlying_index   VARCHAR(20),            -- 跟踪指数
    mgr_name           VARCHAR(100),           -- 基金管理人
    mgt_fee            DECIMAL(5, 4),          -- 管理费率
```

**修改点**:
- `mgr_name` 后添加逗号和类型 `VARCHAR(100)`
- `mgt_fee` 前添加逗号

---

### 1.3 bar_daily (行号：~725)

**修改前**:
```sql
    -- OHLCV
    open DECIMAL(15, 4),                    -- 开盘价
    high DECIMAL(15, 4),                    -- 最高价
    low DECIMAL(15, 4),                     -- 开盘价  ❌ 错误
    close DECIMAL(15, 4),                   -- 最低价  ❌ 错误
```

**修改后**:
```sql
    -- OHLCV
    open                 DECIMAL(15, 4),                -- 开盘价
    high                 DECIMAL(15, 4),                -- 最高价
    low                  DECIMAL(15, 4),                -- 最低价  ✅ 修正
    close                DECIMAL(15, 4),                -- 收盘价  ✅ 修正
```

**修改点**:
- `low` 注释从"开盘价"改为"最低价"
- `close` 注释从"最低价"改为"收盘价"
- 统一字段对齐

---

### 1.4 bar_minute (行号：~755)

**修改前**:
```sql
-- 分时频
DROP TABLE IF EXISTS bar_minute;
CREATE TABLE bar_minute (

    asset_id VARCHAR(20) NOT NULL,          -- 资产 id
    trade_time DATE NOT NULL,               -- 交易时间

    -- OHLCV
    open DECIMAL(15, 4),                    -- 开盘价
    high DECIMAL(15, 4),                    -- 最高价
    low DECIMAL(15, 4),                     -- 开盘价  ❌ 错误
    close DECIMAL(15, 4),                   -- 最低价  ❌ 错误
    volume BIGINT,                          -- 成交量

    turnover DECIMAL(20, 2),                -- 成交额
    adj_type CHAR(1) DEFAULT '3',           -- 复权类型

    -- 采集用途
    data_source VARCHAR(20) NOT NULL,
    jnl_plan_id INTEGER,
    jnl_step_id INTEGER,
    created_at TIMESTAMP DEFAULT NOW(),
    update_at TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (asset_id,trade_date)       -- ❌ 错误：应该是 trade_time
);
```

**修改后**:
```sql
-- 分钟频
DROP TABLE IF EXISTS bar_minute;
CREATE TABLE bar_minute (
    asset_id             VARCHAR(20) NOT NULL,          -- 资产 id
    trade_time           TIMESTAMP NOT NULL,            -- 交易时间
    
    -- OHLCV
    open                 DECIMAL(15, 4),                -- 开盘价
    high                 DECIMAL(15, 4),                -- 最高价
    low                  DECIMAL(15, 4),                -- 最低价
    close                DECIMAL(15, 4),                -- 收盘价
    volume               BIGINT,                        -- 成交量
    
    turnover             DECIMAL(20, 2),                -- 成交额
    adj_type             CHAR(1) DEFAULT '3',           -- 复权类型
    
    -- 采集用途
    data_source          VARCHAR(20) NOT NULL,
    jnl_plan_id          INTEGER,
    jnl_step_id          INTEGER,
    created_at           TIMESTAMP DEFAULT NOW(),
    update_at            TIMESTAMP DEFAULT NOW(),
    
    PRIMARY KEY (asset_id, trade_time)
);
```

**修改点**:
- `trade_time` 类型从 `DATE` 改为 `TIMESTAMP`
- `low` 注释从"开盘价"改为"最低价"
- `close` 注释从"最低价"改为"收盘价"
- 主键从 `(asset_id,trade_date)` 改为 `(asset_id,trade_time)`
- 统一字段对齐

---

### 1.5 bar_period (行号：~785)

**修改前**:
```sql
-- 周/月/季/年频
DROP TABLE IF EXISTS bar_period;
CREATE TABLE bar_period (

    asset_id VARCHAR(20) NOT NULL,          -- 资产 id
    period_date DATE NOT NULL,              -- 周期日期（最后一个交易日）
    period VARCHAR(1) NOT NULL,             -- 周期标识：D/W/M/Q/Y（日，周，月，季，年）

    -- OHLCV
    open DECIMAL(15, 4),                    -- 开盘价
    high DECIMAL(15, 4),                    -- 最高价
    low DECIMAL(15, 4),                     -- 开盘价  ❌ 错误
    close DECIMAL(15, 4),                   -- 最低价  ❌ 错误
    volume BIGINT,                          -- 成交量

    turnover DECIMAL(20, 2),                -- 成交额
    turnover_rate DECIMAL(10, 4),           -- 换手率
    pre_close DECIMAL(15, 4),               -- 上一周期收盘价
    change DECIMAL(15, 4),                  -- 涨跌额
    change_pct DECIMAL(10, 4),              -- 涨跌幅
    adj_type CHAR(1) DEFAULT '3',           -- 复权类型

    -- 采集用途
    data_source VARCHAR(20) NOT NULL,
    jnl_plan_id INTEGER,
    jnl_step_id INTEGER,
    created_at TIMESTAMP DEFAULT NOW(),
    update_at TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (asset_id,trade_date)       -- ❌ 错误：应该是 period_date
);
```

**修改后**:
```sql
-- 周/月/季/年频
DROP TABLE IF EXISTS bar_period;
CREATE TABLE bar_period (
    asset_id             VARCHAR(20) NOT NULL,          -- 资产 id
    period_date          DATE NOT NULL,                 -- 周期日期（最后一个交易日）
    period               VARCHAR(1) NOT NULL,           -- 周期标识：D/W/M/Q/Y
    
    -- OHLCV
    open                 DECIMAL(15, 4),                -- 开盘价
    high                 DECIMAL(15, 4),                -- 最高价
    low                  DECIMAL(15, 4),                -- 最低价
    close                DECIMAL(15, 4),                -- 收盘价
    volume               BIGINT,                        -- 成交量
    
    turnover             DECIMAL(20, 2),                -- 成交额
    turnover_rate        DECIMAL(10, 4),                -- 换手率
    pre_close            DECIMAL(15, 4),                -- 上一周期收盘价
    change               DECIMAL(15, 4),                -- 涨跌额
    change_pct           DECIMAL(10, 4),                -- 涨跌幅
    adj_type             CHAR(1) DEFAULT '3',           -- 复权类型
    
    -- 采集用途
    data_source          VARCHAR(20) NOT NULL,
    jnl_plan_id          INTEGER,
    jnl_step_id          INTEGER,
    created_at           TIMESTAMP DEFAULT NOW(),
    update_at            TIMESTAMP DEFAULT NOW(),
    
    PRIMARY KEY (asset_id, period_date)
);
```

**修改点**:
- `low` 注释从"开盘价"改为"最低价"
- `close` 注释从"最低价"改为"收盘价"
- 主键从 `(asset_id,trade_date)` 改为 `(asset_id,period_date)`
- 统一字段对齐

---

### 1.6 bar_adj_factor_daily (行号：~820)

**修改前**:
```sql
-- 复权因子（日频）
DROP TABLE IF EXISTS bar_adj_factor_daily;
CREATE TABLE bar_adj_factor_daily (
    asset_id VARCHAR(20) NOT NULL,          -- 资产 ID（ts_code / code）
    ex_date DATE        NOT NULL,           -- 中国结算：除权除息日
    adj_factor DECIMAL(20,10),              -- 复权因子
    pre_adj_factor DECIMAL(20,10),          -- 前复权因子，除权除息日前一个交易日的收盘价/除权除息日最近的一个交易日的前收盘价
    post_adj_factor DECIMAL(20,10),         -- 后复权因子，除权除息日最近的一个交易日的前收盘价/除权除息日前一个交易日的收盘价
    -- 采集用途
    data_source VARCHAR(20) NOT NULL,
    jnl_plan_id INTEGER,
    jnl_step_id INTEGER,
    created_at TIMESTAMP DEFAULT NOW(),
    update_at TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (asset_id,ex_date)
);
```

**修改后**:
```sql
-- 复权因子（日频）
DROP TABLE IF EXISTS bar_adj_factor_daily;
CREATE TABLE bar_adj_factor_daily (
    asset_id             VARCHAR(20) NOT NULL,          -- 资产 ID
    ex_date              DATE NOT NULL,                 -- 除权除息日
    adj_factor           DECIMAL(20, 10),               -- 复权因子
    pre_adj_factor       DECIMAL(20, 10),               -- 前复权因子
    post_adj_factor      DECIMAL(20, 10),               -- 后复权因子
    
    -- 采集用途
    data_source          VARCHAR(20) NOT NULL,
    jnl_plan_id          INTEGER,
    jnl_step_id          INTEGER,
    created_at           TIMESTAMP DEFAULT NOW(),
    update_at            TIMESTAMP DEFAULT NOW(),
    
    PRIMARY KEY (asset_id, ex_date)
);
```

**修改点**:
- `DECIMAL(20,10)` 改为 `DECIMAL(20, 10)` (添加空格)
- 简化过长的注释
- 统一字段对齐

---

## 二、表结构调整

### 2.1 移动付费表到独立章节

将以下 4 个表从主文档移到"可选表 (需要付费数据源)"章节：

1. **fin_consensus** (分析师一致预期) - 需要 Wind/Choice
2. **dim_industry** (行业分类) - 需要 Tushare 积分
3. **dim_concept** (概念板块) - 需要 Tushare 积分
4. **hold_north** (北向资金持仓) - 需要 Tushare 积分

**新增章节**:
```markdown
## 可选表 (需要付费数据源)

> **说明**: 以下表需要付费数据源 (Wind/Choice 等)，白嫖党建议跳过。

[上述 4 个表的 SQL 定义]
```

---

## 三、修改总结

| 表名 | 修改类型 | 修改点数 |
|------|---------|---------|
| base_calendar_daily | 语法错误 | 2 |
| base_asset | 语法错误 | 2 |
| bar_daily | 注释错误 | 2 |
| bar_minute | 主键/注释错误 | 5 |
| bar_period | 主键/注释错误 | 3 |
| bar_adj_factor_daily | 格式问题 | 3 |
| fin_consensus | 表位置调整 | 1 |
| dim_industry | 表位置调整 | 1 |
| dim_concept | 表位置调整 | 1 |
| hold_north | 表位置调整 | 1 |
| **总计** | | **21** |

---

## 四、修改后验证

修改完成后，请验证以下内容：

1. ✅ 所有 CREATE TABLE 语句语法正确
2. ✅ 所有字段注释正确 (特别是 OHLCV)
3. ✅ 所有主键定义正确
4. ✅ 所有 DECIMAL 格式统一 (有空格)
5. ✅ 付费表已移到独立章节

---

**修改优先级**: 
1. 🔴 语法错误 (base_calendar_daily, base_asset) - 必须修复
2. 🔴 主键错误 (bar_minute, bar_period) - 必须修复
3. 🟡 注释错误 (bar_daily, bar_minute, bar_period) - 建议修复
4. 🟡 格式问题 (bar_adj_factor_daily) - 建议修复
5. 🟢 表位置调整 - 可选
