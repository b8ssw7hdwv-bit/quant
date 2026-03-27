# 量化财务数据库表结构设计

**数据源**: Tushare Pro (基础免费) + Baostock (全量)  
**设计原则**: 官方命名、垂直分表、量化导向  
**字段映射**: 详细标注两个数据源的字段对应关系

---

## 📋 表结构总览

| 表名 | 用途 | 更新频率 | 数据源 |
|------|------|----------|--------|
| fina_profit | 利润表 | 季度 | TS + BS |
| fina_balance | 资产负债表 | 季度 | TS + BS |
| fina_cashflow | 现金流量表 | 季度 | TS + BS |
| fina_indicator | 财务指标 | 季度 | TS + BS |
| fina_forecast | 业绩预告 | 不定期 | TS + BS |
| fina_express | 业绩快报 | 不定期 | TS + BS |
| fina_audit | 审计意见 | 年度 | TS |
| fina_mainbz | 主营业务构成 | 季度 | TS |

---

## 1. fina_profit (利润表)

```sql
CREATE TABLE fina_profit (
    -- 基础信息
    ts_code              VARCHAR(20) NOT NULL,       -- 股票代码
    ann_date             DATE NOT NULL,              -- 公告日期
    f_ann_date           DATE,                       -- 实际公告日期
    end_date             DATE NOT NULL,              -- 报告期
    report_type          SMALLINT DEFAULT 1,         -- 报告类型：1 合并/2 单季/3 调整
    comp_type            SMALLINT DEFAULT 1,         -- 公司类型：1 工商业/2 银行/3 保险/4 证券
    end_type             VARCHAR(10),                -- 报告期类型
    
    -- 每股收益
    basic_eps            DECIMAL(15, 4),             -- 基本每股收益
    diluted_eps          DECIMAL(15, 4),             -- 稀释每股收益
    
    -- 收入字段
    total_revenue        DECIMAL(20, 2),             -- 营业总收入
    revenue              DECIMAL(20, 2),             -- 营业收入
    interest_income      DECIMAL(20, 2),             -- 利息收入
    premium_income       DECIMAL(20, 2),             -- 已赚保费
    commission_income    DECIMAL(20, 2),             -- 手续费及佣金收入
    net_commission_income DECIMAL(20, 2),            -- 手续费及佣金净收入
    other_business_income DECIMAL(20, 2),            -- 其他业务净收益
    insurance_premium    DECIMAL(20, 2),             -- 保险业务收入
    
    -- 投资收益
    fair_value_change_gain DECIMAL(20, 2),           -- 公允价值变动净收益
    investment_income    DECIMAL(20, 2),             -- 投资净收益
    associate_invest_income DECIMAL(20, 2),          -- 对联营企业和合营企业的投资收益
    forex_gain           DECIMAL(20, 2),             -- 汇兑净收益
    
    -- 成本费用
    total_operating_cost DECIMAL(20, 2),             -- 营业总成本
    operating_cost       DECIMAL(20, 2),             -- 营业成本
    interest_expense     DECIMAL(20, 2),             -- 利息支出
    commission_expense   DECIMAL(20, 2),             -- 手续费及佣金支出
    business_tax_surcharge DECIMAL(20, 2),           -- 营业税金及附加
    selling_expense      DECIMAL(20, 2),             -- 销售费用
    administrative_expense DECIMAL(20, 2),           -- 管理费用
    financial_expense    DECIMAL(20, 2),             -- 财务费用
    asset_impairment_loss DECIMAL(20, 2),            -- 资产减值损失
    credit_impairment_loss DECIMAL(20, 2),           -- 信用减值损失
    research_expense     DECIMAL(20, 2),             -- 研发费用
    other_business_cost  DECIMAL(20, 2),             -- 其他业务成本
    
    -- 利润字段
    operating_profit     DECIMAL(20, 2),             -- 营业利润
    non_operating_income DECIMAL(20, 2),             -- 营业外收入
    non_operating_expense DECIMAL(20, 2),            -- 营业外支出
    total_profit         DECIMAL(20, 2),             -- 利润总额
    income_tax           DECIMAL(20, 2),             -- 所得税费用
    net_profit           DECIMAL(20, 2),             -- 净利润 (含少数股东损益)
    net_profit_parent    DECIMAL(20, 2),             -- 净利润 (不含少数股东损益)
    minority_profit      DECIMAL(20, 2),             -- 少数股东损益
    
    -- 综合收益
    other_comprehensive_income DECIMAL(20, 2),       -- 其他综合收益
    total_comprehensive_income DECIMAL(20, 2),       -- 综合收益总额
    comprehensive_income_parent DECIMAL(20, 2),      -- 归属于母公司的综合收益总额
    comprehensive_income_minority DECIMAL(20, 2),    -- 归属于少数股东的综合收益总额
    
    -- 息税前利润
    ebit                 DECIMAL(20, 2),             -- 息税前利润
    ebitda               DECIMAL(20, 2),             -- 息税折旧摊销前利润
    
    -- 审计字段
    data_source          VARCHAR(20) DEFAULT 'tushare',
    created_at           TIMESTAMP DEFAULT NOW(),
    updated_at           TIMESTAMP DEFAULT NOW(),
    
    PRIMARY KEY (ts_code, end_date, report_type)
);

-- 索引
CREATE INDEX idx_fina_profit_end_date ON fina_profit (end_date DESC, ts_code);
CREATE INDEX idx_fina_profit_ann_date ON fina_profit (ann_date DESC, ts_code);
CREATE INDEX idx_fina_profit_net_profit ON fina_profit (end_date DESC, net_profit DESC);
```

