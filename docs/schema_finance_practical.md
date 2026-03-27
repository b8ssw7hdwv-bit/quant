# 量化财务数据库表结构设计 (务实版)

**数据源**: Tushare Pro (基础免费) + Baostock (全量)  
**设计原则**: 只包含实际能获取的字段，衍生指标通过视图或计算获得

---

## 📊 数据源实际字段对比

### Baostock 实际能提供的字段

| 接口 | 实际字段 | 说明 |
|------|---------|------|
| query_profit_data | code, pubDate, statDate, roeAvg, npMargin, gpMargin, netProfit, epsTTM, MBRevenue, totalShare, liqaShare | 季频盈利能力 (11 字段) |
| query_operation_data | code, pubDate, statDate, NRTurnRatio, NRTurnDays, INVTurnRatio, INVTurnDays, CATurnRatio, AssetTurnRatio | 季频营运能力 (9 字段) |
| query_growth_data | code, pubDate, statDate, YOYEquity, YOYAsset, YOYNI, YOYEPSBasic, YOYPNI | 季频成长能力 (8 字段) |
| query_balance_data | code, pubDate, statDate, currentRatio, quickRatio, cashRatio, YOYLiability, liabilityToAsset, assetToEquity | 季频偿债能力 (9 字段) |
| query_cash_flow_data | code, pubDate, statDate, saleGoodsServiceCash, operateCashIn, operateCashInTotal, buyGoodsServiceCash, employeeCash, taxCash, operateCashOutTotal, operateCashFlow, investCashIn, investCashOut, investCashFlow, financeCashIn, financeCashOut, financeCashFlow, cashEquivalentsIncrease, beginCash, endCash | 季频现金流量 (19 字段) |
| query_dupont_data | code, pubDate, statDate, netProfit, totalProfit, roe, roa, equityMultiplier, netProfitMargin, assetTurnover | 季频杜邦分析 (10 字段) |
| query_performance_express_report | code, pubDate, statDate, revenue, operatingProfit, profitTotal, netProfit, eps, roe, totalAssets, totalLiability, totalEquity, yoyRevenue, yoyNetProfit | 业绩快报 (14 字段) |

### Tushare 实际能提供的字段 (基础免费)

| 接口 | 实际字段 | 说明 |
|------|---------|------|
| income (利润表) | ts_code, ann_date, end_date, revenue, operating_cost, operating_profit, total_profit, net_profit, basic_eps, diluted_eps | 基础字段 (10 字段) |
| balancesheet (资产负债表) | ts_code, ann_date, end_date, total_assets, total_liab, total_hldr_eqy_exc_min_int, money_cap, accounts_receiv, inventories | 基础字段 (9 字段) |
| cashflow (现金流量表) | ts_code, ann_date, end_date, n_cashflow_act, c_fr_sale_sg, c_paid_goods_s | 基础字段 (5 字段) |
| fina_indicator (财务指标) | ts_code, ann_date, end_date, eps, roe, netprofit_margin, grossprofit_margin, current_ratio, quick_ratio, debt_to_assets | 基础字段 (10 字段) |

---

## 📋 实际表结构 (只包含实际字段)

### 1. fin_income_stmt (利润表)

```sql
CREATE TABLE fin_income_stmt (
    -- 基础信息
    instrument_id      VARCHAR(20) NOT NULL,       -- 证券代码
    announcement_date  DATE NOT NULL,              -- 公告日期
    report_date        DATE NOT NULL,              -- 报告期末日期
    report_type        SMALLINT DEFAULT 1,         -- 1 合并/2 母公司
    
    -- 实际能获取的字段
    revenue            DECIMAL(20, 2),             -- 营业收入
    operating_cost     DECIMAL(20, 2),             -- 营业成本
    operating_profit   DECIMAL(20, 2),             -- 营业利润
    total_profit       DECIMAL(20, 2),             -- 利润总额
    net_profit         DECIMAL(20, 2),             -- 净利润
    net_profit_parent  DECIMAL(20, 2),             -- 归属于母公司股东的净利润
    basic_eps          DECIMAL(15, 4),             -- 基本每股收益
    diluted_eps        DECIMAL(15, 4),             -- 稀释每股收益
    
    -- 审计字段
    data_source        VARCHAR(20) DEFAULT 'tushare',
    created_at         TIMESTAMP DEFAULT NOW(),
    
    PRIMARY KEY (instrument_id, report_date, report_type)
);

-- 索引
CREATE INDEX idx_income_stmt_report_date ON fin_income_stmt (report_date DESC, instrument_id);
```

