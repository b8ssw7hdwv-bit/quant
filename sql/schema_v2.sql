-- ============================================================================
-- 量化系统数据库表结构 DDL
-- ============================================================================
-- 文档：notebooks/概要设计.md
-- 生成日期：2026-03-27
-- 版本：v2.0
-- 
-- 数据库：PostgreSQL + TimescaleDB
-- 表数量：33 张
-- 索引数量：39 个（不含主键）
-- 物化视图：5 个
-- ============================================================================

-- 执行方式：
-- psql -U martin -d quant -f sql/schema_v2.sql

-- ============================================================================
-- 1. 采集日志表
-- ============================================================================

-- 执行计划
DROP TABLE IF EXISTS jnl_plan CASCADE;
CREATE TABLE jnl_plan (
    id                          SERIAL PRIMARY KEY,
    name                        VARCHAR(100) NOT NULL,
    source                      VARCHAR(20) NOT NULL,
    business_type               VARCHAR(20) NOT NULL,
    matching_strategy           VARCHAR(20) NOT NULL,
    code_pattern                VARCHAR(100),
    trade_date_pattern          VARCHAR(50),
    timeline_cut_strategy       VARCHAR(10),
    status                      VARCHAR(20) DEFAULT 'initializing',
    created_at                  TIMESTAMP DEFAULT NOW(),
    started_at                  TIMESTAMP,
    finished_at                 TIMESTAMP,
    UNIQUE(business_type, source, matching_strategy, code_pattern, trade_date_pattern, timeline_cut_strategy)
);

-- 时间线日志
DROP TABLE IF EXISTS jnl_timeline_period CASCADE;
CREATE TABLE jnl_timeline_period (
    id                          SERIAL PRIMARY KEY,
    plan_id                     INTEGER NOT NULL,
    period                      CHAR(1) NOT NULL,
    timeline_date               DATE NOT NULL,
    status                      VARCHAR(20) DEFAULT 'pending',
    record_read                 INTEGER DEFAULT 0,
    record_write                INTEGER DEFAULT 0,
    record_fail                 INTEGER DEFAULT 0,
    csv_file_path               VARCHAR(125),
    created_at                  TIMESTAMP DEFAULT NOW(),
    started_at                  TIMESTAMP,
    finished_at                 TIMESTAMP,
    error_msg                   TEXT,
    try_count                   INTEGER DEFAULT 0,
    UNIQUE(plan_id, period, timeline_date)
);

-- 代码日志（周期）
DROP TABLE IF EXISTS jnl_code_period CASCADE;
CREATE TABLE jnl_code_period (
    id                          SERIAL PRIMARY KEY,
    plan_id                     INTEGER NOT NULL,
    code                        VARCHAR(20) NOT NULL,
    period                      CHAR(1) NOT NULL,
    timeline_start              DATE NOT NULL,
    timeline_end                DATE NOT NULL,
    status                      VARCHAR(20) DEFAULT 'pending',
    record_read                 INTEGER DEFAULT 0,
    record_write                INTEGER DEFAULT 0,
    record_fail                 INTEGER DEFAULT 0,
    csv_file_path               VARCHAR(125),
    created_at                  TIMESTAMP DEFAULT NOW(),
    started_at                  TIMESTAMP,
    finished_at                 TIMESTAMP,
    error_msg                   TEXT,
    try_count                   INTEGER DEFAULT 0,
    UNIQUE(plan_id, code, period, timeline_start, timeline_end)
);

-- 代码日志（分钟）
DROP TABLE IF EXISTS jnl_code_min CASCADE;
CREATE TABLE jnl_code_min (
    id                          SERIAL PRIMARY KEY,
    plan_id                     INTEGER NOT NULL,
    code                        VARCHAR(20) NOT NULL,
    freq                        INTEGER NOT NULL,
    timeline_start              DATE NOT NULL,
    timeline_end                DATE NOT NULL,
    status                      VARCHAR(20) DEFAULT 'pending',
    record_read                 INTEGER DEFAULT 0,
    record_write                INTEGER DEFAULT 0,
    record_fail                 INTEGER DEFAULT 0,
    csv_file_path               VARCHAR(125),
    created_at                  TIMESTAMP DEFAULT NOW(),
    started_at                  TIMESTAMP,
    finished_at                 TIMESTAMP,
    error_msg                   TEXT,
    try_count                   INTEGER DEFAULT 0,
    UNIQUE(plan_id, code, freq, timeline_start, timeline_end)
);

-- ============================================================================
-- 2. 数据字典表
-- ============================================================================

DROP TABLE IF EXISTS dict_asset CASCADE;
CREATE TABLE dict_asset (
    asset_code                  VARCHAR(10) PRIMARY KEY,
    asset_name                  VARCHAR(50) NOT NULL,
    is_active                   BOOLEAN DEFAULT TRUE,
    created_at                  TIMESTAMP DEFAULT NOW()
);

INSERT INTO dict_asset (asset_code, asset_name) VALUES
('ST', '股票'),
('IDX', '指数'),
('ETF', 'ETF');

DROP TABLE IF EXISTS dict_exchange CASCADE;
CREATE TABLE dict_exchange (
    exchange_code               VARCHAR(10) PRIMARY KEY,
    exchange_name               VARCHAR(50) NOT NULL,
    region_code                 VARCHAR(10),
    currency                    VARCHAR(10) DEFAULT 'CNY',
    timezone                    VARCHAR(50),
    is_active                   BOOLEAN DEFAULT TRUE,
    created_at                  TIMESTAMP DEFAULT NOW()
);