### 字段映射表

| 官方字段名 | Tushare 字段 | Baostock 字段 | 说明 |
|-----------|-------------|--------------|------|
| ts_code | ts_code | code | 股票代码 |
| ann_date | ann_date | pubDate | 公告日期 |
| end_date | end_date | reportDate | 报告期 |
| basic_eps | basic_eps | basicEPS | 基本每股收益 |
| diluted_eps | diluted_eps | dilutedEPS | 稀释每股收益 |
| total_revenue | total_revenue | totalRevenue | 营业总收入 |
| revenue | revenue | operatingRevenue | 营业收入 |
| operating_cost | oper_cost | operatingCost | 营业成本 |
| selling_expense | sell_exp | sellingExpense | 销售费用 |
| administrative_expense | admin_exp | administrativeExpense | 管理费用 |
| financial_expense | fin_exp | financialExpense | 财务费用 |
| operating_profit | operate_profit | operatingProfit | 营业利润 |
| total_profit | total_profit | totalProfit | 利润总额 |
| net_profit | n_income | netProfit | 净利润 |
| net_profit_parent | n_income_attr_p | netProfitParent | 归母净利润 |
| minority_profit | minority_gain | minorityProfit | 少数股东损益 |
| research_expense | rd_exp | researchExpense | 研发费用 |

---

## 2. fina_balance (资产负债表)

```sql
CREATE TABLE fina_balance (
    -- 基础信息
    ts_code              VARCHAR(20) NOT NULL,
    ann_date             DATE NOT NULL,
    f_ann_date           DATE,
    end_date             DATE NOT NULL,
    report_type          SMALLINT DEFAULT 1,
    comp_type            SMALLINT DEFAULT 1,
    end_type             VARCHAR(10),
    
    -- 股本权益
    total_share          DECIMAL(20, 2),             -- 期末总股本
    capital_reserve      DECIMAL(20, 2),             -- 资本公积金
    surplus_reserve      DECIMAL(20, 2),             -- 盈余公积金
    undistributed_profit DECIMAL(20, 2),             -- 未分配利润
    special_reserve      DECIMAL(20, 2),             -- 专项储备
    
    -- 流动资产
    monetary_capital     DECIMAL(20, 2),             -- 货币资金
    trading_assets       DECIMAL(20, 2),             -- 交易性金融资产
    notes_receivable     DECIMAL(20, 2),             -- 应收票据
    accounts_receivable  DECIMAL(20, 2),             -- 应收账款
    other_receivable     DECIMAL(20, 2),             -- 其他应收款
    prepayment           DECIMAL(20, 2),             -- 预付款项
    dividends_receivable DECIMAL(20, 2),             -- 应收股利
    interest_receivable  DECIMAL(20, 2),             -- 应收利息
    inventories          DECIMAL(20, 2),             -- 存货
    current_assets_within_1y DECIMAL(20, 2),         -- 一年内到期的非流动资产
    other_current_assets DECIMAL(20, 2),             -- 其他流动资产
    total_current_assets DECIMAL(20, 2),             -- 流动资产合计
    
    -- 非流动资产
    available_for_sale_fa DECIMAL(20, 2),            -- 可供出售金融资产
    held_to_maturity_invest DECIMAL(20, 2),         -- 持有至到期投资
    long_term_equity_invest DECIMAL(20, 2),         -- 长期股权投资
    investment_real_estate DECIMAL(20, 2),          -- 投资性房地产
    long_term_receivable DECIMAL(20, 2),            -- 长期应收款
    fixed_assets         DECIMAL(20, 2),             -- 固定资产
    construction_in_progress DECIMAL(20, 2),        -- 在建工程
    intangible_assets    DECIMAL(20, 2),             -- 无形资产
    goodwill             DECIMAL(20, 2),             -- 商誉
    long_term_amor_expense DECIMAL(20, 2),          -- 长期待摊费用
    deferred_tax_assets  DECIMAL(20, 2),             -- 递延所得税资产
    other_non_current_assets DECIMAL(20, 2),        -- 其他非流动资产
    total_non_current_assets DECIMAL(20, 2),        -- 非流动资产合计
    total_assets         DECIMAL(20, 2),             -- 资产总计
    
    -- 流动负债
    short_term_borrowing DECIMAL(20, 2),             -- 短期借款
    notes_payable        DECIMAL(20, 2),             -- 应付票据
    accounts_payable     DECIMAL(20, 2),             -- 应付账款
    advance_receipts     DECIMAL(20, 2),             -- 预收款项
    employee_payable     DECIMAL(20, 2),             -- 应付职工薪酬
    taxes_payable        DECIMAL(20, 2),             -- 应交税费
    interest_payable     DECIMAL(20, 2),             -- 应付利息
    dividends_payable    DECIMAL(20, 2),             -- 应付股利
    other_payable        DECIMAL(20, 2),             -- 其他应付款
    current_liab_within_1y DECIMAL(20, 2),           -- 一年内到期的非流动负债
    other_current_liab   DECIMAL(20, 2),             -- 其他流动负债
    total_current_liab   DECIMAL(20, 2),             -- 流动负债合计
    
    -- 非流动负债
    long_term_borrowing  DECIMAL(20, 2),             -- 长期借款
    bonds_payable        DECIMAL(20, 2),             -- 应付债券
    long_term_payable    DECIMAL(20, 2),             -- 长期应付款
    estimated_liab       DECIMAL(20, 2),             -- 预计负债
    deferred_tax_liab    DECIMAL(20, 2),             -- 递延所得税负债
    other_non_current_liab DECIMAL(20, 2),          -- 其他非流动负债
    total_non_current_liab DECIMAL(20, 2),          -- 非流动负债合计
    total_liab           DECIMAL(20, 2),             -- 负债合计
    
    -- 股东权益
    treasury_share       DECIMAL(20, 2),             -- 减：库存股
    general_risk_reserve DECIMAL(20, 2),             -- 一般风险准备
    minority_interest    DECIMAL(20, 2),             -- 少数股东权益
    total_equity_excl_minority DECIMAL(20, 2),      -- 股东权益合计 (不含少数股东权益)
    total_equity_incl_minority DECIMAL(20, 2),      -- 股东权益合计 (含少数股东权益)
    total_liab_and_equity DECIMAL(20, 2),           -- 负债及股东权益总计
    
    -- 审计字段
    data_source          VARCHAR(20) DEFAULT 'tushare',
    created_at           TIMESTAMP DEFAULT NOW(),
    updated_at           TIMESTAMP DEFAULT NOW(),
    
    PRIMARY KEY (ts_code, end_date, report_type)
);

-- 索引
CREATE INDEX idx_fina_balance_end_date ON fina_balance (end_date DESC, ts_code);
CREATE INDEX idx_fina_balance_total_assets ON fina_balance (end_date DESC, total_assets DESC);
CREATE INDEX idx_fina_balance_total_equity ON fina_balance (end_date DESC, total_equity_excl_minority DESC);
```