**字段来源**:
| 字段 | Tushare | Baostock |
|------|---------|----------|
| instrument_id | ts_code | code |
| announcement_date | ann_date | pubDate |
| report_date | end_date | statDate |
| revenue | revenue | MBRevenue |
| operating_profit | operating_profit | operatingProfit |
| total_profit | total_profit | profitTotal |
| net_profit | n_income | netProfit |
| basic_eps | basic_eps | epsTTM |

---

### 2. fin_balance_sheet (资产负债表)

```sql
CREATE TABLE fin_balance_sheet (
    -- 基础信息
    instrument_id      VARCHAR(20) NOT NULL,
    announcement_date  DATE NOT NULL,
    report_date        DATE NOT NULL,
    report_type        SMALLINT DEFAULT 1,
    
    -- 实际能获取的字段
    total_assets           DECIMAL(20, 2),         -- 资产总计
    total_liabilities      DECIMAL(20, 2),         -- 负债合计
    total_equity_parent    DECIMAL(20, 2),         -- 股东权益 (不含少数)
    total_equity           DECIMAL(20, 2),         -- 股东权益 (含少数)
    monetary_capital       DECIMAL(20, 2),         -- 货币资金
    accounts_receivable    DECIMAL(20, 2),         -- 应收账款
    inventories            DECIMAL(20, 2),         -- 存货
    total_current_assets   DECIMAL(20, 2),         -- 流动资产合计
    total_current_liab     DECIMAL(20, 2),         -- 流动负债合计
    long_term_borrowing    DECIMAL(20, 2),         -- 长期借款
    short_term_borrowing   DECIMAL(20, 2),         -- 短期借款
    
    -- 审计字段
    data_source            VARCHAR(20) DEFAULT 'tushare',
    created_at             TIMESTAMP DEFAULT NOW(),
    
    PRIMARY KEY (instrument_id, report_date, report_type)
);

-- 索引
CREATE INDEX idx_balance_sheet_report_date ON fin_balance_sheet (report_date DESC, instrument_id);
```

**字段来源**:
| 字段 | Tushare | Baostock |
|------|---------|----------|
| total_assets | total_assets | totalAssets |
| total_liabilities | total_liab | totalLiability |
| total_equity_parent | total_hldr_eqy_exc_min_int | totalEquity |
| monetary_capital | money_cap | - |
| accounts_receivable | accounts_receiv | - |
| inventories | inventories | - |

---

### 3. fin_cash_flow_stmt (现金流量表)

