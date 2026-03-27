# 量化财务数据库表结构设计 (标准版)

**数据源**: Tushare Pro (基础免费) + Baostock (全量)  
**命名标准**: 参考 CAS 企业会计准则 + IFRS 国际财务报告准则  
**设计原则**: 官方标准命名、垂直分表、量化导向

---

## 📋 表结构总览

| 表名 | 用途 | 更新频率 | 数据源 |
|------|------|----------|--------|
| fin_income_stmt | 利润表 | 季度 | TS + BS |
| fin_balance_sheet | 资产负债表 | 季度 | TS + BS |
| fin_cash_flow_stmt | 现金流量表 | 季度 | TS + BS |
| fin_indicator | 财务指标 | 季度 | TS + BS |
| fin_forecast | 业绩预告 | 不定期 | TS + BS |
| fin_express | 业绩快报 | 不定期 | TS + BS |

---

## 1. fin_income_stmt (利润表)

```sql
CREATE TABLE fin_income_stmt (
    -- 基础信息
    instrument_id      VARCHAR(20) NOT NULL,       -- 证券代码：600000.SH
    announcement_date  DATE NOT NULL,              -- 公告日期
    report_date        DATE NOT NULL,              -- 报告期末日期
    report_type        SMALLINT DEFAULT 1,         -- 报表类型：1 合并/2 母公司
    fiscal_period      SMALLINT DEFAULT 4,         -- 会计期间：1-4 季度
    
    -- 营业总收入
    total_operating_revenue    DECIMAL(20, 2),     -- 营业总收入
    operating_revenue          DECIMAL(20, 2),     -- 营业收入
    interest_income            DECIMAL(20, 2),     -- 利息收入
    premium_income             DECIMAL(20, 2),     -- 已赚保费
    fee_commission_income      DECIMAL(20, 2),     -- 手续费及佣金收入
    
    -- 营业总成本
    total_operating_cost       DECIMAL(20, 2),     -- 营业总成本
    operating_cost             DECIMAL(20, 2),     -- 营业成本
    interest_expense           DECIMAL(20, 2),     -- 利息支出
    fee_commission_expense     DECIMAL(20, 2),     -- 手续费及佣金支出
    tax_surcharge              DECIMAL(20, 2),     -- 税金及附加
    selling_expense            DECIMAL(20, 2),     -- 销售费用
    administrative_expense     DECIMAL(20, 2),     -- 管理费用
    r_and_d_expense            DECIMAL(20, 2),     -- 研发费用
    financial_expense          DECIMAL(20, 2),     -- 财务费用
    asset_impairment_loss      DECIMAL(20, 2),     -- 资产减值损失
    credit_impairment_loss     DECIMAL(20, 2),     -- 信用减值损失
    
    -- 其他收益
    fair_value_change_income   DECIMAL(20, 2),     -- 公允价值变动收益
    investment_income          DECIMAL(20, 2),     -- 投资收益
    associate_invest_income    DECIMAL(20, 2),     -- 对联营合营企业投资收益
    exchange_gain              DECIMAL(20, 2),     -- 汇兑收益
    other_income               DECIMAL(20, 2),     -- 其他收益
    asset_disposal_income      DECIMAL(20, 2),     -- 资产处置收益
    
    -- 营业利润
    operating_profit           DECIMAL(20, 2),     -- 营业利润
    non_operating_income       DECIMAL(20, 2),     -- 营业外收入
    non_operating_expense      DECIMAL(20, 2),     -- 营业外支出
    
    -- 利润总额
    total_profit               DECIMAL(20, 2),     -- 利润总额
    income_tax_expense         DECIMAL(20, 2),     -- 所得税费用
    
    -- 净利润
    net_profit                 DECIMAL(20, 2),     -- 净利润
    net_profit_continuing      DECIMAL(20, 2),     -- 持续经营净利润
    net_profit_discontinued    DECIMAL(20, 2),     -- 终止经营净利润
    net_profit_parent          DECIMAL(20, 2),     -- 归属于母公司股东的净利润
    minority_interest          DECIMAL(20, 2),     -- 少数股东损益
    
    -- 每股收益 (CAS 34 号)
    basic_eps                  DECIMAL(15, 4),     -- 基本每股收益
    diluted_eps                DECIMAL(15, 4),     -- 稀释每股收益
    
    -- 其他综合收益 (CAS 30 号)
    other_comprehensive_income DECIMAL(20, 2),     -- 其他综合收益
    total_comprehensive_income DECIMAL(20, 2),     -- 综合收益总额
    comprehensive_income_parent DECIMAL(20, 2),    -- 归属于母公司综合收益
    comprehensive_income_minority DECIMAL(20, 2),  -- 归属于少数股东综合收益
    
    -- EBIT/EBITDA
    ebit                       DECIMAL(20, 2),     -- 息税前利润
    ebitda                     DECIMAL(20, 2),     -- 息税折旧摊销前利润
    
    -- 审计字段
    data_source                VARCHAR(20) DEFAULT 'tushare',
    created_at                 TIMESTAMP DEFAULT NOW(),
    updated_at                 TIMESTAMP DEFAULT NOW(),
    
    PRIMARY KEY (instrument_id, report_date, report_type)
);

-- 索引
CREATE INDEX idx_income_stmt_report_date ON fin_income_stmt (report_date DESC, instrument_id);
CREATE INDEX idx_income_stmt_net_profit ON fin_income_stmt (report_date DESC, net_profit_parent DESC);
CREATE INDEX idx_income_stmt_eps ON fin_income_stmt (report_date DESC, basic_eps DESC);
```