### 字段映射表

| 官方字段名 | Tushare 字段 | Baostock 字段 | 说明 |
|-----------|-------------|--------------|------|
| ts_code | ts_code | code | 股票代码 |
| ann_date | ann_date | pubDate | 公告日期 |
| end_date | end_date | reportDate | 报告期 |
| total_share | total_share | totalShare | 期末总股本 |
| capital_reserve | cap_rese | capitalReserve | 资本公积金 |
| undistributed_profit | undistr_porfit | undistributedProfit | 未分配利润 |
| monetary_capital | money_cap | monetaryCapital | 货币资金 |
| accounts_receivable | accounts_receiv | accountsReceivable | 应收账款 |
| inventories | inventories | inventories | 存货 |
| total_current_assets | total_cur_assets | totalCurrentAssets | 流动资产合计 |
| fixed_assets | fix_assets | fixedAssets | 固定资产 |
| total_assets | total_assets | totalAssets | 资产总计 |
| short_term_borrowing | st_borr | shortTermBorrowing | 短期借款 |
| accounts_payable | acct_payable | accountsPayable | 应付账款 |
| total_current_liab | total_cur_liab | totalCurrentLiabilities | 流动负债合计 |
| long_term_borrowing | lt_borr | longTermBorrowing | 长期借款 |
| total_liab | total_liab | totalLiabilities | 负债合计 |
| total_equity_excl_minority | total_hldr_eqy_exc_min_int | totalEquityExclMinority | 股东权益 (不含少数) |
| total_equity_incl_minority | total_hldr_eqy_inc_min_int | totalEquityInclMinority | 股东权益 (含少数) |

---

## 3. fina_cashflow (现金流量表)

