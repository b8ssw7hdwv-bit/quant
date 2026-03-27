# 索引重复检查报告

**检查日期**: 2026-03-27  
**文档**: `notebooks/概要设计.md`

---

## 🔴 重复索引发现

### 重复索引统计

| 索引名 | 首次定义行号 | 重复定义行号 | 状态 |
|--------|------------|------------|------|
| `idx_bar_daily_date_asset` | 1272 | 1478 | 🔴 重复 |
| `idx_bar_daily_close_cover` | 1273 | 1473 | 🔴 重复 |
| `idx_indicator_roe_desc` | - | 1482 | ⚠️ 新定义 |
| `idx_indicator_netprofit_margin_desc` | - | 1485 | ⚠️ 新定义 |

---

## 详细对比

### 1. idx_bar_daily_date_asset 🔴

**首次定义 (行 1272)**:
```sql
CREATE INDEX idx_bar_daily_date_asset ON bar_daily (trade_date DESC, asset_id);
```

**重复定义 (行 1478)**:
```sql
CREATE INDEX idx_bar_daily_date_asset 
ON bar_daily (trade_date DESC, asset_id);
```

**评估**: 🔴 **完全重复**，需删除行 1478 的定义

---

### 2. idx_bar_daily_close_cover 🔴

**首次定义 (行 1273)**:
```sql
CREATE INDEX idx_bar_daily_close_cover ON bar_daily (asset_id, trade_date DESC) INCLUDE (close, volume);
```

**重复定义 (行 1473)**:
```sql
CREATE INDEX idx_bar_daily_close_cover 
ON bar_daily (asset_id, trade_date DESC) 
INCLUDE (close, volume);
```

**评估**: 🔴 **完全重复**，需删除行 1473 的定义

---

### 3. idx_indicator_roe_desc ⚠️

**TimescaleDB 章节定义 (行 1482)**:
```sql
CREATE INDEX idx_indicator_roe_desc 
ON fin_indicator (report_date DESC, roe DESC NULLS LAST);
```

**检查是否有重复**:
```bash
grep "idx_indicator_roe" notebooks/概要设计.md
```

**结果**: 
- 行 1315: `CREATE INDEX idx_indicator_roe ON fin_indicator (report_date DESC, roe DESC);`
- 行 1482: `CREATE INDEX idx_indicator_roe_desc ON fin_indicator (report_date DESC, roe DESC NULLS LAST);`

**评估**: ⚠️ **功能重复，名称不同**
- `idx_indicator_roe` (行 1315) - 简单定义
- `idx_indicator_roe_desc` (行 1482) - 添加 NULLS LAST

**建议**: 保留 `idx_indicator_roe_desc` (更完善)，删除 `idx_indicator_roe`

---

### 4. idx_indicator_netprofit_margin_desc ⚠️

**TimescaleDB 章节定义 (行 1485)**:
```sql
CREATE INDEX idx_indicator_netprofit_margin_desc 
ON fin_indicator (report_date DESC, netprofit_margin DESC NULLS LAST);
```

**检查是否有重复**:
```bash
grep "idx_indicator_netprofit_margin" notebooks/概要设计.md
```

**结果**: 
- 行 1316: `CREATE INDEX idx_indicator_netprofit_margin ON fin_indicator (report_date DESC, netprofit_margin DESC);`
- 行 1485: `CREATE INDEX idx_indicator_netprofit_margin_desc ON fin_indicator (report_date DESC, netprofit_margin DESC NULLS LAST);`

**评估**: ⚠️ **功能重复，名称不同**
- `idx_indicator_netprofit_margin` (行 1316) - 简单定义
- `idx_indicator_netprofit_margin_desc` (行 1485) - 添加 NULLS LAST

**建议**: 保留 `idx_indicator_netprofit_margin_desc` (更完善)，删除 `idx_indicator_netprofit_margin`

---

## 📋 修订建议

### 必须删除 🔴

**TimescaleDB 超表配置章节** (第 1470-1490 行) 中的重复索引：

```sql
-- ❌ 删除以下重复定义（行 1473-1486）
CREATE INDEX idx_bar_daily_close_cover 
ON bar_daily (asset_id, trade_date DESC) 
INCLUDE (close, volume);

-- 行情数据：横截面查询索引 (加速因子计算)
CREATE INDEX idx_bar_daily_date_asset 
ON bar_daily (trade_date DESC, asset_id);

-- 财务数据：指标排序索引 (加速选股)
CREATE INDEX idx_indicator_roe_desc 
ON fin_indicator (report_date DESC, roe DESC NULLS LAST);

CREATE INDEX idx_indicator_netprofit_margin_desc 
ON fin_indicator (report_date DESC, netprofit_margin DESC NULLS LAST);
```

