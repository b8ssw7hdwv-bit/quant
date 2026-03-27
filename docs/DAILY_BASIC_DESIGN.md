# 日频指标表设计 (bar_daily_basic)

**数据源**: Tushare (daily_basic) + Baostock (query_valuation_data)  
**更新频率**: 每日  
**用途**: 存储每日估值指标、换手率、量比等日频数据

---

## 一、数据源字段对比

### 1.1 Tushare daily_basic 字段

| 字段名 | 类型 | 说明 | 单位 |
|--------|------|------|------|
| ts_code | str | TS 代码 | - |
| trade_date | str | 交易日期 | YYYYMMDD |
| close | float | 收盘价 | 元 |
| turnover_rate | float | 换手率 | % |
| turnover_rate_f | float | 换手率（自由流通） | % |
| volume_ratio | float | 量比 | - |
| pe | float | 市盈率（总市值/净利润） | - |
| pe_ttm | float | 市盈率（TTM） | - |
| pb | float | 市净率 | - |
| ps | float | 市销率 | - |
| ps_ttm | float | 市销率（TTM） | - |
| dv_ratio | float | 股息率 | % |
| dv_ttm | float | 股息率（TTM） | % |
| total_share | float | 总股本 | 万股 |
| float_share | float | 流通股本 | 万股 |
| free_share | float | 自由流通股本 | 万股 |
| total_mv | float | 总市值 | 万元 |
| circ_mv | float | 流通市值 | 万元 |

### 1.2 Baostock query_valuation_data 字段

| 字段名 | 类型 | 说明 | 单位 |
|--------|------|------|------|
| date | str | 交易所行情日期 | YYYY-MM-DD |
| code | str | 证券代码 | sh.600000 |
| close | float | 今收盘价 | 元 |
| peTTM | float | 滚动市盈率 | - |
| psTTM | float | 滚动市销率 | - |
| pcfNcfTTM | float | 滚动市现率 | - |
| pbMRQ | float | 市净率 | - |

### 1.3 字段覆盖对比

| 指标类别 | Tushare | Baostock | 覆盖情况 |
|----------|---------|----------|---------|
| **价格指标** | ✅ close | ✅ close | ✅ 完全覆盖 |
| **市盈率** | ✅ pe, pe_ttm | ✅ peTTM | ✅ Tushare 更全 |
| **市销率** | ✅ ps, ps_ttm | ✅ psTTM | ✅ Tushare 更全 |
| **市现率** | ❌ 无 | ✅ pcfNcfTTM | ⚠️ 仅 Baostock |
| **市净率** | ✅ pb | ✅ pbMRQ | ✅ 完全覆盖 |
| **股息率** | ✅ dv_ratio, dv_ttm | ❌ 无 | ⚠️ 仅 Tushare |
| **股本指标** | ✅ total_share, float_share, free_share | ❌ 无 | ⚠️ 仅 Tushare |
| **市值指标** | ✅ total_mv, circ_mv | ❌ 无 | ⚠️ 仅 Tushare |
| **交易指标** | ✅ turnover_rate, turnover_rate_f, volume_ratio | ❌ 无 | ⚠️ 仅 Tushare |

**结论**: 
- **Tushare**: 18 个字段，覆盖全面
- **Baostock**: 7 个字段，只有估值指标
- **建议**: 以 Tushare 为主，Baostock 补充市现率 (pcfNcfTTM)

---

## 二、标准化表结构设计