INSERT INTO dict_exchange (exchange_code, exchange_name, region_code, currency, timezone) VALUES
('SSE', '上海证券交易所', 'CN', 'CNY', 'Asia/Shanghai'),
('SZSE', '深圳证券交易所', 'CN', 'CNY', 'Asia/Shanghai'),
('BSE', '北京证券交易所', 'CN', 'CNY', 'Asia/Shanghai'),
('HKEX', '香港证券交易所', 'HK', 'HKD', 'Asia/Hong_Kong'),
('OTH', '其他', NULL, NULL, NULL);

DROP TABLE IF EXISTS dict_market CASCADE;
CREATE TABLE dict_market (
    market_code                 VARCHAR(20) PRIMARY KEY,
    market_name                 VARCHAR(50) NOT NULL,
    market_type                 VARCHAR(10),
    description                 VARCHAR(100),
    is_active                   BOOLEAN DEFAULT TRUE,
    created_at                  TIMESTAMP DEFAULT NOW()
);

INSERT INTO dict_market (market_code, market_name, market_type, description) VALUES
('主板', '主板', '股票', '主板市场'),
('创业板', '创业板', '股票', '创业板市场'),
('科创板', '科创板', '股票', '科创板市场'),
('北交所', '北交所', '股票', '北京证券交易所'),
('SSE', '上海证券交易所', '指数', '上证指数'),
('SZSE', '深圳证券交易所', '指数', '深证指数'),
('CSI', '中证指数', '指数', '中证指数'),
('CICC', '中金指数', '指数', '中金公司指数'),
('MSCI', 'MSCI 指数', '指数', 'MSCI 指数'),
('CNI', '中证指数', '指数', '中证指数'),
('SW', '申万指数', '指数', '申万宏源指数'),
('OTH', '其他', NULL, '其他');

DROP TABLE IF EXISTS dict_publisher CASCADE;
CREATE TABLE dict_publisher (
    publisher_code              VARCHAR(50) PRIMARY KEY,
    publisher_name              VARCHAR(100) NOT NULL,
    publisher_fullname          VARCHAR(200),
    description                 VARCHAR(200),
    is_active                   BOOLEAN DEFAULT TRUE,
    created_at                  TIMESTAMP DEFAULT NOW()
);

INSERT INTO dict_publisher (publisher_code, publisher_name, publisher_fullname, description) VALUES
('中证指数有限公司', '中证指数', '中证指数有限公司', '中证指数'),
('上海证券交易所', '上证', '上海证券交易所', '上证指数'),
('深圳证券交易所', '深证', '深圳证券交易所', '深证指数'),
('长江证券股份有限公司', '长江', '长江证券股份有限公司', '长江指数'),
('申银万国指数', '申万', '申银万国证券研究所', '申万指数'),
('巨潮公司', '巨潮', '巨潮资讯网', '巨潮指数'),
('MSCI 指数', 'MSCI', 'MSCI 指数', 'MSCI 指数'),
('新华指数', '新华', '新华指数有限公司', '新华指数'),
('中国国际金融股份有限公司', '中金', '中国国际金融股份有限公司', '中金指数'),
('中国年金指数有限公司', '年金', '中国年金指数有限公司', '年金指数'),
('标准普尔公司', '标普', '标准普尔公司', '标普指数'),
('FTSE', '富时', '富时罗素指数', '富时指数'),
('北京证券交易所', '北证', '北京证券交易所', '北证指数'),
('OTH', '其他', '其他', '其他发布商');

DROP TABLE IF EXISTS dict_index_category CASCADE;
CREATE TABLE dict_index_category (
    category_code               VARCHAR(50) PRIMARY KEY,
    category_name               VARCHAR(100) NOT NULL,
    description                 VARCHAR(200),
    is_active                   BOOLEAN DEFAULT TRUE,
    created_at                  TIMESTAMP DEFAULT NOW()
);

INSERT INTO dict_index_category (category_code, category_name, description) VALUES
('综合指数', '综合指数', '综合指数'),
('行业指数', '行业指数', '行业指数'),
('规模指数', '规模指数', '规模指数'),
('主题指数', '主题指数', '主题指数'),
('策略指数', '策略指数', '策略指数'),
('风格指数', '风格指数', '风格指数'),
('成长指数', '成长指数', '成长指数'),
('价值指数', '价值指数', '价值指数'),
('一级行业指数', '一级行业指数', '一级行业指数'),
('二级行业指数', '二级行业指数', '二级行业指数'),
('三级行业指数', '三级行业指数', '三级行业指数'),
('四级行业指数', '四级行业指数', '四级行业指数'),
('基金指数', '基金指数', '基金指数'),
('其他指数', '其他指数', '其他指数'),
('OTH', '其他', '其他类别');

DROP TABLE IF EXISTS dict_list_status CASCADE;
CREATE TABLE dict_list_status (
    list_status                 CHAR(1) PRIMARY KEY,
    status_name                 VARCHAR(20) NOT NULL,
    description                 VARCHAR(100),
    sort_order                  INTEGER DEFAULT 0,
    is_active                   BOOLEAN DEFAULT TRUE,
    created_at                  TIMESTAMP DEFAULT NOW()
);

INSERT INTO dict_list_status (list_status, status_name, description, sort_order) VALUES
('L', '上市', '正常上市交易', 1),
('P', '停牌', '暂停交易', 2),
('D', '退市', '已退市', 3),
('G', '退市整理', '退市整理期', 4);

DROP TABLE IF EXISTS dict_is_hs CASCADE;
CREATE TABLE dict_is_hs (
    is_hs                       CHAR(1) PRIMARY KEY,
    hs_name                     VARCHAR(20) NOT NULL,
    description                 VARCHAR(100),
    sort_order                  INTEGER DEFAULT 0,
    is_active                   BOOLEAN DEFAULT TRUE,
    created_at                  TIMESTAMP DEFAULT NOW()
);