```sql
CREATE TABLE fin_cash_flow_stmt (
    -- 基础信息
    instrument_id      VARCHAR(20) NOT NULL,
    announcement_date  DATE NOT NULL,
    report_date        DATE NOT NULL,
    report_type        SMALLINT DEFAULT 1,
    
    -- 实际能获取的字段 (Baostock)
    cash_from_sales        DECIMAL(20, 2),         -- 销售商品提供劳务收到的现金
    other_operating_cash_in DECIMAL(20, 2),        -- 收到的税费返还
    subtotal_operating_cash_in DECIMAL(20, 2),     -- 经营活动现金流入小计
    cash_for_goods         DECIMAL(20, 2),         -- 购买商品接受劳务支付的现金
    cash_for_employees     DECIMAL(20, 2),         -- 支付给职工以及为职工支付的现金
    cash_for_taxes         DECIMAL(20, 2),         -- 支付的各项税费
    subtotal_operating_cash_out DECIMAL(20, 2),    -- 经营活动现金流出小计
    net_cash_from_operating DECIMAL(20, 2),        -- 经营活动现金流净额
    subtotal_investing_cash_in DECIMAL(20, 2),     -- 投资活动现金流入小计
    subtotal_investing_cash_out DECIMAL(20, 2),    -- 投资活动现金流出小计
    net_cash_from_investing DECIMAL(20, 2),        -- 投资活动现金流净额
    subtotal_financing_cash_in DECIMAL(20, 2),     -- 筹资活动现金流入小计
    subtotal_financing_cash_out DECIMAL(20, 2),    -- 筹资活动现金流出小计
    net_cash_from_financing DECIMAL(20, 2),        -- 筹资活动现金流净额
    net_cash_increase      DECIMAL(20, 2),         -- 现金及现金等价物净增加额
    cash_beginning         DECIMAL(20, 2),         -- 期初现金及现金等价物余额
    cash_ending            DECIMAL(20, 2),         -- 期末现金及现金等价物余额
    
    -- 审计字段
    data_source            VARCHAR(20) DEFAULT 'baostock',
    created_at             TIMESTAMP DEFAULT NOW(),
    
    PRIMARY KEY (instrument_id, report_date, report_type)
);

-- 索引
CREATE INDEX idx_cash_flow_report_date ON fin_cash_flow_stmt (report_date DESC, instrument_id);
```

**字段来源**:
| 字段 | Tushare | Baostock |
|------|---------|----------|
| net_cash_from_operating | n_cashflow_act | operateCashFlow |
| cash_from_sales | c_fr_sale_sg | saleGoodsServiceCash |
| cash_for_goods | c_paid_goods_s | buyGoodsServiceCash |
| cash_for_employees | c_paid_to_for_empl | employeeCash |
| cash_for_taxes | c_paid_for_taxes | taxCash |
| net_cash_increase | n_incr_cash_cash_equ | cashEquivalentsIncrease |
| cash_beginning | c_cash_equ_beg_period | beginCash |
| cash_ending | c_cash_equ_end_period | endCash |

---

### 4. fin_indicator (财务指标表)

```sql
CREATE TABLE fin_indicator (
    -- 基础信息
    instrument_id      VARCHAR(20) NOT NULL,
    announcement_date  DATE NOT NULL,
    report_date        DATE NOT NULL,
    
    -- 实际能获取的字段
    -- 盈利能力
    roe                  DECIMAL(10, 4),             -- 净资产收益率%
    roe_avg              DECIMAL(10, 4),             -- 净资产收益率 (平均)%
    netprofit_margin     DECIMAL(10, 4),             -- 销售净利率%
    grossprofit_margin   DECIMAL(10, 4),             -- 销售毛利率%
    
    -- 成长能力
    netprofit_yoy        DECIMAL(10, 4),             -- 净利润同比增长率%
    revenue_yoy          DECIMAL(10, 4),             -- 营业收入同比增长率%
    eps_yoy              DECIMAL(10, 4),             -- 每股收益同比增长率%
    equity_yoy           DECIMAL(10, 4),             -- 净资产同比增长率%
    assets_yoy           DECIMAL(10, 4),             -- 总资产同比增长率%
    
    -- 营运能力
    asset_turnover       DECIMAL(10, 4),             -- 总资产周转率
    inventory_turnover   DECIMAL(10, 4),             -- 存货周转率
    receivable_turnover  DECIMAL(10, 4),             -- 应收账款周转率
    inventory_turn_days  DECIMAL(10, 2),             -- 存货周转天数
    receivable_turn_days DECIMAL(10, 2),             -- 应收账款周转天数
    
    -- 偿债能力
    current_ratio        DECIMAL(10, 4),             -- 流动比率
    quick_ratio          DECIMAL(10, 4),             -- 速动比率
    cash_ratio           DECIMAL(10, 4),             -- 现金比率
    debt_to_assets       DECIMAL(10, 4),             -- 资产负债率%
    equity_multiplier    DECIMAL(10, 4),             -- 权益乘数
    
    -- 杜邦分析
    roa                  DECIMAL(10, 4),             -- 总资产收益率%
    net_profit_margin_dupont DECIMAL(10, 4),        -- 销售净利率 (杜邦)%
    
    -- 审计字段
    data_source          VARCHAR(20) DEFAULT 'tushare',
    created_at           TIMESTAMP DEFAULT NOW(),
    
    PRIMARY KEY (instrument_id, report_date)
);

-- 索引
CREATE INDEX idx_indicator_report_date ON fin_indicator (report_date DESC, instrument_id);
CREATE INDEX idx_indicator_roe ON fin_indicator (report_date DESC, roe DESC);
```