```sql
CREATE TABLE fina_cashflow (
    -- 基础信息
    ts_code              VARCHAR(20) NOT NULL,
    ann_date             DATE NOT NULL,
    f_ann_date           DATE,
    end_date             DATE NOT NULL,
    comp_type            SMALLINT DEFAULT 1,
    report_type          SMALLINT DEFAULT 1,
    end_type             VARCHAR(10),
    
    -- 经营活动现金流
    cash_from_sales      DECIMAL(20, 2),             -- 销售商品、提供劳务收到的现金
    tax_refund           DECIMAL(20, 2),             -- 收到的税费返还
    other_operating_cash_in DECIMAL(20, 2),          -- 收到其他与经营活动有关的现金
    subtotal_operating_cash_in DECIMAL(20, 2),       -- 经营活动现金流入小计
    cash_for_goods       DECIMAL(20, 2),             -- 购买商品、接受劳务支付的现金
    cash_for_employees   DECIMAL(20, 2),             -- 支付给职工以及为职工支付的现金
    cash_for_taxes       DECIMAL(20, 2),             -- 支付的各项税费
    other_operating_cash_out DECIMAL(20, 2),         -- 支付其他与经营活动有关的现金
    subtotal_operating_cash_out DECIMAL(20, 2),      -- 经营活动现金流出小计
    net_cash_from_operating DECIMAL(20, 2),          -- 经营活动产生的现金流量净额
    
    -- 投资活动现金流
    other_investing_cash_in DECIMAL(20, 2),          -- 收到其他与投资活动有关的现金
    cash_from_invest_recovery DECIMAL(20, 2),        -- 收回投资收到的现金
    cash_from_invest_return DECIMAL(20, 2),          -- 取得投资收益收到的现金
    cash_from_fa_disposal DECIMAL(20, 2),            -- 处置固定资产等收回的现金
    cash_from_sub_disposal DECIMAL(20, 2),           -- 处置子公司收到的现金
    subtotal_investing_cash_in DECIMAL(20, 2),       -- 投资活动现金流入小计
    cash_for_fa_acq      DECIMAL(20, 2),             -- 购建固定资产等支付的现金
    cash_for_invest      DECIMAL(20, 2),             -- 投资支付的现金
    cash_for_sub_acq     DECIMAL(20, 2),             -- 取得子公司支付的现金
    other_investing_cash_out DECIMAL(20, 2),         -- 支付其他与投资活动有关的现金
    subtotal_investing_cash_out DECIMAL(20, 2),      -- 投资活动现金流出小计
    net_cash_from_investing DECIMAL(20, 2),          -- 投资活动产生的现金流量净额
    
    -- 筹资活动现金流
    cash_from_borrowing  DECIMAL(20, 2),             -- 取得借款收到的现金
    cash_from_bond_issue DECIMAL(20, 2),             -- 发行债券收到的现金
    other_financing_cash_in DECIMAL(20, 2),          -- 收到其他与筹资活动有关的现金
    subtotal_financing_cash_in DECIMAL(20, 2),       -- 筹资活动现金流入小计
    cash_for_debt_repayment DECIMAL(20, 2),          -- 偿还债务支付的现金
    cash_for_dividend    DECIMAL(20, 2),             -- 分配股利、利润或偿付利息支付的现金
    dividend_to_minority DECIMAL(20, 2),             -- 子公司支付给少数股东的股利
    other_financing_cash_out DECIMAL(20, 2),         -- 支付其他与筹资活动有关的现金
    subtotal_financing_cash_out DECIMAL(20, 2),      -- 筹资活动现金流出小计
    net_cash_from_financing DECIMAL(20, 2),          -- 筹资活动产生的现金流量净额
    
    -- 现金净增加
    exchange_rate_effect DECIMAL(20, 2),             -- 汇率变动对现金的影响
    net_cash_increase    DECIMAL(20, 2),             -- 现金及现金等价物净增加额
    cash_beginning       DECIMAL(20, 2),             -- 期初现金及现金等价物余额
    cash_ending          DECIMAL(20, 2),             -- 期末现金及现金等价物余额
    
    -- 间接法
    net_profit_indirect  DECIMAL(20, 2),             -- 净利润 (间接法)
    depreciation_amortization DECIMAL(20, 2),        -- 固定资产折旧等
    asset_impairment     DECIMAL(20, 2),             -- 资产减值准备
    loss_on_fa_disposal  DECIMAL(20, 2),             -- 处置固定资产损失
    loss_on_scrapped_fa  DECIMAL(20, 2),             -- 固定资产报废损失
    fair_value_loss      DECIMAL(20, 2),             -- 公允价值变动损失
    investment_loss      DECIMAL(20, 2),             -- 投资损失
    deferred_tax_decrease DECIMAL(20, 2),            -- 递延所得税资产减少
    deferred_tax_increase DECIMAL(20, 2),            -- 递延所得税负债增加
    inventory_decrease   DECIMAL(20, 2),             -- 存货的减少
    operating_receivable_decrease DECIMAL(20, 2),    -- 经营性应收项目的减少
    operating_payable_increase DECIMAL(20, 2),       -- 经营性应付项目的增加
    net_cash_operating_indirect DECIMAL(20, 2),      -- 经营活动现金流净额 (间接法)
    
    -- 补充指标
    free_cashflow        DECIMAL(20, 2),             -- 企业自由现金流量
    
    -- 审计字段
    data_source          VARCHAR(20) DEFAULT 'tushare',
    created_at           TIMESTAMP DEFAULT NOW(),
    updated_at           TIMESTAMP DEFAULT NOW(),
    
    PRIMARY KEY (ts_code, end_date, report_type)
);

-- 索引
CREATE INDEX idx_fina_cashflow_end_date ON fina_cashflow (end_date DESC, ts_code);
CREATE INDEX idx_fina_cashflow_net_cash ON fina_cashflow (end_date DESC, net_cash_from_operating DESC);
```