INSERT INTO dict_is_hs (is_hs, hs_name, description, sort_order) VALUES
('N', '否', '非沪深港通标的', 1),
('H', '沪港通', '沪港通标的', 2),
('S', '深港通', '深港通标的', 3);

DROP TABLE IF EXISTS dict_adj_type CASCADE;
CREATE TABLE dict_adj_type (
    adj_type                    CHAR(1) PRIMARY KEY,
    adj_name                    VARCHAR(20) NOT NULL,
    description                 VARCHAR(100),
    sort_order                  INTEGER DEFAULT 0,
    is_active                   BOOLEAN DEFAULT TRUE,
    created_at                  TIMESTAMP DEFAULT NOW()
);

INSERT INTO dict_adj_type (adj_type, adj_name, description, sort_order) VALUES
('1', '后复权', '按最新价格复权', 1),
('2', '前复权', '按历史价格复权', 2),
('3', '不复权', '原始价格', 3);

DROP TABLE IF EXISTS dict_weight_rule CASCADE;
CREATE TABLE dict_weight_rule (
    weight_rule                 VARCHAR(20) PRIMARY KEY,
    rule_name                   VARCHAR(50) NOT NULL,
    description                 VARCHAR(100),
    sort_order                  INTEGER DEFAULT 0,
    is_active                   BOOLEAN DEFAULT TRUE,
    created_at                  TIMESTAMP DEFAULT NOW()
);

INSERT INTO dict_weight_rule (weight_rule, rule_name, description, sort_order) VALUES
('自由流通股本', '自由流通股本', '按自由流通股本加权', 1),
('总股本', '总股本', '按总股本加权', 2),
('等权重', '等权重', '等权重计算', 3),
('分级靠档', '分级靠档', '分级靠档规则', 4),
('OTH', '其他', '其他规则', 99);

DROP TABLE IF EXISTS dict_act_ent_type CASCADE;
CREATE TABLE dict_act_ent_type (
    act_ent_type                VARCHAR(20) PRIMARY KEY,
    ent_type_name               VARCHAR(50) NOT NULL,
    description                 VARCHAR(100),
    sort_order                  INTEGER DEFAULT 0,
    is_active                   BOOLEAN DEFAULT TRUE,
    created_at                  TIMESTAMP DEFAULT NOW()
);

INSERT INTO dict_act_ent_type (act_ent_type, ent_type_name, description, sort_order) VALUES
('民营企业', '民营企业', '民营企业', 1),
('地方国有企业', '地方国有企业', '地方国有企业', 2),
('中央企业', '中央企业', '中央企业', 3),
('外资', '外资企业', '外资企业', 4),
('集体企业', '集体企业', '集体企业', 5),
('大学', '大学', '高校企业', 6),
('自然人', '自然人', '自然人控股', 7),
('企业', '其他企业', '其他类型企业', 8),
('其他', '其他', '其他', 98),
('OTH', '其他', '其他类型', 99);

-- ============================================================================
-- 3. 基本信息表
-- ============================================================================

DROP TABLE IF EXISTS base_asset CASCADE;
CREATE TABLE base_asset (
    asset_id                    VARCHAR(20) PRIMARY KEY,
    asset_type                  VARCHAR(10) NOT NULL,
    symbol                      VARCHAR(10) NOT NULL,
    name                        VARCHAR(100) NOT NULL,
    fullname                    VARCHAR(200),
    market                      VARCHAR(20),
    list_date                   DATE,
    delist_date                 DATE,
    trade_status                INTEGER DEFAULT 1,
    exchange                    VARCHAR(10),
    area                        VARCHAR(50),
    industry                    VARCHAR(100),
    enname                      VARCHAR(100),
    cnspell                     VARCHAR(20),
    curr_type                   VARCHAR(10) DEFAULT 'CNY',
    list_status                 CHAR(1) DEFAULT 'L',
    is_hs                       CHAR(1) DEFAULT 'N',
    act_name                    VARCHAR(100),
    act_ent_type                VARCHAR(20),
    publisher                   VARCHAR(100),
    index_type                  VARCHAR(50),
    category                    VARCHAR(50),
    base_date                   DATE,
    base_point                  DECIMAL(20, 2),
    weight_rule                 VARCHAR(50),
    desc                        TEXT,
    underlying_index            VARCHAR(20),
    mgr_name                    VARCHAR(100),
    mgt_fee                     DECIMAL(5, 4),
    match_flag                  INTEGER DEFAULT 0,
    data_source                 VARCHAR(20) NOT NULL,
    jnl_plan_id                 INTEGER,
    jnl_step_id                 INTEGER,
    created_at                  TIMESTAMP DEFAULT NOW(),
    update_at                   TIMESTAMP DEFAULT NOW()
);

DROP TABLE IF EXISTS base_calendar_daily CASCADE;
CREATE TABLE base_calendar_daily (
    cal_date                    DATE PRIMARY KEY,
    is_open                     BOOLEAN DEFAULT FALSE,
    is_weekend                  BOOLEAN DEFAULT FALSE,
    is_holiday                  BOOLEAN DEFAULT FALSE,
    holiday_name                VARCHAR(100),
    data_source                 VARCHAR(20) NOT NULL,
    jnl_plan_id                 INTEGER,
    jnl_step_id                 INTEGER,
    created_at                  TIMESTAMP DEFAULT NOW(),
    update_at                   TIMESTAMP DEFAULT NOW()
);