```sql
-- ============================================================================
-- 日频指标表 (bar_daily_basic)
-- ============================================================================

DROP TABLE IF EXISTS bar_daily_basic;
CREATE TABLE bar_daily_basic (
    -- 基础信息
    asset_id             VARCHAR(20) NOT NULL,       -- 资产代码：600000.SH
    trade_date           DATE NOT NULL,              -- 交易日期
    
    -- 价格指标
    close                DECIMAL(15, 4),             -- 收盘价（元）
    
    -- 估值指标（PE）
    pe                   DECIMAL(15, 4),             -- 市盈率（总市值/净利润）
    pe_ttm               DECIMAL(15, 4),             -- 市盈率（TTM）
    
    -- 估值指标（PS）
    ps                   DECIMAL(15, 4),             -- 市销率
    ps_ttm               DECIMAL(15, 4),             -- 市销率（TTM）
    
    -- 估值指标（PCF）
    pcf_ncf_ttm          DECIMAL(15, 4),             -- 市现率（TTM）
    
    -- 估值指标（PB）
    pb                   DECIMAL(15, 4),             -- 市净率
    
    -- 股息率
    dv_ratio             DECIMAL(10, 4),             -- 股息率（%）
    dv_ttm               DECIMAL(10, 4),             -- 股息率（TTM，%）
    
    -- 交易指标
    turnover_rate        DECIMAL(10, 4),             -- 换手率（%）
    turnover_rate_f      DECIMAL(10, 4),             -- 换手率（自由流通，%）
    volume_ratio         DECIMAL(10, 4),             -- 量比
    
    -- 股本指标（万股）
    total_share          DECIMAL(20, 2),             -- 总股本（万股）
    float_share          DECIMAL(20, 2),             -- 流通股本（万股）
    free_share           DECIMAL(20, 2),             -- 自由流通股本（万股）
    
    -- 市值指标（万元）
    total_mv             DECIMAL(20, 2),             -- 总市值（万元）
    circ_mv              DECIMAL(20, 2),             -- 流通市值（万元）
    
    -- 采集用途
    data_source          VARCHAR(20) DEFAULT 'tushare',
    jnl_plan_id          INTEGER,
    jnl_step_id          INTEGER,
    created_at           TIMESTAMP DEFAULT NOW(),
    update_at            TIMESTAMP DEFAULT NOW(),
    
    PRIMARY KEY (asset_id, trade_date)
);

-- 索引
CREATE INDEX idx_daily_basic_trade_date ON bar_daily_basic (trade_date DESC, asset_id);
CREATE INDEX idx_daily_basic_pe ON bar_daily_basic (trade_date DESC, pe_ttm DESC);
CREATE INDEX idx_daily_basic_pb ON bar_daily_basic (trade_date DESC, pb DESC);
CREATE INDEX idx_daily_basic_mv ON bar_daily_basic (trade_date DESC, total_mv DESC);

-- TimescaleDB 超表配置
SELECT create_hypertable('bar_daily_basic', 'trade_date',
    chunk_time_interval => INTERVAL '1 month',
    if_not_exists => TRUE);

-- 压缩策略（90 天后压缩）
ALTER TABLE bar_daily_basic SET (timescaledb.compress);
SELECT add_compression_policy('bar_daily_basic', INTERVAL '90 days');
```

---

## 三、字段映射关系

### 3.1 Tushare → 标准字段

| Tushare 字段 | 标准字段 | 转换逻辑 |
|-------------|---------|---------|
| ts_code | asset_id | 保持不变 |
| trade_date | trade_date | YYYYMMDD → DATE |
| close | close | 保持不变 |
| pe | pe | 保持不变 |
| pe_ttm | pe_ttm | 保持不变 |
| pb | pb | 保持不变 |
| ps | ps | 保持不变 |
| ps_ttm | ps_ttm | 保持不变 |
| dv_ratio | dv_ratio | 保持不变 |
| dv_ttm | dv_ttm | 保持不变 |
| turnover_rate | turnover_rate | 保持不变 |
| turnover_rate_f | turnover_rate_f | 保持不变 |
| volume_ratio | volume_ratio | 保持不变 |
| total_share | total_share | 保持不变（万股） |
| float_share | float_share | 保持不变（万股） |
| free_share | free_share | 保持不变（万股） |
| total_mv | total_mv | 保持不变（万元） |
| circ_mv | circ_mv | 保持不变（万元） |