### 字段映射表

| 标准字段名 | Tushare 字段 | Baostock 字段 | CAS/IFRS 参考 |
|-----------|-------------|--------------|--------------|
| instrument_id | ts_code | code | - |
| announcement_date | ann_date | pubDate | CAS 30 号 |
| report_date | end_date | statDate | CAS 30 号 |
| total_operating_revenue | total_revenue | MBRevenue | CAS 30 号 |
| operating_revenue | revenue | - | CAS 30 号 |
| operating_cost | oper_cost | - | CAS 30 号 |
| selling_expense | sell_exp | - | CAS 30 号 |
| administrative_expense | admin_exp | - | CAS 30 号 |
| financial_expense | fin_exp | - | CAS 30 号 |
| r_and_d_expense | rd_exp | - | CAS 30 号 |
| operating_profit | operate_profit | operatingProfit | CAS 30 号 |
| total_profit | total_profit | profitTotal | CAS 30 号 |
| net_profit | n_income | netProfit | CAS 30 号 |
| net_profit_parent | n_income_attr_p | - | CAS 33 号 |
| minority_interest | minority_gain | - | CAS 33 号 |
| basic_eps | basic_eps | epsTTM | CAS 34 号 |
| diluted_eps | diluted_eps | - | CAS 34 号 |

---

## 2. fin_balance_sheet (资产负债表)