DROP TABLE IF EXISTS base_dividend CASCADE;
CREATE TABLE base_dividend (
    asset_id                    VARCHAR(20) NOT NULL,
    pre_notice_date             DATE,
    agm_announce_date           DATE,
    plan_announce_date          DATE,
    implement_announce_date     DATE,
    record_date                 DATE,
    ex_date                     DATE,
    pay_date                    DATE,
    bonus_listing_date          DATE,
    cash_pre_tax                DECIMAL(10, 4),
    cash_post_tax               DECIMAL(10, 4),
    bonus_per_share             DECIMAL(10, 4),
    conversion_per_share        DECIMAL(10, 4),
    total_dist_per_share        DECIMAL(10, 4),
    data_source                 VARCHAR(20) NOT NULL,
    jnl_plan_id                 INTEGER,
    jnl_step_id                 INTEGER,
    created_at                  TIMESTAMP DEFAULT NOW(),
    update_at                   TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (asset_id, ex_date)
);

-- ============================================================================
-- 4. 行情信息表
-- ============================================================================

DROP TABLE IF EXISTS bar_daily CASCADE;
CREATE TABLE bar_daily (
    asset_id                    VARCHAR(20) NOT NULL,
    trade_date                  DATE NOT NULL,
    open                        DECIMAL(15, 4),
    high                        DECIMAL(15, 4),
    low                         DECIMAL(15, 4),
    close                       DECIMAL(15, 4),
    volume                      BIGINT,
    turnover                    DECIMAL(20, 2),
    turnover_rate               DECIMAL(10, 4),
    pre_close                   DECIMAL(15, 4),
    change                      DECIMAL(15, 4),
    change_pct                  DECIMAL(10, 4),
    adj_type                    CHAR(1) DEFAULT '3',
    data_source                 VARCHAR(20) NOT NULL,
    jnl_plan_id                 INTEGER,
    jnl_step_id                 INTEGER,
    created_at                  TIMESTAMP DEFAULT NOW(),
    update_at                   TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (asset_id, trade_date)
);

DROP TABLE IF EXISTS bar_minute CASCADE;
CREATE TABLE bar_minute (
    asset_id                    VARCHAR(20) NOT NULL,
    trade_time                  TIMESTAMP NOT NULL,
    open                        DECIMAL(15, 4),
    high                        DECIMAL(15, 4),
    low                         DECIMAL(15, 4),
    close                       DECIMAL(15, 4),
    volume                      BIGINT,
    turnover                    DECIMAL(20, 2),
    adj_type                    CHAR(1) DEFAULT '3',
    data_source                 VARCHAR(20) NOT NULL,
    jnl_plan_id                 INTEGER,
    jnl_step_id                 INTEGER,
    created_at                  TIMESTAMP DEFAULT NOW(),
    update_at                   TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (asset_id, trade_time)
);

DROP TABLE IF EXISTS bar_period CASCADE;
CREATE TABLE bar_period (
    asset_id                    VARCHAR(20) NOT NULL,
    period_date                 DATE NOT NULL,
    period                      VARCHAR(1) NOT NULL,
    open                        DECIMAL(15, 4),
    high                        DECIMAL(15, 4),
    low                         DECIMAL(15, 4),
    close                       DECIMAL(15, 4),
    volume                      BIGINT,
    turnover                    DECIMAL(20, 2),
    turnover_rate               DECIMAL(10, 4),
    pre_close                   DECIMAL(15, 4),
    change                      DECIMAL(15, 4),
    change_pct                  DECIMAL(10, 4),
    adj_type                    CHAR(1) DEFAULT '3',
    data_source                 VARCHAR(20) NOT NULL,
    jnl_plan_id                 INTEGER,
    jnl_step_id                 INTEGER,
    created_at                  TIMESTAMP DEFAULT NOW(),
    update_at                   TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (asset_id, period_date)
);

DROP TABLE IF EXISTS bar_adj_factor_daily CASCADE;
CREATE TABLE bar_adj_factor_daily (
    asset_id                    VARCHAR(20) NOT NULL,
    ex_date                     DATE NOT NULL,
    adj_factor                  DECIMAL(20, 10),
    pre_adj_factor              DECIMAL(20, 10),
    post_adj_factor             DECIMAL(20, 10),
    data_source                 VARCHAR(20) NOT NULL,
    jnl_plan_id                 INTEGER,
    jnl_step_id                 INTEGER,
    created_at                  TIMESTAMP DEFAULT NOW(),
    update_at                   TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (asset_id, ex_date)
);

DROP TABLE IF EXISTS bar_daily_indicator CASCADE;
CREATE TABLE bar_daily_indicator (
    asset_id                    VARCHAR(20) NOT NULL,
    trade_date                  DATE NOT NULL,
    close                       DECIMAL(15, 4),
    pe                          DECIMAL(15, 4),
    pe_ttm                      DECIMAL(15, 4),
    ps                          DECIMAL(15, 4),
    ps_ttm                      DECIMAL(15, 4),
    pcf_ncf_ttm                 DECIMAL(15, 4),
    pb                          DECIMAL(15, 4),
    dv_ratio                    DECIMAL(10, 4),
    dv_ttm                      DECIMAL(10, 4),
    turnover_rate               DECIMAL(10, 4),
    turnover_rate_f             DECIMAL(10, 4),
    volume_ratio                DECIMAL(10, 4),
    total_share                 DECIMAL(20, 2),
    float_share                 DECIMAL(20, 2),
    free_share                  DECIMAL(20, 2),
    total_mv                    DECIMAL(20, 2),
    circ_mv                     DECIMAL(20, 2),
    data_source                 VARCHAR(20),
    jnl_plan_id                 INTEGER,
    jnl_step_id                 INTEGER,
    created_at                  TIMESTAMP DEFAULT NOW(),
    update_at                   TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (asset_id, trade_date)
);

-- ============================================================================
-- 5. 财务信息表
-- ============================================================================