**理由**: 这些索引已在"额外索引汇总"章节定义，重复创建会导致错误。

---

### 建议优化 ⚠️

**统一索引命名和定义**:

```sql
-- 行 1315: 替换为更完善的定义
-- 修订前
CREATE INDEX idx_indicator_roe ON fin_indicator (report_date DESC, roe DESC);

-- 修订后
CREATE INDEX idx_indicator_roe_desc ON fin_indicator (report_date DESC, roe DESC NULLS LAST);
```

```sql
-- 行 1316: 替换为更完善的定义
-- 修订前
CREATE INDEX idx_indicator_netprofit_margin ON fin_indicator (report_date DESC, netprofit_margin DESC);

-- 修订后
CREATE INDEX idx_indicator_netprofit_margin_desc ON fin_indicator (report_date DESC, netprofit_margin DESC NULLS LAST);
```

---

## ✅ 最终索引清单

**去重后应保留的索引** (共 41 个):

### 基本信息表 (4 个)
```sql
idx_asset_market
idx_asset_industry
idx_asset_category
idx_asset_underlying_index
```

### 行情信息表 (7 个)
```sql
idx_bar_daily_date_asset          -- ✅ 保留
idx_bar_daily_close_cover         -- ✅ 保留
idx_bar_minute_asset_time
idx_bar_period_asset_date
idx_adj_factor_asset
idx_daily_indicator_trade_date
idx_daily_indicator_pe
idx_daily_indicator_pb
idx_daily_indicator_mv
```

### 财务信息表 (6 个)
```sql
idx_income_stmt_net_profit
idx_balance_sheet_total_assets
idx_cash_flow_operating
idx_indicator_roe_desc            -- ⚠️ 重命名（添加 NULLS LAST）
idx_indicator_netprofit_margin_desc -- ⚠️ 重命名（添加 NULLS LAST）
idx_forecast_ann_date
idx_forecast_type
idx_express_report_date
```

### 量化因子表 (4 个)
```sql
idx_factor_daily_mom
idx_factor_daily_pe
idx_factor_daily_roe
```

### 可选表 (7 个)
```sql
idx_consensus_report_date
idx_consensus_surprise
idx_industry_asset
idx_industry_code
idx_industry_current
idx_concept_current
idx_concept_asset
idx_concept_code
idx_hold_north_trade_date
idx_hold_north_ratio
```

### 采集日志表 (5 个)
```sql
idx_jnl_plan_status
idx_jnl_plan_name
idx_jnl_timeline_plan
idx_jnl_code_plan
idx_jnl_code_min_plan
```

**总计**: 41 个索引（去重后）

---

## 🎯 修订步骤

### 步骤 1: 删除 TimescaleDB 章节的重复索引

**位置**: 行 1473-1486

**删除内容**:
```sql
-- ============================================================================
-- 3. 索引优化
-- ============================================================================

-- 行情数据：覆盖索引 (加速只查询收盘价的场景)
CREATE INDEX idx_bar_daily_close_cover 
ON bar_daily (asset_id, trade_date DESC) 
INCLUDE (close, volume);

-- 行情数据：横截面查询索引 (加速因子计算)
CREATE INDEX idx_bar_daily_date_asset 
ON bar_daily (trade_date DESC, asset_id);

-- 财务数据：指标排序索引 (加速选股)
CREATE INDEX idx_indicator_roe_desc 
ON fin_indicator (report_date DESC, roe DESC NULLS LAST);

CREATE INDEX idx_indicator_netprofit_margin_desc 
ON fin_indicator (report_date DESC, netprofit_margin DESC NULLS LAST);
```

### 步骤 2: 更新财务信息表索引定义

**位置**: 行 1315-1316

**修订前**:
```sql
CREATE INDEX idx_indicator_roe ON fin_indicator (report_date DESC, roe DESC);
CREATE INDEX idx_indicator_netprofit_margin ON fin_indicator (report_date DESC, netprofit_margin DESC);
```

**修订后**:
```sql
CREATE INDEX idx_indicator_roe_desc ON fin_indicator (report_date DESC, roe DESC NULLS LAST);
CREATE INDEX idx_indicator_netprofit_margin_desc ON fin_indicator (report_date DESC, netprofit_margin DESC NULLS LAST);
```

---

## 📊 重复索引统计

| 类别 | 数量 |
|------|------|
| 完全重复 | 2 个 |
| 功能重复（名称不同） | 2 个 |
| **总计需删除** | **4 个** |

---

**检查完成时间**: 2026-03-27  
**待删除**: 4 个重复索引  
**修订后索引总数**: 41 个