```sql
CREATE TABLE fin_balance_sheet (
    -- 基础信息
    instrument_id      VARCHAR(20) NOT NULL,
    announcement_date  DATE NOT NULL,
    report_date        DATE NOT NULL,
    report_type        SMALLINT DEFAULT 1,
    fiscal_period      SMALLINT DEFAULT 4,
    
    -- 流动资产
    monetary_capital           DECIMAL(20, 2),     -- 货币资金
    trading_assets             DECIMAL(20, 2),     -- 交易性金融资产
    notes_receivable           DECIMAL(20, 2),     -- 应收票据
    accounts_receivable        DECIMAL(20, 2),     -- 应收账款
    prepayment                 DECIMAL(20, 2),     -- 预付款项
    other_receivable           DECIMAL(20, 2),     -- 其他应收款
    inventories                DECIMAL(20, 2),     -- 存货
    current_assets_noncurrent  DECIMAL(20, 2),     -- 一年内到期的非流动资产
    other_current_assets       DECIMAL(20, 2),     -- 其他流动资产
    total_current_assets       DECIMAL(20, 2),     -- 流动资产合计
    
    -- 非流动资产
    debt_investment            DECIMAL(20, 2),     -- 债权投资
    other_debt_investment      DECIMAL(20, 2),     -- 其他债权投资
    long_term_receivable       DECIMAL(20, 2),     -- 长期应收款
    long_term_equity_invest    DECIMAL(20, 2),     -- 长期股权投资
    investment_real_estate     DECIMAL(20, 2),     -- 投资性房地产
    fixed_assets               DECIMAL(20, 2),     -- 固定资产
    construction_in_progress   DECIMAL(20, 2),     -- 在建工程
    intangible_assets          DECIMAL(20, 2),     -- 无形资产
    goodwill                   DECIMAL(20, 2),     -- 商誉
    long_term_amor_expense     DECIMAL(20, 2),     -- 长期待摊费用
    deferred_tax_assets        DECIMAL(20, 2),     -- 递延所得税资产
    other_non_current_assets   DECIMAL(20, 2),     -- 其他非流动资产
    total_non_current_assets   DECIMAL(20, 2),     -- 非流动资产合计
    total_assets               DECIMAL(20, 2),     -- 资产总计
    
    -- 流动负债
    short_term_borrowing       DECIMAL(20, 2),     -- 短期借款
    notes_payable              DECIMAL(20, 2),     -- 应付票据
    accounts_payable           DECIMAL(20, 2),     -- 应付账款
    advance_receipts           DECIMAL(20, 2),     -- 合同负债/预收款项
    employee_benefits_payable  DECIMAL(20, 2),     -- 应付职工薪酬
    taxes_payable              DECIMAL(20, 2),     -- 应交税费
    other_payable              DECIMAL(20, 2),     -- 其他应付款
    current_liab_noncurrent    DECIMAL(20, 2),     -- 一年内到期的非流动负债
    other_current_liab         DECIMAL(20, 2),     -- 其他流动负债
    total_current_liab         DECIMAL(20, 2),     -- 流动负债合计
    
    -- 非流动负债
    long_term_borrowing        DECIMAL(20, 2),     -- 长期借款
    bonds_payable              DECIMAL(20, 2),     -- 应付债券
    long_term_payable          DECIMAL(20, 2),     -- 长期应付款
    estimated_liab             DECIMAL(20, 2),     -- 预计负债
    deferred_tax_liab          DECIMAL(20, 2),     -- 递延所得税负债
    other_non_current_liab     DECIMAL(20, 2),     -- 其他非流动负债
    total_non_current_liab     DECIMAL(20, 2),     -- 非流动负债合计
    total_liab                 DECIMAL(20, 2),     -- 负债合计
    
    -- 股东权益
    paid_in_capital            DECIMAL(20, 2),     -- 实收资本/股本
    capital_reserve            DECIMAL(20, 2),     -- 资本公积
    surplus_reserve            DECIMAL(20, 2),     -- 盈余公积
    undistributed_profit       DECIMAL(20, 2),     -- 未分配利润
    treasury_share             DECIMAL(20, 2),     -- 减：库存股
    other_comprehensive_income DECIMAL(20, 2),     -- 其他综合收益
    general_risk_reserve       DECIMAL(20, 2),     -- 一般风险准备
    minority_interest          DECIMAL(20, 2),     -- 少数股东权益
    total_equity_parent        DECIMAL(20, 2),     -- 归属于母公司股东权益合计
    total_equity               DECIMAL(20, 2),     -- 股东权益合计
    total_liab_and_equity      DECIMAL(20, 2),     -- 负债和股东权益总计
    
    -- 审计字段
    data_source                VARCHAR(20) DEFAULT 'tushare',
    created_at                 TIMESTAMP DEFAULT NOW(),
    updated_at                 TIMESTAMP DEFAULT NOW(),
    
    PRIMARY KEY (instrument_id, report_date, report_type)
);

-- 索引
CREATE INDEX idx_balance_sheet_report_date ON fin_balance_sheet (report_date DESC, instrument_id);
CREATE INDEX idx_balance_sheet_total_assets ON fin_balance_sheet (report_date DESC, total_assets DESC);
CREATE INDEX idx_balance_sheet_equity ON fin_balance_sheet (report_date DESC, total_equity_parent DESC);
```

### 字段映射表

| 标准字段名 | Tushare 字段 | Baostock 字段 | CAS/IFRS 参考 |
|-----------|-------------|--------------|--------------|
| instrument_id | ts_code | code | - |
| announcement_date | ann_date | pubDate | CAS 30 号 |
| report_date | end_date | statDate | CAS 30 号 |
| monetary_capital | money_cap | - | CAS 30 号 |
| accounts_receivable | accounts_receiv | - | CAS 30 号 |
| inventories | inventories | - | CAS 30 号 |
| total_current_assets | total_cur_assets | - | CAS 30 号 |
| fixed_assets | fix_assets | - | CAS 30 号 |
| total_assets | total_assets | totalAssets | CAS 30 号 |
| short_term_borrowing | st_borr | - | CAS 30 号 |
| accounts_payable | acct_payable | - | CAS 30 号 |
| total_current_liab | total_cur_liab | - | CAS 30 号 |
| long_term_borrowing | lt_borr | - | CAS 30 号 |
| total_liab | total_liab | totalLiability | CAS 30 号 |
| total_equity_parent | total_hldr_eqy_exc_min_int | totalEquity | CAS 30 号 |
| total_equity | total_hldr_eqy_inc_min_int | - | CAS 30 号 |