DROP TABLE IF EXISTS fin_income_stmt CASCADE;
CREATE TABLE fin_income_stmt (
    asset_id                    VARCHAR(20) NOT NULL,
    announcement_date           DATE NOT NULL,
    report_date                 DATE NOT NULL,
    report_type                 SMALLINT DEFAULT 1,
    fiscal_period               SMALLINT DEFAULT 4,
    revenue                     DECIMAL(20, 2),
    operating_cost              DECIMAL(20, 2),
    operating_profit            DECIMAL(20, 2),
    total_profit                DECIMAL(20, 2),
    net_profit                  DECIMAL(20, 2),
    net_profit_parent           DECIMAL(20, 2),
    basic_eps                   DECIMAL(15, 4),
    diluted_eps                 DECIMAL(15, 4),
    data_source                 VARCHAR(20) NOT NULL,
    jnl_plan_id                 INTEGER,
    jnl_step_id                 INTEGER,
    created_at                  TIMESTAMP DEFAULT NOW(),
    update_at                   TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (asset_id, report_date, report_type)
);

DROP TABLE IF EXISTS fin_balance_sheet CASCADE;
CREATE TABLE fin_balance_sheet (
    asset_id                    VARCHAR(20) NOT NULL,
    announcement_date           DATE NOT NULL,
    report_date                 DATE NOT NULL,
    report_type                 SMALLINT DEFAULT 1,
    fiscal_period               SMALLINT DEFAULT 4,
    total_assets                DECIMAL(20, 2),
    total_liabilities           DECIMAL(20, 2),
    total_equity_parent         DECIMAL(20, 2),
    total_equity                DECIMAL(20, 2),
    monetary_capital            DECIMAL(20, 2),
    accounts_receivable         DECIMAL(20, 2),
    inventories                 DECIMAL(20, 2),
    total_current_assets        DECIMAL(20, 2),
    total_current_liab          DECIMAL(20, 2),
    long_term_borrowing         DECIMAL(20, 2),
    short_term_borrowing        DECIMAL(20, 2),
    data_source                 VARCHAR(20) NOT NULL,
    jnl_plan_id                 INTEGER,
    jnl_step_id                 INTEGER,
    created_at                  TIMESTAMP DEFAULT NOW(),
    update_at                   TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (asset_id, report_date, report_type)
);

DROP TABLE IF EXISTS fin_cash_flow_stmt CASCADE;
CREATE TABLE fin_cash_flow_stmt (
    asset_id                    VARCHAR(20) NOT NULL,
    announcement_date           DATE NOT NULL,
    report_date                 DATE NOT NULL,
    report_type                 SMALLINT DEFAULT 1,
    fiscal_period               SMALLINT DEFAULT 4,
    net_cash_from_operating     DECIMAL(20, 2),
    net_cash_from_investing     DECIMAL(20, 2),
    net_cash_from_financing     DECIMAL(20, 2),
    net_cash_increase           DECIMAL(20, 2),
    cash_beginning              DECIMAL(20, 2),
    cash_ending                 DECIMAL(20, 2),
    data_source                 VARCHAR(20) NOT NULL,
    jnl_plan_id                 INTEGER,
    jnl_step_id                 INTEGER,
    created_at                  TIMESTAMP DEFAULT NOW(),
    update_at                   TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (asset_id, report_date, report_type)
);

DROP TABLE IF EXISTS fin_indicator CASCADE;
CREATE TABLE fin_indicator (
    asset_id                    VARCHAR(20) NOT NULL,
    announcement_date           DATE NOT NULL,
    report_date                 DATE NOT NULL,
    roe                         DECIMAL(10, 4),
    roe_avg                     DECIMAL(10, 4),
    netprofit_margin            DECIMAL(10, 4),
    grossprofit_margin          DECIMAL(10, 4),
    expense_ratio               DECIMAL(10, 4),
    asset_turnover              DECIMAL(10, 4),
    operating_income_growth     DECIMAL(10, 4),
    net_profit_growth           DECIMAL(10, 4),
    total_assets_growth         DECIMAL(10, 4),
    current_ratio               DECIMAL(10, 4),
    quick_ratio                 DECIMAL(10, 4),
    debt_to_assets              DECIMAL(10, 4),
    debt_to_equity              DECIMAL(10, 4),
    interest_cover              DECIMAL(10, 4),
    data_source                 VARCHAR(20) NOT NULL,
    jnl_plan_id                 INTEGER,
    jnl_step_id                 INTEGER,
    created_at                  TIMESTAMP DEFAULT NOW(),
    update_at                   TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (asset_id, report_date)
);

DROP TABLE IF EXISTS fin_express CASCADE;
CREATE TABLE fin_express (
    asset_id                    VARCHAR(20) NOT NULL,
    announcement_date           DATE NOT NULL,
    report_date                 DATE NOT NULL,
    revenue                     DECIMAL(20, 2),
    operating_profit            DECIMAL(20, 2),
    total_profit                DECIMAL(20, 2),
    net_profit                  DECIMAL(20, 2),
    total_assets                DECIMAL(20, 2),
    total_liability             DECIMAL(20, 2),
    total_equity                DECIMAL(20, 2),
    eps                         DECIMAL(15, 4),
    roe                         DECIMAL(10, 4),
    revenue_yoy                 DECIMAL(10, 4),
    net_profit_yoy              DECIMAL(10, 4),
    data_source                 VARCHAR(20) DEFAULT 'tushare',
    jnl_plan_id                 INTEGER,
    jnl_step_id                 INTEGER,
    created_at                  TIMESTAMP DEFAULT NOW(),
    update_at                   TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (asset_id, report_date)
);