### 字段映射表

| 官方字段名 | Tushare 字段 | Baostock 字段 | 说明 |
|-----------|-------------|--------------|------|
| ts_code | ts_code | code | 股票代码 |
| ann_date | ann_date | pubDate | 公告日期 |
| end_date | end_date | reportDate | 报告期 |
| cash_from_sales | c_fr_sale_sg | cashFromSales | 销售商品收到的现金 |
| cash_for_goods | c_paid_goods_s | cashForGoods | 购买商品支付的现金 |
| cash_for_employees | c_paid_to_for_empl | cashForEmployees | 支付给职工的现金 |
| cash_for_taxes | c_paid_for_taxes | cashForTaxes | 支付的各项税费 |
| net_cash_from_operating | n_cashflow_act | netCashFromOperating | 经营现金流净额 |
| cash_from_invest_recovery | c_disp_withdrwl_invest | cashFromInvestRecovery | 收回投资收到的现金 |
| cash_for_fa_acq | c_pay_acq_const_fiolta | cashForFaAcq | 购建固定资产支付的现金 |
| net_cash_from_investing | n_cashflow_inv_act | netCashFromInvesting | 投资现金流净额 |
| cash_from_borrowing | c_recp_borrow | cashFromBorrowing | 取得借款收到的现金 |
| cash_for_debt_repayment | c_prepay_amt_borr | cashForDebtRepayment | 偿还债务支付的现金 |
| cash_for_dividend | c_pay_dist_dpcp_int_exp | cashForDividend | 分配股利支付的现金 |
| net_cash_from_financing | n_cash_flows_fnc_act | netCashFromFinancing | 筹资现金流净额 |
| net_cash_increase | n_incr_cash_cash_equ | netCashIncrease | 现金净增加额 |
| free_cashflow | free_cashflow | freeCashflow | 企业自由现金流量 |

---

## 4. fina_indicator (财务指标表)