---

## 3. fin_cash_flow_stmt (现金流量表)

```sql
CREATE TABLE fin_cash_flow_stmt (
    -- 基础信息
    instrument_id      VARCHAR(20) NOT NULL,
    announcement_date  DATE NOT NULL,
    report_date        DATE NOT NULL,
    report_type        SMALLINT DEFAULT 1,
    fiscal_period      SMALLINT DEFAULT 4,
    
    -- 经营活动现金流 (直接法)
    cash_from_sales              DECIMAL(20, 2),   -- 销售商品提供劳务收到的现金
    cash_from_tax_refund         DECIMAL(20, 2),   -- 收到的税费返还
    other_operating_cash_in      DECIMAL(20, 2),   -- 收到其他与经营活动有关的现金
    subtotal_operating_cash_in   DECIMAL(20, 2),   -- 经营活动现金流入小计
    cash_for_goods               DECIMAL(20, 2),   -- 购买商品接受劳务支付的现金
    cash_for_employees           DECIMAL(20, 2),   -- 支付给职工以及为职工支付的现金
    cash_for_taxes               DECIMAL(20, 2),   -- 支付的各项税费
    other_operating_cash_out     DECIMAL(20, 2),   -- 支付其他与经营活动有关的现金
    subtotal_operating_cash_out  DECIMAL(20, 2),   -- 经营活动现金流出小计
    net_cash_from_operating      DECIMAL(20, 2),   -- 经营活动产生的现金流量净额
    
    -- 投资活动现金流
    cash_from_invest_recovery    DECIMAL(20, 2),   -- 收回投资收到的现金
    cash_from_invest_return      DECIMAL(20, 2),   -- 取得投资收益收到的现金
    cash_from_fa_disposal        DECIMAL(20, 2),   -- 处置固定资产等收回的现金
    cash_from_sub_disposal       DECIMAL(20, 2),   -- 处置子公司收到的现金
    other_investing_cash_in      DECIMAL(20, 2),   -- 收到其他与投资活动有关的现金
    subtotal_investing_cash_in   DECIMAL(20, 2),   -- 投资活动现金流入小计
    cash_for_fa_acq              DECIMAL(20, 2),   -- 购建固定资产等支付的现金
    cash_for_invest              DECIMAL(20, 2),   -- 投资支付的现金
    cash_for_sub_acq             DECIMAL(20, 2),   -- 取得子公司支付的现金
    other_investing_cash_out     DECIMAL(20, 2),   -- 支付其他与投资活动有关的现金
    subtotal_investing_cash_out  DECIMAL(20, 2),   -- 投资活动现金流出小计
    net_cash_from_investing      DECIMAL(20, 2),   -- 投资活动产生的现金流量净额
    
    -- 筹资活动现金流
    cash_from_borrowing          DECIMAL(20, 2),   -- 取得借款收到的现金
    cash_from_bond_issue         DECIMAL(20, 2),   -- 发行债券收到的现金
    other_financing_cash_in      DECIMAL(20, 2),   -- 收到其他与筹资活动有关的现金
    subtotal_financing_cash_in   DECIMAL(20, 2),   -- 筹资活动现金流入小计
    cash_for_debt_repayment      DECIMAL(20, 2),   -- 偿还债务支付的现金
    cash_for_dividend            DECIMAL(20, 2),   -- 分配股利利润或偿付利息支付的现金
    dividend_to_minority         DECIMAL(20, 2),   -- 子公司支付给少数股东的股利
    other_financing_cash_out     DECIMAL(20, 2),   -- 支付其他与筹资活动有关的现金
    subtotal_financing_cash_out  DECIMAL(20, 2),   -- 筹资活动现金流出小计
    net_cash_from_financing      DECIMAL(20, 2),   -- 筹资活动产生的现金流量净额
    
    -- 现金净增加
    exchange_rate_effect         DECIMAL(20, 2),   -- 汇率变动对现金的影响
    net_cash_increase            DECIMAL(20, 2),   -- 现金及现金等价物净增加额
    cash_beginning               DECIMAL(20, 2),   -- 期初现金及现金等价物余额
    cash_ending                  DECIMAL(20, 2),   -- 期末现金及现金等价物余额
    
    -- 补充资料 (间接法)
    net_profit_indirect          DECIMAL(20, 2),   -- 净利润 (间接法起点)
    depreciation_amortization    DECIMAL(20, 2),   -- 固定资产折旧油气资产折耗生产性生物资产折旧
    intangible_amortization      DECIMAL(20, 2),   -- 无形资产摊销
    long_term_amortization       DECIMAL(20, 2),   -- 长期待摊费用摊销
    asset_impairment             DECIMAL(20, 2),   -- 资产减值准备
    loss_on_fa_disposal          DECIMAL(20, 2),   -- 处置固定资产无形资产和其他长期资产的损失
    loss_on_scrapped_fa          DECIMAL(20, 2),   -- 固定资产报废损失
    fair_value_loss              DECIMAL(20, 2),   -- 公允价值变动损失
    investment_loss              DECIMAL(20, 2),   -- 投资损失
    deferred_tax_decrease        DECIMAL(20, 2),   -- 递延所得税资产减少
    deferred_tax_increase        DECIMAL(20, 2),   -- 递延所得税负债增加
    inventory_decrease           DECIMAL(20, 2),   -- 存货的减少
    operating_receivable_decrease DECIMAL(20, 2),  -- 经营性应收项目的减少
    operating_payable_increase   DECIMAL(20, 2),   -- 经营性应付项目的增加
    net_cash_operating_indirect  DECIMAL(20, 2),   -- 经营活动产生的现金流量净额 (间接法)
    
    -- 补充指标
    free_cashflow                DECIMAL(20, 2),   -- 企业自由现金流量
    
    -- 审计字段
    data_source                  VARCHAR(20) DEFAULT 'tushare',
    created_at                   TIMESTAMP DEFAULT NOW(),
    updated_at                   TIMESTAMP DEFAULT NOW(),
    
    PRIMARY KEY (instrument_id, report_date, report_type)
);

-- 索引
CREATE INDEX idx_cash_flow_report_date ON fin_cash_flow_stmt (report_date DESC, instrument_id);
CREATE INDEX idx_cash_flow_operating ON fin_cash_flow_stmt (report_date DESC, net_cash_from_operating DESC);
```