DROP TABLE IF EXISTS fin_forecast CASCADE;
CREATE TABLE fin_forecast (
    asset_id                    VARCHAR(20) NOT NULL,
    announcement_date           DATE NOT NULL,
    report_date                 DATE NOT NULL,
    forecast_type               VARCHAR(50),
    profit_change_min           DECIMAL(10, 2),
    profit_change_max           DECIMAL(10, 2),
    net_profit_min              DECIMAL(20, 2),
    net_profit_max              DECIMAL(20, 2),
    last_year_net_profit        DECIMAL(20, 2),
    data_source                 VARCHAR(20) DEFAULT 'tushare',
    jnl_plan_id                 INTEGER,
    jnl_step_id                 INTEGER,
    created_at                  TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (asset_id, report_date, announcement_date)
);

-- ============================================================================
-- 6. 量化因子表
-- ============================================================================

DROP TABLE IF EXISTS factor_daily CASCADE;
CREATE TABLE factor_daily (
    asset_id                    VARCHAR(20) NOT NULL,
    trade_date                  DATE NOT NULL,
    mom_1m                      DECIMAL(10, 4),
    mom_3m                      DECIMAL(10, 4),
    mom_6m                      DECIMAL(10, 4),
    mom_12m                     DECIMAL(10, 4),
    pe_ttm                      DECIMAL(15, 4),
    pb_lf                       DECIMAL(15, 4),
    ps_ttm                      DECIMAL(15, 4),
    pcf_ocf_ttm                 DECIMAL(15, 4),
    ev_ebitda                   DECIMAL(15, 4),
    log_mv                      DECIMAL(15, 4),
    log_cm                      DECIMAL(15, 4),
    roe_ttm                     DECIMAL(10, 4),
    roa_ttm                     DECIMAL(10, 4),
    gross_margin                DECIMAL(10, 4),
    net_margin                  DECIMAL(10, 4),
    asset_turnover              DECIMAL(10, 4),
    revenue_growth              DECIMAL(10, 4),
    netprofit_growth            DECIMAL(10, 4),
    eps_growth                  DECIMAL(10, 4),
    rsi_14                      DECIMAL(10, 4),
    macd                        DECIMAL(10, 4),
    boll_upper                  DECIMAL(15, 4),
    boll_lower                  DECIMAL(15, 4),
    ma_5                        DECIMAL(15, 4),
    ma_10                       DECIMAL(15, 4),
    ma_20                       DECIMAL(15, 4),
    ma_60                       DECIMAL(15, 4),
    turnover_rate               DECIMAL(10, 4),
    amount_ratio                DECIMAL(10, 4),
    data_source                 VARCHAR(20) DEFAULT 'calc',
    jnl_plan_id                 INTEGER,
    jnl_step_id                 INTEGER,
    created_at                  TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (asset_id, trade_date)
);

-- ============================================================================
-- 7. 可选表（需要付费数据源）
-- ============================================================================

DROP TABLE IF EXISTS fin_consensus CASCADE;
CREATE TABLE fin_consensus (
    asset_id                    VARCHAR(20) NOT NULL,
    report_date                 DATE NOT NULL,
    consensus_date              DATE NOT NULL,
    revenue_mean                DECIMAL(20, 2),
    revenue_median              DECIMAL(20, 2),
    revenue_min                 DECIMAL(20, 2),
    revenue_max                 DECIMAL(20, 2),
    revenue_std                 DECIMAL(20, 2),
    revenue_count               INTEGER,
    net_profit_mean             DECIMAL(20, 2),
    net_profit_median           DECIMAL(20, 2),
    net_profit_min              DECIMAL(20, 2),
    net_profit_max              DECIMAL(20, 2),
    net_profit_std              DECIMAL(20, 2),
    net_profit_count            INTEGER,
    eps_mean                    DECIMAL(15, 4),
    eps_median                  DECIMAL(15, 4),
    eps_min                     DECIMAL(15, 4),
    eps_max                     DECIMAL(15, 4),
    eps_count                   INTEGER,
    rating_mean                 DECIMAL(5, 2),
    rating_count                INTEGER,
    target_price_mean           DECIMAL(15, 4),
    target_price_median         DECIMAL(15, 4),
    target_price_min            DECIMAL(15, 4),
    target_price_max            DECIMAL(15, 4),
    target_price_count          INTEGER,
    revenue_surprise            DECIMAL(10, 4),
    net_profit_surprise         DECIMAL(10, 4),
    eps_surprise                DECIMAL(10, 4),
    data_source                 VARCHAR(20) DEFAULT 'wind',
    jnl_plan_id                 INTEGER,
    jnl_step_id                 INTEGER,
    created_at                  TIMESTAMP DEFAULT NOW(),
    updated_at                  TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (asset_id, report_date, consensus_date)
);

DROP TABLE IF EXISTS dim_industry CASCADE;
CREATE TABLE dim_industry (
    asset_id                    VARCHAR(20) NOT NULL,
    industry_code               VARCHAR(20) NOT NULL,
    industry_name               VARCHAR(100) NOT NULL,
    industry_level              SMALLINT DEFAULT 1,
    industry_standard           VARCHAR(20) DEFAULT 'SW',
    is_current                  BOOLEAN DEFAULT TRUE,
    change_date                 DATE,
    data_source                 VARCHAR(20) DEFAULT 'tushare',
    created_at                  TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (asset_id, industry_code, industry_standard)
);

DROP TABLE IF EXISTS dim_concept CASCADE;
CREATE TABLE dim_concept (
    asset_id                    VARCHAR(20) NOT NULL,
    concept_code                VARCHAR(20) NOT NULL,
    concept_name                VARCHAR(100) NOT NULL,
    is_current                  BOOLEAN DEFAULT TRUE,
    enter_date                  DATE,
    exit_date                   DATE,
    data_source                 VARCHAR(20) DEFAULT 'tushare',
    created_at                  TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (asset_id, concept_code)
);

