# SQL DDL 审查问题清单

**审查日期**: 2026-03-24  
**文档**: `docs/human/概要设计.md`

---

## 一、已修复问题 ✅

### 1.1 语法错误

| 表名 | 问题 | 修复状态 |
|------|------|---------|
| `base_asset` | `mgr_name` 后缺少逗号，`mgt_fee` 前缺少逗号 | ✅ 已修复 |
| `base_calendar_daily` | 最后有多余逗号 | ✅ 已修复 |
| `bar_minute` | 主键定义为 `trade_date` 但字段是 `trade_time` | ✅ 已修复 |
| `bar_period` | 主键定义为 `trade_date` 但字段是 `period_date` | ✅ 已修复 |
| `bar_adj_factor_daily` | `DECIMAL(20,10)` 格式不统一 | ✅ 已修复 |

### 1.2 注释错误

| 表名 | 问题 | 修复状态 |
|------|------|---------|
| `bar_daily` | `low` 注释写为"开盘价"，`close` 注释写为"最低价" | ✅ 已修复 |
| `bar_minute` | `low` 注释写为"开盘价"，`close` 注释写为"最低价" | ✅ 已修复 |
| `bar_period` | `low` 注释写为"开盘价"，`close` 注释写为"最低价" | ✅ 已修复 |

### 1.3 表结构调整

| 调整内容 | 修复状态 |
|----------|---------|
| 将 `fin_consensus` 移到"可选表"章节 | ✅ 已完成 |
| 将 `dim_industry` 移到"可选表"章节 | ✅ 已完成 |
| 将 `dim_concept` 移到"可选表"章节 | ✅ 已完成 |
| 将 `hold_north` 移到"可选表"章节 | ✅ 已完成 |

---

## 二、待确认问题 ⏳

### 2.1 外键约束

| 表名 | 问题 | 建议 |
|------|------|------|
| `base_asset` | 外键引用字典表，但字典表可能先删除 | 考虑移除或延后创建 |

### 2.2 缺失字段

| 表名 | 缺失字段 | 建议 |
|------|---------|------|
| `jnl_timeline_period` | `record_fail` | 补充字段 |
| `jnl_code_period` | `record_fail` | 补充字段 |
| `jnl_code_min` | `record_fail` | 补充字段 |

---

## 三、表分类

### 3.1 核心表 (必须创建)

| 类别 | 表名 | 说明 |
|------|------|------|
| **数据字典** | dict_asset, dict_exchange, dict_market, dict_publisher, dict_index_category, dict_list_status, dict_is_hs, dict_adj_type, dict_weight_rule, dict_act_ent_type | 10 张 |
| **基本信息** | base_asset, base_calendar_daily, base_dividend | 3 张 |
| **行情信息** | bar_daily, bar_minute, bar_period, bar_adj_factor_daily | 4 张 |
| **财务信息** | fin_income_stmt, fin_balance_sheet, fin_cash_flow_stmt, fin_indicator, fin_express, fin_forecast | 6 张 |
| **量化因子** | factor_daily | 1 张 |
| **采集日志** | jnl_plan, jnl_timeline_period, jnl_code_period, jnl_code_min | 4 张 |
| **小计** | | **28 张** |

### 3.2 可选表 (需要付费数据源)

| 表名 | 数据源 | 说明 |
|------|--------|------|
| fin_consensus | Wind/Choice | 分析师一致预期 |
| dim_industry | Tushare | 行业分类 |
| dim_concept | Tushare | 概念板块 |
| hold_north | Tushare | 北向资金持仓 |
| **小计** | | **4 张** |

---

## 四、下一步行动

1. ✅ 文档修订完成
2. ⏳ 生成完整 SQL DDL 文件
3. ⏳ 用户审查 SQL DDL
4. ⏳ 导入数据库测试
5. ⏳ 验证表结构

---

**文档位置**: `docs/human/概要设计.md`  
**SQL DDL 位置**: `sql/schema_v2.sql` (待生成)