```sql
CREATE TABLE fina_indicator (
    -- 基础信息
    ts_code              VARCHAR(20) NOT NULL,
    ann_date             DATE NOT NULL,
    end_date             DATE NOT NULL,
    
    -- 每股收益
    eps                  DECIMAL(15, 4),             -- 基本每股收益
    dt_eps               DECIMAL(15, 4),             -- 稀释每股收益
    basic_eps_yoy        DECIMAL(10, 4),             -- 基本每股收益同比增长率%
    dt_eps_yoy           DECIMAL(10, 4),             -- 稀释每股收益同比增长率%
    
    -- 每股指标
    bps                  DECIMAL(15, 4),             -- 每股净资产
    ocfps                DECIMAL(15, 4),             -- 每股经营现金流
    cfps                 DECIMAL(15, 4),             -- 每股现金流量净额
    eps_yoy              DECIMAL(10, 4),             -- 每股收益同比增长率%
    bps_yoy              DECIMAL(10, 4),             -- 每股净资产同比增长率%
    
    -- 盈利能力
    netprofit_margin     DECIMAL(10, 4),             -- 销售净利率%
    grossprofit_margin   DECIMAL(10, 4),             -- 销售毛利率%
    expense_ratio        DECIMAL(10, 4),             -- 销售期间费用率%
    roe                  DECIMAL(10, 4),             -- 净资产收益率%
    roe_waa              DECIMAL(10, 4),             -- 加权平均净资产收益率%
    roe_dt               DECIMAL(10, 4),             -- 扣非后净资产收益率%
    roa                  DECIMAL(10, 4),             -- 总资产报酬率%
    roic                 DECIMAL(10, 4),             -- 投入资本回报率%
    
    -- 成长能力
    revenue_yoy          DECIMAL(10, 4),             -- 营业收入同比增长率%
    netprofit_yoy        DECIMAL(10, 4),             -- 净利润同比增长率%
    op_yoy               DECIMAL(10, 4),             -- 营业利润同比增长率%
    total_profit_yoy     DECIMAL(10, 4),             -- 利润总额同比增长率%
    ocf_yoy              DECIMAL(10, 4),             -- 经营现金流同比增长率%
    
    -- 营运能力
    asset_turnover       DECIMAL(10, 4),             -- 总资产周转率
    inventory_turnover   DECIMAL(10, 4),             -- 存货周转率
    receivable_turnover  DECIMAL(10, 4),             -- 应收账款周转率
    inv_turn_days        DECIMAL(10, 2),             -- 存货周转天数
    ar_turn_days         DECIMAL(10, 2),             -- 应收账款周转天数
    
    -- 偿债能力
    current_ratio        DECIMAL(10, 4),             -- 流动比率
    quick_ratio          DECIMAL(10, 4),             -- 速动比率
    cash_ratio           DECIMAL(10, 4),             -- 保守速动比率
    debt_to_assets       DECIMAL(10, 4),             -- 资产负债率%
    debt_to_equity       DECIMAL(10, 4),             -- 产权比率
    equity_multiplier    DECIMAL(10, 4),             -- 权益乘数
    
    -- 现金流指标
    ocf_to_revenue       DECIMAL(10, 4),             -- 经营现金流/营业收入%
    ocf_to_operating_profit DECIMAL(10, 4),          -- 经营现金流/经营净收益%
    
    -- 杜邦分析
    roe_dupont           DECIMAL(10, 4),             -- 净资产收益率 (杜邦)
    netprofit_margin_dupont DECIMAL(10, 4),          -- 销售净利率 (杜邦)
    asset_turnover_dupont DECIMAL(10, 4),            -- 总资产周转率 (杜邦)
    equity_multiplier_dupont DECIMAL(10, 4),         -- 权益乘数 (杜邦)
    
    -- 单季度指标
    q_revenue            DECIMAL(20, 2),             -- 单季度营业收入
    q_net_profit         DECIMAL(20, 2),             -- 单季度净利润
    q_eps                DECIMAL(15, 4),             -- 单季度每股收益
    q_roe                DECIMAL(10, 4),             -- 单季度净资产收益率%
    q_revenue_yoy        DECIMAL(10, 4),             -- 单季度营收同比增长率%
    q_net_profit_yoy     DECIMAL(10, 4),             -- 单季度净利润同比增长率%
    q_revenue_qoq        DECIMAL(10, 4),             -- 单季度营收环比增长率%
    q_net_profit_qoq     DECIMAL(10, 4),             -- 单季度净利润环比增长率%
    
    -- 审计字段
    data_source          VARCHAR(20) DEFAULT 'tushare',
    created_at           TIMESTAMP DEFAULT NOW(),
    updated_at           TIMESTAMP DEFAULT NOW(),
    
    PRIMARY KEY (ts_code, end_date)
);

-- 索引
CREATE INDEX idx_fina_indicator_end_date ON fina_indicator (end_date DESC, ts_code);
CREATE INDEX idx_fina_indicator_roe ON fina_indicator (end_date DESC, roe DESC);
CREATE INDEX idx_fina_indicator_netprofit_margin ON fina_indicator (end_date DESC, netprofit_margin DESC);
```

### 字段映射表

| 官方字段名 | Tushare 字段 | Baostock 字段 | 说明 |
|-----------|-------------|--------------|------|
| ts_code | ts_code | code | 股票代码 |
| ann_date | ann_date | pubDate | 公告日期 |
| end_date | end_date | reportDate | 报告期 |
| eps | eps | basicEPS | 基本每股收益 |
| dt_eps | dt_eps | dilutedEPS | 稀释每股收益 |
| bps | bps | bps | 每股净资产 |
| ocfps | ocfps | ocfps | 每股经营现金流 |
| netprofit_margin | netprofit_margin | netProfitMargin | 销售净利率 |
| grossprofit_margin | grossprofit_margin | grossProfitMargin | 销售毛利率 |
| roe | roe | roe | 净资产收益率 |
| roe_waa | roe_waa | roeWeight | 加权平均 ROE |
| current_ratio | current_ratio | currentRatio | 流动比率 |
| quick_ratio | quick_ratio | quickRatio | 速动比率 |
| debt_to_assets | debt_to_assets | debtToAssets | 资产负债率 |
| asset_turnover | assets_turn | assetTurnover | 总资产周转率 |
| revenue_yoy | tr_yoy | revenueYoy | 营收同比增长率 |
| netprofit_yoy | netprofit_yoy | netProfitYoy | 净利润同比增长率 |

---

## 5. fina_forecast (业绩预告)

```sql
CREATE TABLE fina_forecast (
    ts_code              VARCHAR(20) NOT NULL,
    ann_date             DATE NOT NULL,              -- 公告日期
    end_date             DATE NOT NULL,              -- 报告期
    type                 VARCHAR(10),                -- 预告类型
    p_change_min         DECIMAL(10, 2),             -- 净利润变动幅度下限%
    p_change_max         DECIMAL(10, 2),             -- 净利润变动幅度上限%
    net_profit_min       DECIMAL(20, 2),             -- 净利润下限 (万元)
    net_profit_max       DECIMAL(20, 2),             -- 净利润上限 (万元)
    last_parent_net      DECIMAL(20, 2),             -- 上年同期归母净利润
    first_ann_date       DATE,                       -- 首次公告日
    summary              TEXT,                       -- 业绩预告摘要
    change_reason        TEXT,                       -- 业绩变动原因
    
    data_source          VARCHAR(20) DEFAULT 'tushare',
    created_at           TIMESTAMP DEFAULT NOW(),
    
    PRIMARY KEY (ts_code, end_date, ann_date)
);

CREATE INDEX idx_fina_forecast_end_date ON fina_forecast (end_date DESC, ts_code);
CREATE INDEX idx_fina_forecast_ann_date ON fina_forecast (ann_date DESC, ts_code);
CREATE INDEX idx_fina_forecast_type ON fina_forecast (end_date, type);
```