DROP TABLE IF EXISTS hold_north CASCADE;
CREATE TABLE hold_north (
    asset_id                    VARCHAR(20) NOT NULL,
    trade_date                  DATE NOT NULL,
    hold_volume                 BIGINT,
    hold_value                  DECIMAL(20, 2),
    hold_ratio                  DECIMAL(10, 4),
    hold_change                 BIGINT,
    data_source                 VARCHAR(20) DEFAULT 'tushare',
    created_at                  TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (asset_id, trade_date)
);

-- ============================================================================
-- 8. 索引
-- ============================================================================

-- 基本信息表索引
CREATE INDEX idx_asset_market ON base_asset (asset_type, market);
CREATE INDEX idx_asset_industry ON base_asset (industry);
CREATE INDEX idx_asset_category ON base_asset (category);
CREATE INDEX idx_asset_underlying_index ON base_asset (underlying_index);

-- 行情信息表索引
CREATE INDEX idx_bar_daily_date_asset ON bar_daily (trade_date DESC, asset_id);
CREATE INDEX idx_bar_daily_close_cover ON bar_daily (asset_id, trade_date DESC) INCLUDE (close, volume);
CREATE INDEX idx_bar_minute_asset_time ON bar_minute (asset_id, trade_time DESC);
CREATE INDEX idx_bar_period_asset_date ON bar_period (asset_id, period_date DESC);
CREATE INDEX idx_adj_factor_asset ON bar_adj_factor_daily (asset_id, ex_date DESC);
CREATE INDEX idx_daily_indicator_trade_date ON bar_daily_indicator (trade_date DESC, asset_id);
CREATE INDEX idx_daily_indicator_pe ON bar_daily_indicator (trade_date DESC, pe_ttm DESC);
CREATE INDEX idx_daily_indicator_pb ON bar_daily_indicator (trade_date DESC, pb DESC);
CREATE INDEX idx_daily_indicator_mv ON bar_daily_indicator (trade_date DESC, total_mv DESC);

-- 财务信息表索引
CREATE INDEX idx_income_stmt_net_profit ON fin_income_stmt (report_date DESC, net_profit_parent DESC);
CREATE INDEX idx_balance_sheet_total_assets ON fin_balance_sheet (report_date DESC, total_assets DESC);
CREATE INDEX idx_cash_flow_operating ON fin_cash_flow_stmt (report_date DESC, net_cash_from_operating DESC);
CREATE INDEX idx_indicator_roe ON fin_indicator (report_date DESC, roe DESC);
CREATE INDEX idx_indicator_netprofit_margin ON fin_indicator (report_date DESC, netprofit_margin DESC);
CREATE INDEX idx_forecast_ann_date ON fin_forecast (announcement_date DESC, asset_id);
CREATE INDEX idx_forecast_type ON fin_forecast (report_date, forecast_type);
CREATE INDEX idx_express_report_date ON fin_express (report_date DESC, asset_id);

-- 量化因子表索引
CREATE INDEX idx_factor_daily_mom ON factor_daily (trade_date DESC, mom_1m DESC);
CREATE INDEX idx_factor_daily_pe ON factor_daily (trade_date DESC, pe_ttm DESC);
CREATE INDEX idx_factor_daily_roe ON factor_daily (trade_date DESC, roe_ttm DESC);

-- 可选表索引
CREATE INDEX idx_consensus_report_date ON fin_consensus (report_date DESC, asset_id);
CREATE INDEX idx_consensus_surprise ON fin_consensus (report_date DESC, net_profit_surprise DESC);
CREATE INDEX idx_industry_asset ON dim_industry (asset_id, is_current);
CREATE INDEX idx_industry_code ON dim_industry (industry_code, industry_level);
CREATE INDEX idx_industry_current ON dim_industry (industry_code) WHERE is_current = true;
CREATE INDEX idx_concept_current ON dim_concept (concept_code) WHERE is_current = true;
CREATE INDEX idx_concept_asset ON dim_concept (asset_id, is_current);
CREATE INDEX idx_concept_code ON dim_concept (concept_code);
CREATE INDEX idx_hold_north_trade_date ON hold_north (trade_date DESC, asset_id);
CREATE INDEX idx_hold_north_ratio ON hold_north (trade_date DESC, hold_ratio DESC);

-- 采集日志表索引
CREATE INDEX idx_jnl_plan_status ON jnl_plan (status);
CREATE INDEX idx_jnl_plan_name ON jnl_plan (name);
CREATE INDEX idx_jnl_timeline_plan ON jnl_timeline_period (plan_id, status);
CREATE INDEX idx_jnl_code_plan ON jnl_code_period (plan_id, status);
CREATE INDEX idx_jnl_code_min_plan ON jnl_code_min (plan_id, status);

-- ============================================================================
-- 9. TimescaleDB 超表配置
-- ============================================================================

-- 行情数据超表
SELECT create_hypertable('bar_daily', 'trade_date',
    chunk_time_interval => INTERVAL '1 month',
    if_not_exists => TRUE);

SELECT add_dimension('bar_daily', 'asset_id',
    number_partitions => 16,
    if_not_exists => TRUE);

ALTER TABLE bar_daily SET (
    timescaledb.compress,
    timescaledb.compress_segmentby = 'asset_id'
);

SELECT add_compression_policy('bar_daily', INTERVAL '90 days');
SELECT add_retention_policy('bar_daily', INTERVAL '10 years');

-- 日频指标超表
SELECT create_hypertable('bar_daily_indicator', 'trade_date',
    chunk_time_interval => INTERVAL '1 month',
    if_not_exists => TRUE);

ALTER TABLE bar_daily_indicator SET (timescaledb.compress);
SELECT add_compression_policy('bar_daily_indicator', INTERVAL '90 days');