### 字段映射表

| 标准字段名 | Tushare 字段 | Baostock 字段 | CAS 31 号参考 |
|-----------|-------------|--------------|--------------|
| instrument_id | ts_code | code | - |
| announcement_date | ann_date | pubDate | CAS 31 号 |
| report_date | end_date | statDate | CAS 31 号 |
| cash_from_sales | c_fr_sale_sg | saleGoodsServiceCash | CAS 31 号 |
| cash_for_goods | c_paid_goods_s | buyGoodsServiceCash | CAS 31 号 |
| cash_for_employees | c_paid_to_for_empl | employeeCash | CAS 31 号 |
| cash_for_taxes | c_paid_for_taxes | taxCash | CAS 31 号 |
| net_cash_from_operating | n_cashflow_act | operateCashFlow | CAS 31 号 |
| cash_from_invest_recovery | c_disp_withdrwl_invest | - | CAS 31 号 |
| cash_for_fa_acq | c_pay_acq_const_fiolta | - | CAS 31 号 |
| net_cash_from_investing | n_cashflow_inv_act | investCashFlow | CAS 31 号 |
| cash_from_borrowing | c_recp_borrow | - | CAS 31 号 |
| cash_for_debt_repayment | c_prepay_amt_borr | - | CAS 31 号 |
| cash_for_dividend | c_pay_dist_dpcp_int_exp | - | CAS 31 号 |
| net_cash_from_financing | n_cash_flows_fnc_act | financeCashFlow | CAS 31 号 |
| net_cash_increase | n_incr_cash_cash_equ | cashEquivalentsIncrease | CAS 31 号 |
| cash_beginning | c_cash_equ_beg_period | beginCash | CAS 31 号 |
| cash_ending | c_cash_equ_end_period | endCash | CAS 31 号 |

---

## 4. fin_indicator (财务指标表)