### 字段映射表

| 官方字段名 | Tushare 字段 | Baostock 字段 | 说明 |
|-----------|-------------|--------------|------|
| ts_code | ts_code | code | 股票代码 |
| ann_date | ann_date | pubDate | 公告日期 |
| end_date | end_date | reportDate | 报告期 |
| type | type | type | 预告类型 |
| p_change_min | p_change_min | profitChangeMin | 变动幅度下限 |
| p_change_max | p_change_max | profitChangeMax | 变动幅度上限 |
| net_profit_min | net_profit_min | netProfitMin | 净利润下限 |
| net_profit_max | net_profit_max | netProfitMax | 净利润上限 |
| last_parent_net | last_parent_net | lastParentNet | 上年同期归母净利 |
| first_ann_date | first_ann_date | firstAnnDate | 首次公告日 |
| summary | summary | summary | 预告摘要 |
| change_reason | change_reason | changeReason | 变动原因 |

---

## 6. fina_express (业绩快报)

```sql
CREATE TABLE fina_express (
    ts_code              VARCHAR(20) NOT NULL,
    ann_date             DATE NOT NULL,
    end_date             DATE NOT NULL,
    
    revenue              DECIMAL(20, 2),             -- 营业收入
    operate_profit       DECIMAL(20, 2),             -- 营业利润
    total_profit         DECIMAL(20, 2),             -- 利润总额
    net_profit           DECIMAL(20, 2),             -- 净利润
    total_assets         DECIMAL(20, 2),             -- 总资产
    total_equity_excl_minority DECIMAL(20, 2),      -- 股东权益 (不含少数)
    diluted_eps          DECIMAL(15, 4),             -- 每股收益 (摊薄)
    diluted_roe          DECIMAL(10, 4),             -- 净资产收益率 (摊薄)%
    yoy_net_profit       DECIMAL(20, 2),             -- 去年同期净利润
    bps                  DECIMAL(15, 4),             -- 每股净资产
    
    -- 同比增长率
    yoy_sales            DECIMAL(10, 4),             -- 营收同比增长率%
    yoy_op               DECIMAL(10, 4),             -- 营业利润同比增长率%
    yoy_tp               DECIMAL(10, 4),             -- 利润总额同比增长率%
    yoy_dedu_np          DECIMAL(10, 4),             -- 归母净利润同比增长率%
    yoy_eps              DECIMAL(10, 4),             -- 每股收益同比增长率%
    yoy_roe              DECIMAL(10, 4),             -- 净资产收益率同比增减%
    
    -- 比年初增长率
    growth_assets        DECIMAL(10, 4),             -- 总资产比年初增长率%
    yoy_equity           DECIMAL(10, 4),             -- 归母股东权益比年初增长率%
    growth_bps           DECIMAL(10, 4),             -- 每股净资产比年初增长率%
    
    -- 去年同期数据
    or_last_year         DECIMAL(20, 2),             -- 去年同期营业收入
    op_last_year         DECIMAL(20, 2),             -- 去年同期营业利润
    tp_last_year         DECIMAL(20, 2),             -- 去年同期利润总额
    np_last_year         DECIMAL(20, 2),             -- 去年同期净利润
    eps_last_year        DECIMAL(15, 4),             -- 去年同期每股收益
    
    perf_summary         TEXT,                       -- 业绩简要说明
    is_audit             SMALLINT,                   -- 是否审计：1 是/0 否
    remark               TEXT,                       -- 备注
    
    data_source          VARCHAR(20) DEFAULT 'tushare',
    created_at           TIMESTAMP DEFAULT NOW(),
    
    PRIMARY KEY (ts_code, end_date)
);

CREATE INDEX idx_fina_express_end_date ON fina_express (end_date DESC, ts_code);
CREATE INDEX idx_fina_express_ann_date ON fina_express (ann_date DESC, ts_code);
```

### 字段映射表

| 官方字段名 | Tushare 字段 | Baostock 字段 | 说明 |
|-----------|-------------|--------------|------|
| ts_code | ts_code | code | 股票代码 |
| ann_date | ann_date | pubDate | 公告日期 |
| end_date | end_date | reportDate | 报告期 |
| revenue | revenue | revenue | 营业收入 |
| operate_profit | operate_profit | operatingProfit | 营业利润 |
| total_profit | total_profit | totalProfit | 利润总额 |
| net_profit | n_income | netProfit | 净利润 |
| total_assets | total_assets | totalAssets | 总资产 |
| diluted_eps | diluted_eps | dilutedEPS | 每股收益 (摊薄) |
| bps | bps | bps | 每股净资产 |
| yoy_sales | yoy_sales | yoySales | 营收同比增长率 |
| yoy_op | yoy_op | yoyOp | 营业利润同比增长率 |
| yoy_dedu_np | yoy_dedu_np | yoyDeduNp | 归母净利润同比增长率 |