**字段来源**:
| 字段 | Tushare | Baostock |
|------|---------|----------|
| roe | roe | roe |
| roe_avg | roe_waa | roeAvg |
| netprofit_margin | netprofit_margin | npMargin |
| grossprofit_margin | grossprofit_margin | gpMargin |
| netprofit_yoy | netprofit_yoy | YOYNI |
| revenue_yoy | tr_yoy | - |
| eps_yoy | basic_eps_yoy | YOYEPSBasic |
| equity_yoy | equity_yoy | YOYEquity |
| assets_yoy | assets_yoy | YOYAsset |
| asset_turnover | assets_turn | AssetTurnRatio |
| current_ratio | current_ratio | currentRatio |
| quick_ratio | quick_ratio | quickRatio |
| debt_to_assets | debt_to_assets | liabilityToAsset |
| equity_multiplier | assets_to_eqt | assetToEquity |
| roa | roa | roa |

---

### 5. fin_express (业绩快报)

```sql
CREATE TABLE fin_express (
    instrument_id      VARCHAR(20) NOT NULL,
    announcement_date  DATE NOT NULL,
    report_date        DATE NOT NULL,
    
    revenue              DECIMAL(20, 2),             -- 营业收入
    operating_profit     DECIMAL(20, 2),             -- 营业利润
    total_profit         DECIMAL(20, 2),             -- 利润总额
    net_profit           DECIMAL(20, 2),             -- 净利润
    total_assets         DECIMAL(20, 2),             -- 总资产
    total_liability      DECIMAL(20, 2),             -- 总负债
    total_equity         DECIMAL(20, 2),             -- 股东权益
    eps                  DECIMAL(15, 4),             -- 每股收益
    roe                  DECIMAL(10, 4),             -- 净资产收益率%
    revenue_yoy          DECIMAL(10, 4),             -- 营收同比增长率%
    net_profit_yoy       DECIMAL(10, 4),             -- 净利润同比增长率%
    
    data_source          VARCHAR(20) DEFAULT 'tushare',
    created_at           TIMESTAMP DEFAULT NOW(),
    
    PRIMARY KEY (instrument_id, report_date)
);

CREATE INDEX idx_express_report_date ON fin_express (report_date DESC, instrument_id);
```

---

### 6. fin_forecast (业绩预告)

```sql
CREATE TABLE fin_forecast (
    instrument_id      VARCHAR(20) NOT NULL,
    announcement_date  DATE NOT NULL,
    report_date        DATE NOT NULL,
    forecast_type      VARCHAR(20),                -- 预告类型
    profit_change_min  DECIMAL(10, 2),             -- 净利润变动幅度下限%
    profit_change_max  DECIMAL(10, 2),             -- 净利润变动幅度上限%
    net_profit_min     DECIMAL(20, 2),             -- 净利润下限
    net_profit_max     DECIMAL(20, 2),             -- 净利润上限
    last_year_net_profit DECIMAL(20, 2),           -- 上年同期净利润
    
    data_source          VARCHAR(20) DEFAULT 'tushare',
    created_at           TIMESTAMP DEFAULT NOW(),
    
    PRIMARY KEY (instrument_id, report_date, announcement_date)
);

CREATE INDEX idx_forecast_report_date ON fin_forecast (report_date DESC, instrument_id);
```

---

## 📊 衍生指标通过视图实现

### 1. 利润增长视图