-- 财务数据超表
SELECT create_hypertable('fin_income_stmt', 'report_date',
    chunk_time_interval => INTERVAL '3 month',
    if_not_exists => TRUE);

SELECT create_hypertable('fin_balance_sheet', 'report_date',
    chunk_time_interval => INTERVAL '3 month',
    if_not_exists => TRUE);

SELECT create_hypertable('fin_cash_flow_stmt', 'report_date',
    chunk_time_interval => INTERVAL '3 month',
    if_not_exists => TRUE);

SELECT create_hypertable('fin_indicator', 'report_date',
    chunk_time_interval => INTERVAL '3 month',
    if_not_exists => TRUE);

ALTER TABLE fin_income_stmt SET (timescaledb.compress);
ALTER TABLE fin_balance_sheet SET (timescaledb.compress);
ALTER TABLE fin_cash_flow_stmt SET (timescaledb.compress);
ALTER TABLE fin_indicator SET (timescaledb.compress);

SELECT add_compression_policy('fin_income_stmt', INTERVAL '1 year');
SELECT add_compression_policy('fin_balance_sheet', INTERVAL '1 year');
SELECT add_compression_policy('fin_cash_flow_stmt', INTERVAL '1 year');
SELECT add_compression_policy('fin_indicator', INTERVAL '1 year');

-- ============================================================================
-- 10. 物化视图
-- ============================================================================

-- 周线聚合（连续聚合）
CREATE MATERIALIZED VIEW bar_weekly_agg
WITH (timescaledb.continuous) AS
SELECT
    asset_id,
    time_bucket('7 days', trade_date) AS bucket,
    first(open, trade_date) AS open,
    max(high) AS high,
    min(low) AS low,
    last(close, trade_date) AS close,
    sum(volume) AS volume,
    sum(turnover) AS turnover
FROM bar_daily
GROUP BY asset_id, bucket;

-- 月线聚合（连续聚合）
CREATE MATERIALIZED VIEW bar_monthly_agg
WITH (timescaledb.continuous) AS
SELECT
    asset_id,
    time_bucket('1 month', trade_date) AS bucket,
    first(open, trade_date) AS open,
    max(high) AS high,
    min(low) AS low,
    last(close, trade_date) AS close,
    sum(volume) AS volume
FROM bar_daily
GROUP BY asset_id, bucket;

-- 最新日频指标
CREATE MATERIALIZED VIEW mv_latest_daily_indicator AS
SELECT DISTINCT ON (asset_id)
    asset_id,
    trade_date,
    pe_ttm,
    pb,
    total_mv
FROM bar_daily_indicator
ORDER BY asset_id, trade_date DESC;

CREATE UNIQUE INDEX ON mv_latest_daily_indicator (asset_id);

-- 最新财务指标
CREATE MATERIALIZED VIEW mv_latest_fin_indicator AS
SELECT DISTINCT ON (asset_id)
    asset_id,
    report_date,
    roe,
    netprofit_margin,
    grossprofit_margin,
    debt_to_assets,
    current_ratio
FROM fin_indicator
ORDER BY asset_id, report_date DESC;

CREATE UNIQUE INDEX ON mv_latest_fin_indicator (asset_id);

-- 行情统计
CREATE MATERIALIZED VIEW bar_daily_stats AS
SELECT
    asset_id,
    trade_date,
    close,
    close / LAG(close) OVER (PARTITION BY asset_id ORDER BY trade_date) - 1 AS daily_return,
    AVG(close) OVER (PARTITION BY asset_id ORDER BY trade_date ROWS 20 PRECEDING) AS ma20,
    AVG(close) OVER (PARTITION BY asset_id ORDER BY trade_date ROWS 60 PRECEDING) AS ma60
FROM bar_daily;

-- ============================================================================
-- 11. 维护函数
-- ============================================================================

-- 自动创建未来分区
CREATE OR REPLACE FUNCTION create_future_chunks()
RETURNS void AS $$
BEGIN
    PERFORM create_hypertable('bar_daily', 'trade_date',
        chunk_time_interval => INTERVAL '1 month',
        if_not_exists => TRUE);
    
    PERFORM create_hypertable('fin_income_stmt', 'report_date',
        chunk_time_interval => INTERVAL '3 month',
        if_not_exists => TRUE);
END;
$$ LANGUAGE plpgsql;

-- 定期清理旧数据
CREATE OR REPLACE FUNCTION cleanup_old_data()
RETURNS void AS $$
BEGIN
    DELETE FROM bar_daily WHERE trade_date < CURRENT_DATE - INTERVAL '10 years';
END;
$$ LANGUAGE plpgsql;

-- ============================================================================
-- 12. 监控视图
-- ============================================================================

-- Chunk 状态监控
CREATE VIEW v_chunk_status AS
SELECT
    hypertable_name,
    chunk_name,
    range_start,
    range_end,
    is_compressed,
    total_bytes,
    compressed_bytes
FROM timescaledb_information.chunks
ORDER BY hypertable_name, range_start;

-- 压缩统计监控
CREATE VIEW v_compression_stats AS
SELECT
    hypertable_name,
    SUM(total_bytes) AS total_bytes,
    SUM(compressed_bytes) AS compressed_bytes,
    ROUND(100.0 * SUM(compressed_bytes) / NULLIF(SUM(total_bytes), 0), 2) AS compression_ratio
FROM timescaledb_information.compressed_chunk_stats
GROUP BY hypertable_name;

-- ============================================================================
-- 完成
-- ============================================================================

-- 表数量：33 张
-- 索引数量：39 个（不含主键）
-- 物化视图：5 个
-- 函数：2 个
-- 监控视图：2 个

-- 执行完成后请验证：
-- \dt  - 查看所有表
-- \di  - 查看所有索引
-- \dm  - 查看所有物化视图
-- \df  - 查看所有函数