---

## 7. fina_audit (财务审计意见)

```sql
CREATE TABLE fina_audit (
    ts_code              VARCHAR(20) NOT NULL,
    ann_date             DATE NOT NULL,
    end_date             DATE NOT NULL,
    audit_result         VARCHAR(50),                -- 审计结果
    audit_fees           DECIMAL(15, 2),             -- 审计总费用 (元)
    audit_agency         VARCHAR(100),               -- 会计事务所
    audit_sign           VARCHAR(100),               -- 签字会计师
    
    data_source          VARCHAR(20) DEFAULT 'tushare',
    created_at           TIMESTAMP DEFAULT NOW(),
    
    PRIMARY KEY (ts_code, end_date)
);

CREATE INDEX idx_fina_audit_end_date ON fina_audit (end_date DESC, ts_code);
CREATE INDEX idx_fina_audit_result ON fina_audit (end_date, audit_result);
```

### 字段映射表

| 官方字段名 | Tushare 字段 | Baostock 字段 | 说明 |
|-----------|-------------|--------------|------|
| ts_code | ts_code | - | 股票代码 |
| ann_date | ann_date | - | 公告日期 |
| end_date | end_date | - | 报告期 |
| audit_result | audit_result | - | 审计结果 |
| audit_fees | audit_fees | - | 审计费用 |
| audit_agency | audit_agency | - | 会计事务所 |
| audit_sign | audit_sign | - | 签字会计师 |

> 注：Baostock 暂无审计意见接口，仅 Tushare 提供

---

## 8. fina_mainbz (主营业务构成)

```sql
CREATE TABLE fina_mainbz (
    ts_code              VARCHAR(20) NOT NULL,
    end_date             DATE NOT NULL,
    bz_item              VARCHAR(100) NOT NULL,      -- 主营业务项目
    bz_type              CHAR(1) DEFAULT 'P',        -- 分类方式：P 产品/D 地区/I 行业
    bz_sales             DECIMAL(20, 2),             -- 主营业务收入 (元)
    bz_profit            DECIMAL(20, 2),             -- 主营业务利润 (元)
    bz_cost              DECIMAL(20, 2),             -- 主营业务成本 (元)
    curr_type            VARCHAR(10) DEFAULT 'CNY',  -- 货币代码
    
    data_source          VARCHAR(20) DEFAULT 'tushare',
    created_at           TIMESTAMP DEFAULT NOW(),
    
    PRIMARY KEY (ts_code, end_date, bz_item, bz_type)
);

CREATE INDEX idx_fina_mainbz_end_date ON fina_mainbz (end_date DESC, ts_code);
CREATE INDEX idx_fina_mainbz_item ON fina_mainbz (end_date, bz_item);
```

### 字段映射表

| 官方字段名 | Tushare 字段 | Baostock 字段 | 说明 |
|-----------|-------------|--------------|------|
| ts_code | ts_code | - | 股票代码 |
| end_date | end_date | - | 报告期 |
| bz_item | bz_item | - | 主营业务项目 |
| bz_type | type | - | 分类方式 |
| bz_sales | bz_sales | - | 主营业务收入 |
| bz_profit | bz_profit | - | 主营业务利润 |
| bz_cost | bz_cost | - | 主营业务成本 |

> 注：Baostock 暂无主营业务构成接口，仅 Tushare 提供

---

## 📊 使用示例

### 1. 查询最新财务指标

```sql
-- 查询最新一期 ROE 前 100 的股票
SELECT ts_code, roe, netprofit_margin, debt_to_assets
FROM fina_indicator
WHERE end_date = (SELECT MAX(end_date) FROM fina_indicator)
ORDER BY roe DESC
LIMIT 100;
```

### 2. 查询利润增长

```sql
-- 查询净利润同比增长率前 50 的股票
SELECT ts_code, net_profit, netprofit_yoy
FROM fina_profit
WHERE end_date = '2024-03-31'
  AND netprofit_yoy > 0
ORDER BY netprofit_yoy DESC
LIMIT 50;
```

### 3. 查询现金流

```sql
-- 查询经营现金流净额为正的股票
SELECT ts_code, net_cash_from_operating, ocf_to_revenue
FROM fina_cashflow
WHERE end_date = '2024-03-31'
  AND net_cash_from_operating > 0
ORDER BY net_cash_from_operating DESC;
```

---

**文档版本**: v1.0  
**更新日期**: 2026-03-24  
**适用数据源**: Tushare Pro (基础免费) + Baostock (全量)