```sql
CREATE TABLE fin_indicator (
    -- 基础信息
    instrument_id      VARCHAR(20) NOT NULL,
    announcement_date  DATE NOT NULL,
    report_date        DATE NOT NULL,
    fiscal_period      SMALLINT DEFAULT 4,
    
    -- 每股收益 (CAS 34 号)
    basic_eps                  DECIMAL(15, 4),     -- 基本每股收益
    diluted_eps                DECIMAL(15, 4),     -- 稀释每股收益
    basic_eps_yoy              DECIMAL(10, 4),     -- 基本每股收益同比增长率%
    
    -- 每股指标
    bps                        DECIMAL(15, 4),     -- 每股净资产
    ocfps                      DECIMAL(15, 4),     -- 每股经营活动现金流
    cfps                       DECIMAL(15, 4),     -- 每股现金流量净额
    capital_reserve_ps         DECIMAL(15, 4),     -- 每股资本公积
    undistributed_profit_ps    DECIMAL(15, 4),     -- 每股未分配利润
    
    -- 盈利能力指标
    netprofit_margin           DECIMAL(10, 4),     -- 销售净利率%
    grossprofit_margin         DECIMAL(10, 4),     -- 销售毛利率%
    expense_ratio              DECIMAL(10, 4),     -- 销售期间费用率%
    roe                        DECIMAL(10, 4),     -- 净资产收益率%
    roe_weighted               DECIMAL(10, 4),     -- 加权平均净资产收益率%
    roe_deducted               DECIMAL(10, 4),     -- 扣非后净资产收益率%
    roa                        DECIMAL(10, 4),     -- 总资产报酬率%
    roic                       DECIMAL(10, 4),     -- 投入资本回报率%
    
    -- 成长能力指标
    revenue_yoy                DECIMAL(10, 4),     -- 营业收入同比增长率%
    netprofit_yoy              DECIMAL(10, 4),     -- 净利润同比增长率%
    operating_profit_yoy       DECIMAL(10, 4),     -- 营业利润同比增长率%
    total_profit_yoy           DECIMAL(10, 4),     -- 利润总额同比增长率%
    ocf_yoy                    DECIMAL(10, 4),     -- 经营现金流同比增长率%
    equity_yoy                 DECIMAL(10, 4),     -- 净资产同比增长率%
    assets_yoy                 DECIMAL(10, 4),     -- 总资产同比增长率%
    
    -- 营运能力指标
    asset_turnover             DECIMAL(10, 4),     -- 总资产周转率
    inventory_turnover         DECIMAL(10, 4),     -- 存货周转率
    receivable_turnover        DECIMAL(10, 4),     -- 应收账款周转率
    inventory_turn_days        DECIMAL(10, 2),     -- 存货周转天数
    receivable_turn_days       DECIMAL(10, 2),     -- 应收账款周转天数
    
    -- 偿债能力指标
    current_ratio              DECIMAL(10, 4),     -- 流动比率
    quick_ratio                DECIMAL(10, 4),     -- 速动比率
    cash_ratio                 DECIMAL(10, 4),     -- 现金比率
    debt_to_assets             DECIMAL(10, 4),     -- 资产负债率%
    debt_to_equity             DECIMAL(10, 4),     -- 产权比率
    equity_multiplier          DECIMAL(10, 4),     -- 权益乘数
    interest_coverage          DECIMAL(10, 4),     -- 利息保障倍数
    
    -- 现金流指标
    ocf_to_revenue             DECIMAL(10, 4),     -- 经营现金流/营业收入%
    ocf_to_operating_profit    DECIMAL(10, 4),     -- 经营现金流/营业利润%
    
    -- 杜邦分析 (CAS 30 号)
    roe_dupont                 DECIMAL(10, 4),     -- 净资产收益率 (杜邦)
    netprofit_margin_dupont    DECIMAL(10, 4),     -- 销售净利率 (杜邦)
    asset_turnover_dupont      DECIMAL(10, 4),     -- 总资产周转率 (杜邦)
    equity_multiplier_dupont   DECIMAL(10, 4),     -- 权益乘数 (杜邦)
    
    -- 单季度指标
    q_revenue                  DECIMAL(20, 2),     -- 单季度营业收入
    q_net_profit               DECIMAL(20, 2),     -- 单季度净利润
    q_eps                      DECIMAL(15, 4),     -- 单季度每股收益
    q_roe                      DECIMAL(10, 4),     -- 单季度净资产收益率%
    q_revenue_yoy              DECIMAL(10, 4),     -- 单季度营收同比增长率%
    q_net_profit_yoy           DECIMAL(10, 4),     -- 单季度净利润同比增长率%
    q_revenue_qoq              DECIMAL(10, 4),     -- 单季度营收环比增长率%
    q_net_profit_qoq           DECIMAL(10, 4),     -- 单季度净利润环比增长率%
    
    -- 审计字段
    data_source                VARCHAR(20) DEFAULT 'tushare',
    created_at                 TIMESTAMP DEFAULT NOW(),
    updated_at                 TIMESTAMP DEFAULT NOW(),
    
    PRIMARY KEY (instrument_id, report_date)
);

-- 索引
CREATE INDEX idx_indicator_report_date ON fin_indicator (report_date DESC, instrument_id);
CREATE INDEX idx_indicator_roe ON fin_indicator (report_date DESC, roe DESC);
CREATE INDEX idx_indicator_netprofit_margin ON fin_indicator (report_date DESC, netprofit_margin DESC);
```