### 3.2 Baostock → 标准字段

| Baostock 字段 | 标准字段 | 转换逻辑 |
|--------------|---------|---------|
| code | asset_id | sh.600000 → 600000.SH |
| date | trade_date | YYYY-MM-DD → DATE |
| close | close | 保持不变 |
| peTTM | pe_ttm | 驼峰转下划线 |
| psTTM | ps_ttm | 驼峰转下划线 |
| pcfNcfTTM | pcf_ncf_ttm | 驼峰转下划线 |
| pbMRQ | pb | 简化字段名 |

---

## 四、数据采集策略

### 4.1 推荐方案

**主数据源**: Tushare daily_basic  
**补充数据源**: Baostock query_valuation_data（补充 pcf_ncf_ttm）

### 4.2 采集配置示例

```yaml
collects:
  - name: "日频指标_Tushare"
    mode: "sync"
    cron: "0 20 * * *"  # 每晚 20:00 执行
    strategy:
      business_type: "日频指标"
      matching: "timeline"
      trade_date_pattern: "today-1"  # 获取昨日数据
      timeline_cut: "day"
    reader:
      source: "tushare"
      type: "daily_basic"
      enable: true
    mapper:
      type: "tushare_daily_basic"
      enable: true
    writer:
      type: "pg/daily_basic"
      enable: true
      table_name: "bar_daily_basic"

  - name: "日频估值_Baostock"
    mode: "sync"
    cron: "0 20 * * *"
    strategy:
      business_type: "日频估值"
      matching: "timeline"
      trade_date_pattern: "today-1"
      timeline_cut: "day"
    reader:
      source: "baostock"
      type: "valuation_daily"
      enable: true
    mapper:
      type: "baostock_valuation"
      enable: true
      # 只映射 pcf_ncf_ttm 字段
    writer:
      type: "pg/daily_basic"
      enable: true
      table_name: "bar_daily_basic"
      update_columns: ["pcf_ncf_ttm"]  # 只更新市现率
```

---

## 五、使用示例

### 5.1 低估值选股

```sql
-- 查询 PE < 20 且 PB < 2 的股票
SELECT asset_id, pe_ttm, pb, total_mv
FROM bar_daily_basic
WHERE trade_date = CURRENT_DATE
  AND pe_ttm > 0  -- 排除亏损股
  AND pe_ttm < 20
  AND pb < 2
ORDER BY pe_ttm ASC
LIMIT 100;
```

### 5.2 高股息选股

```sql
-- 查询股息率 > 5% 的股票
SELECT asset_id, dv_ttm, pe_ttm, total_mv
FROM bar_daily_basic
WHERE trade_date = CURRENT_DATE
  AND dv_ttm > 5
ORDER BY dv_ttm DESC
LIMIT 100;
```

### 5.3 量价异动选股

```sql
-- 查询量比 > 3 且换手率 > 10% 的股票
SELECT asset_id, volume_ratio, turnover_rate_f, close
FROM bar_daily_basic
WHERE trade_date = CURRENT_DATE
  AND volume_ratio > 3
  AND turnover_rate_f > 10
ORDER BY volume_ratio DESC
LIMIT 100;
```

---

## 六、存储估算

| 数据项 | 股票数 | 时间跨度 | 记录数 | 存储（压缩前） | 存储（压缩后） |
|--------|--------|----------|--------|--------------|--------------|
| 日频指标 | 5000 | 1 年 | ~120 万 | ~200MB | ~20MB |
| 日频指标 | 5000 | 10 年 | ~1200 万 | ~2GB | ~200MB |

**压缩比**: 约 10:1  
**更新频率**: 每日盘后更新

---

**文档位置**: `docs/human/概要设计.md` (已添加到行情信息章节)  
**表名**: `bar_daily_basic`  
**优先级**: ⭐⭐⭐⭐⭐ (核心表，必须创建)