```sql
CREATE VIEW v_income_growth AS
SELECT 
    instrument_id,
    report_date,
    revenue,
    net_profit,
    -- 同比增长率 (通过计算获得)
    LAG(revenue) OVER (PARTITION BY instrument_id ORDER BY report_date) AS revenue_last_year,
    LAG(net_profit) OVER (PARTITION BY instrument_id ORDER BY report_date) AS net_profit_last_year
FROM fin_income_stmt;
```

### 2. 资产负债率视图

```sql
CREATE VIEW v_balance_ratio AS
SELECT 
    instrument_id,
    report_date,
    total_assets,
    total_liabilities,
    -- 计算资产负债率
    total_liabilities / NULLIF(total_assets, 0) * 100 AS debt_to_assets,
    -- 计算流动比率
    total_current_assets / NULLIF(total_current_liab, 0) AS current_ratio
FROM fin_balance_sheet;
```

### 3. ROE 杜邦分析视图

```sql
CREATE VIEW v_roe_dupont AS
SELECT 
    i.instrument_id,
    i.report_date,
    i.net_profit,
    i.revenue,
    b.total_assets,
    b.total_equity_parent,
    -- 杜邦分析三因子
    (i.net_profit / NULLIF(i.revenue, 0)) * 100 AS net_profit_margin,  -- 销售净利率
    (i.revenue / NULLIF(b.total_assets, 0)) AS asset_turnover,         -- 总资产周转率
    (b.total_assets / NULLIF(b.total_equity_parent, 0)) AS equity_multiplier,  -- 权益乘数
    -- ROE
    (i.net_profit / NULLIF(b.total_equity_parent, 0)) * 100 AS roe     -- 净资产收益率
FROM fin_income_stmt i
JOIN fin_balance_sheet b ON i.instrument_id = b.instrument_id AND i.report_date = b.report_date;
```

---

## 📋 字段数量统计

| 表名 | 核心字段数 | Tushare 支持 | Baostock 支持 |
|------|-----------|-------------|--------------|
| fin_income_stmt | 8 | ✅ | ✅ |
| fin_balance_sheet | 11 | ✅ | ⚠️ 部分 |
| fin_cash_flow_stmt | 17 | ⚠️ 部分 | ✅ |
| fin_indicator | 18 | ✅ | ✅ |
| fin_express | 11 | ✅ | ✅ |
| fin_forecast | 7 | ✅ | ✅ |

**说明**:
- ✅ 表示数据源完整支持
- ⚠️ 表示数据源部分支持

---

## 💡 使用建议

### 1. 数据采集

```python
# Baostock 采集示例
import baostock as bs

# 登录
bs.login()

# 获取盈利能力数据
rs = bs.query_profit_data(code="sh.600000", year=2023, quarter=4)
profit_list = []
while rs.next():
    profit_list.append(rs.get_row_data())

# 获取成长能力数据
rs = bs.query_growth_data(code="sh.600000", year=2023, quarter=4)

# 获取营运能力数据
rs = bs.query_operation_data(code="sh.600000", year=2023, quarter=4)

# 获取偿债能力数据
rs = bs.query_balance_data(code="sh.600000", year=2023, quarter=4)

# 获取现金流量数据
rs = bs.query_cash_flow_data(code="sh.600000", year=2023, quarter=4)

# 获取杜邦分析数据
rs = bs.query_dupont_data(code="sh.600000", year=2023, quarter=4)

# 获取业绩快报
rs = bs.query_performance_express_report(code="sh.600000", start_date="2023-01-01", end_date="2023-12-31")

# 登出
bs.logout()
```

### 2. 衍生指标计算

```python
# 不要直接存储衍生指标，通过视图或应用层计算
# 例如：同比增长率、ROE 杜邦分析等

# 应用层计算示例
def calculate_yoy(current, last_year):
    """计算同比增长率"""
    if last_year == 0 or last_year is None:
        return None
    return (current - last_year) / abs(last_year) * 100
```

---

**文档版本**: v3.0 (务实版)  
**更新日期**: 2026-03-24  
**适用数据源**: Tushare Pro (基础免费) + Baostock (全量)