### 字段映射表

| 标准字段名 | Tushare 字段 | Baostock 字段 | 说明 |
|-----------|-------------|--------------|------|
| instrument_id | ts_code | code | 证券代码 |
| basic_eps | eps | epsTTM | 基本每股收益 |
| diluted_eps | dt_eps | - | 稀释每股收益 |
| bps | bps | - | 每股净资产 |
| ocfps | ocfps | - | 每股经营现金流 |
| netprofit_margin | netprofit_margin | npMargin | 销售净利率 |
| grossprofit_margin | grossprofit_margin | gpMargin | 销售毛利率 |
| roe | roe | roe | 净资产收益率 |
| roe_weighted | roe_waa | roeAvg | 加权平均 ROE |
| current_ratio | current_ratio | currentRatio | 流动比率 |
| quick_ratio | quick_ratio | quickRatio | 速动比率 |
| debt_to_assets | debt_to_assets | liabilityToAsset | 资产负债率 |
| asset_turnover | assets_turn | AssetTurnRatio | 总资产周转率 |
| revenue_yoy | tr_yoy | - | 营收同比增长率 |
| netprofit_yoy | netprofit_yoy | YOYNI | 净利润同比增长率 |

---

## 5. fin_forecast (业绩预告)

```sql
CREATE TABLE fin_forecast (
    instrument_id      VARCHAR(20) NOT NULL,
    announcement_date  DATE NOT NULL,
    report_date        DATE NOT NULL,
    forecast_type      VARCHAR(20),                -- 预告类型：预增/预减/扭亏/续盈/略增/略减/首亏/续亏
    profit_change_min  DECIMAL(10, 2),             -- 净利润变动幅度下限%
    profit_change_max  DECIMAL(10, 2),             -- 净利润变动幅度上限%
    net_profit_min     DECIMAL(20, 2),             -- 净利润下限 (元)
    net_profit_max     DECIMAL(20, 2),             -- 净利润上限 (元)
    last_year_net_profit DECIMAL(20, 2),           -- 上年同期净利润
    first_announcement_date DATE,                  -- 首次公告日
    summary            TEXT,                       -- 业绩预告摘要
    change_reason      TEXT,                       -- 业绩变动原因
    
    data_source        VARCHAR(20) DEFAULT 'tushare',
    created_at         TIMESTAMP DEFAULT NOW(),
    
    PRIMARY KEY (instrument_id, report_date, announcement_date)
);

CREATE INDEX idx_forecast_report_date ON fin_forecast (report_date DESC, instrument_id);
CREATE INDEX idx_forecast_ann_date ON fin_forecast (announcement_date DESC, instrument_id);
CREATE INDEX idx_forecast_type ON fin_forecast (report_date, forecast_type);
```

### 字段映射表

| 标准字段名 | Tushare 字段 | Baostock 字段 | 说明 |
|-----------|-------------|--------------|------|
| instrument_id | ts_code | code | 证券代码 |
| announcement_date | ann_date | pubDate | 公告日期 |
| report_date | end_date | statDate | 报告期 |
| forecast_type | type | type | 预告类型 |
| profit_change_min | p_change_min | - | 变动幅度下限 |
| profit_change_max | p_change_max | - | 变动幅度上限 |
| net_profit_min | net_profit_min | preValMin | 净利润下限 |
| net_profit_max | net_profit_max | preValMax | 净利润上限 |
| last_year_net_profit | last_parent_net | - | 上年同期净利润 |

---

## 6. fin_express (业绩快报)

```sql
CREATE TABLE fin_express (
    instrument_id      VARCHAR(20) NOT NULL,
    announcement_date  DATE NOT NULL,
    report_date        DATE NOT NULL,
    
    -- 主要财务数据
    revenue              DECIMAL(20, 2),             -- 营业收入
    operating_profit     DECIMAL(20, 2),             -- 营业利润
    total_profit         DECIMAL(20, 2),             -- 利润总额
    net_profit           DECIMAL(20, 2),             -- 净利润
    net_profit_parent    DECIMAL(20, 2),             -- 归属于母公司股东的净利润
    
    -- 资产负债数据
    total_assets         DECIMAL(20, 2),             -- 总资产
    total_liability      DECIMAL(20, 2),             -- 总负债
    total_equity_parent  DECIMAL(20, 2),             -- 股东权益 (不含少数)
    
    -- 每股指标
    diluted_eps          DECIMAL(15, 4),             -- 每股收益 (摊薄)
    bps                  DECIMAL(15, 4),             -- 每股净资产
    diluted_roe          DECIMAL(10, 4),             -- 净资产收益率 (摊薄)%
    
    -- 同比增长率
    revenue_yoy          DECIMAL(10, 4),             -- 营收同比增长率%
    operating_profit_yoy DECIMAL(10, 4),             -- 营业利润同比增长率%
    total_profit_yoy     DECIMAL(10, 4),             -- 利润总额同比增长率%
    net_profit_yoy       DECIMAL(10, 4),             -- 净利润同比增长率%
    eps_yoy              DECIMAL(10, 4),             -- 每股收益同比增长率%
    roe_yoy              DECIMAL(10, 4),             -- 净资产收益率同比增减%
    
    -- 比年初增长率
    total_assets_growth  DECIMAL(10, 4),             -- 总资产比年初增长率%
    equity_growth        DECIMAL(10, 4),             -- 股东权益比年初增长率%
    bps_growth           DECIMAL(10, 4),             -- 每股净资产比年初增长率%
    
    -- 去年同期数据
    revenue_last_year    DECIMAL(20, 2),             -- 去年同期营业收入
    operating_profit_last_year DECIMAL(20, 2),      -- 去年同期营业利润
    total_profit_last_year DECIMAL(20, 2),          -- 去年同期利润总额
    net_profit_last_year DECIMAL(20, 2),            -- 去年同期净利润
    eps_last_year        DECIMAL(15, 4),             -- 去年同期每股收益
    
    -- 其他
    perf_summary         TEXT,                       -- 业绩简要说明
    is_audit             SMALLINT,                   -- 是否审计：1 是/0 否
    remark               TEXT,                       -- 备注
    
    data_source          VARCHAR(20) DEFAULT 'tushare',
    created_at           TIMESTAMP DEFAULT NOW(),
    
    PRIMARY KEY (instrument_id, report_date)
);

CREATE INDEX idx_express_report_date ON fin_express (report_date DESC, instrument_id);
CREATE INDEX idx_express_ann_date ON fin_express (announcement_date DESC, instrument_id);
```

### 字段映射表

| 标准字段名 | Tushare 字段 | Baostock 字段 | 说明 |
|-----------|-------------|--------------|------|
| instrument_id | ts_code | code | 证券代码 |
| announcement_date | ann_date | pubDate | 公告日期 |
| report_date | end_date | statDate | 报告期 |
| revenue | revenue | revenue | 营业收入 |
| operating_profit | operate_profit | operatingProfit | 营业利润 |
| total_profit | total_profit | profitTotal | 利润总额 |
| net_profit | n_income | netProfit | 净利润 |
| total_assets | total_assets | totalAssets | 总资产 |
| total_liability | - | totalLiability | 总负债 |
| diluted_eps | diluted_eps | eps | 每股收益 |
| revenue_yoy | yoy_sales | yoyRevenue | 营收同比增长率 |
| net_profit_yoy | yoy_dedu_np | yoyNetProfit | 净利润同比增长率 |

---

## 📊 使用示例

### 1. 查询最新财务指标

```sql
-- 查询最新一期 ROE 前 100 的股票
SELECT instrument_id, roe, netprofit_margin, debt_to_assets
FROM fin_indicator
WHERE report_date = (SELECT MAX(report_date) FROM fin_indicator)
ORDER BY roe DESC
LIMIT 100;
```

### 2. 查询利润增长

```sql
-- 查询净利润同比增长率前 50 的股票
SELECT instrument_id, net_profit_parent, netprofit_yoy
FROM fin_income_stmt
WHERE report_date = '2024-03-31'
  AND netprofit_yoy > 0
ORDER BY netprofit_yoy DESC
LIMIT 50;
```

### 3. 查询现金流

```sql
-- 查询经营现金流净额为正的股票
SELECT instrument_id, net_cash_from_operating, ocf_to_revenue
FROM fin_cash_flow_stmt
WHERE report_date = '2024-03-31'
  AND net_cash_from_operating > 0
ORDER BY net_cash_from_operating DESC;
```

---

**文档版本**: v2.0 (标准版)  
**更新日期**: 2026-03-24  
**命名标准**: CAS 企业会计准则 + IFRS 国际财务报告准则  
**适用数据源**: Tushare Pro (基础免费) + Baostock (全量)
