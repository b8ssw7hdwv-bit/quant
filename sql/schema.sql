-- 统一表结构定义（基于设计文档）
-- 执行: psql -U martin -d quant -f schema.sql

-- 3.1 字典表：交易所
DROP TABLE IF EXISTS dict_exchange;
CREATE TABLE dict_exchange (
    exchange_code VARCHAR(10) PRIMARY KEY,
    exchange_name VARCHAR(50) NOT NULL,
    region_code VARCHAR(10),
    currency VARCHAR(10) DEFAULT 'CNY',
    timezone VARCHAR(50),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW()
);

INSERT INTO dict_exchange (exchange_code, exchange_name, region_code, currency, timezone) VALUES
('SSE', '上海证券交易所', 'CN', 'CNY', 'Asia/Shanghai'),
('SZSE', '深圳证券交易所', 'CN', 'CNY', 'Asia/Shanghai'),
('BSE', '北京证券交易所', 'CN', 'CNY', 'Asia/Shanghai'),
('HKEX', '香港证券交易所', 'HK', 'HKD', 'Asia/Hong_Kong'),
('OTH', '其他', NULL, NULL, NULL);

-- 3.2 字典表：市场
DROP TABLE IF EXISTS dict_market;
CREATE TABLE dict_market (
    market_code VARCHAR(20) PRIMARY KEY,
    market_name VARCHAR(50) NOT NULL,
    market_type VARCHAR(10),
    description VARCHAR(100),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW()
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
('MSCI', 'MSCI指数', '指数', 'MSCI指数'),
('CNI', '中证指数', '指数', '中证指数'),
('SW', '申万指数', '指数', '申万宏源指数'),
('OTH', '其他', NULL, '其他');

-- 3.3 字典表：指数发布商
DROP TABLE IF EXISTS dict_publisher;
CREATE TABLE dict_publisher (
    publisher_code VARCHAR(50) PRIMARY KEY,
    publisher_name VARCHAR(100) NOT NULL,
    publisher_fullname VARCHAR(200),
    description VARCHAR(200),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW()
);

INSERT INTO dict_publisher (publisher_code, publisher_name, publisher_fullname, description) VALUES
('中证指数有限公司', '中证指数', '中证指数有限公司', '中证指数'),
('上海证券交易所', '上证', '上海证券交易所', '上证指数'),
('深圳证券交易所', '深证', '深圳证券交易所', '深证指数'),
('长江证券股份有限公司', '长江', '长江证券股份有限公司', '长江指数'),
('申银万国指数', '申万', '申银万国证券研究所', '申万指数'),
('巨潮公司', '巨潮', '巨潮资讯网', '巨潮指数'),
('MSCI指数', 'MSCI', 'MSCI指数', 'MSCI指数'),
('新华指数', '新华', '新华指数有限公司', '新华指数'),
('中国国际金融股份有限公司', '中金', '中国国际金融股份有限公司', '中金指数'),
('中国年金指数有限公司', '年金', '中国年金指数有限公司', '年金指数'),
('标准普尔公司', '标普', '标准普尔公司', '标普指数'),
('FTSE', '富时', '富时罗素指数', '富时指数'),
('北京证券交易所', '北证', '北京证券交易所', '北证指数'),
('OTH', '其他', '其他', '其他发布商');

-- 3.4 字典表：指数类别
DROP TABLE IF EXISTS dict_index_category;
CREATE TABLE dict_index_category (
    category_code VARCHAR(50) PRIMARY KEY,
    category_name VARCHAR(100) NOT NULL,
    description VARCHAR(200),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW()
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

-- 3.5 字典表：上市状态
DROP TABLE IF EXISTS dict_list_status;
CREATE TABLE dict_list_status (
    list_status CHAR(1) PRIMARY KEY,
    status_name VARCHAR(20) NOT NULL,
    description VARCHAR(100),
    sort_order INTEGER DEFAULT 0,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW()
);

INSERT INTO dict_list_status (list_status, status_name, description, sort_order) VALUES
('L', '上市', '正常上市交易', 1),
('P', '停牌', '暂停交易', 2),
('D', '退市', '已退市', 3),
('G', '退市整理', '退市整理期', 4);

-- 3.6 字典表：沪深港通
DROP TABLE IF EXISTS dict_is_hs;
CREATE TABLE dict_is_hs (
    is_hs CHAR(1) PRIMARY KEY,
    hs_name VARCHAR(20) NOT NULL,
    description VARCHAR(100),
    sort_order INTEGER DEFAULT 0,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW()
);

INSERT INTO dict_is_hs (is_hs, hs_name, description, sort_order) VALUES
('N', '否', '非沪深港通标的', 1),
('H', '沪港通', '沪港通标的', 2),
('S', '深港通', '深港通标的', 3);

-- 3.7 字典表：复权类型
DROP TABLE IF EXISTS dict_adj_type;
CREATE TABLE dict_adj_type (
    adj_type CHAR(1) PRIMARY KEY,
    adj_name VARCHAR(20) NOT NULL,
    description VARCHAR(100),
    sort_order INTEGER DEFAULT 0,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW()
);

INSERT INTO dict_adj_type (adj_type, adj_name, description, sort_order) VALUES
('1', '后复权', '按最新价格复权', 1),
('2', '前复权', '按历史价格复权', 2),
('3', '不复权', '原始价格', 3);

-- 3.8 字典表：指数权重规则
DROP TABLE IF EXISTS dict_weight_rule;
CREATE TABLE dict_weight_rule (
    weight_rule VARCHAR(20) PRIMARY KEY,
    rule_name VARCHAR(50) NOT NULL,
    description VARCHAR(100),
    sort_order INTEGER DEFAULT 0,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW()
);

INSERT INTO dict_weight_rule (weight_rule, rule_name, description, sort_order) VALUES
('自由流通股本', '自由流通股本', '按自由流通股本加权', 1),
('总股本', '总股本', '按总股本加权', 2),
('等权重', '等权重', '等权重计算', 3),
('分级靠档3', '分级靠档', '分级靠档规则', 4),
('OTH', '其他', '其他规则', 99);

-- 3.9 字典表：主体企业类型
DROP TABLE IF EXISTS dict_act_ent_type;
CREATE TABLE dict_act_ent_type (
    act_ent_type VARCHAR(20) PRIMARY KEY,
    ent_type_name VARCHAR(50) NOT NULL,
    description VARCHAR(100),
    sort_order INTEGER DEFAULT 0,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW()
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

-- 3.5 基础表：股票信息
DROP TABLE IF EXISTS base_stock;
CREATE TABLE base_stock (
    code VARCHAR(20) PRIMARY KEY,
    symbol VARCHAR(10) NOT NULL,
    name VARCHAR(100) NOT NULL,
    fullname VARCHAR(200),
    area VARCHAR(50),
    industry VARCHAR(100),
    enname VARCHAR(100),
    cnspell VARCHAR(20),
    market VARCHAR(20),
    exchange_code VARCHAR(10),
    curr_type VARCHAR(10) DEFAULT 'CNY',
    list_status CHAR(1) DEFAULT 'L',
    list_date DATE,
    delist_date DATE,
    is_hs CHAR(1) DEFAULT 'N',
    act_name VARCHAR(100),
    act_ent_type VARCHAR(20),
    trade_status INTEGER DEFAULT 1,
    code_name VARCHAR(100),
    match_flag INTEGER DEFAULT 0,
    data_source VARCHAR(20) DEFAULT 'tushare',
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    CONSTRAINT fk_stock_market FOREIGN KEY (market) REFERENCES dict_market(market_code),
    CONSTRAINT fk_stock_exchange FOREIGN KEY (exchange_code) REFERENCES dict_exchange(exchange_code),
    CONSTRAINT fk_stock_list_status FOREIGN KEY (list_status) REFERENCES dict_list_status(list_status),
    CONSTRAINT fk_stock_hs FOREIGN KEY (is_hs) REFERENCES dict_is_hs(is_hs),
    CONSTRAINT fk_stock_ent_type FOREIGN KEY (act_ent_type) REFERENCES dict_act_ent_type(act_ent_type)
);

-- 3.6 基础表：指数信息
DROP TABLE IF EXISTS base_index;
CREATE TABLE base_index (
    code VARCHAR(20) PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    fullname VARCHAR(200),
    market VARCHAR(20),
    publisher VARCHAR(100),
    index_type VARCHAR(50),
    category VARCHAR(50),
    base_date DATE,
    base_point DECIMAL(20, 2),
    list_date DATE,
    weight_rule VARCHAR(50),
    description TEXT,
    exp_date DATE,
    trade_status INTEGER DEFAULT 1,
    code_name VARCHAR(100),
    match_flag INTEGER DEFAULT 0,
    data_source VARCHAR(20) DEFAULT 'tushare',
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    CONSTRAINT fk_index_market FOREIGN KEY (market) REFERENCES dict_market(market_code),
    CONSTRAINT fk_index_publisher FOREIGN KEY (publisher) REFERENCES dict_publisher(publisher_code),
    CONSTRAINT fk_index_category FOREIGN KEY (category) REFERENCES dict_index_category(category_code),
    CONSTRAINT fk_index_weight_rule FOREIGN KEY (weight_rule) REFERENCES dict_weight_rule(weight_rule)
);

-- 3.7 基础表：ETF信息
DROP TABLE IF EXISTS base_etf;
CREATE TABLE base_etf (
    code VARCHAR(20) PRIMARY KEY,
    trade_status INTEGER DEFAULT 1,
    code_name VARCHAR(100) NOT NULL,
    data_source VARCHAR(20) DEFAULT 'baostock',
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_base_etf_name ON base_etf(code_name);


-- 3.6 时序表：日线行情 (t_daily_bar)
DROP TABLE IF EXISTS t_daily_bar;
CREATE TABLE t_daily_bar (
    trade_date DATE NOT NULL,
    stock_code VARCHAR(20) NOT NULL,
    open_price DECIMAL(15, 4),
    high_price DECIMAL(15, 4),
    low_price DECIMAL(15, 4),
    close_price DECIMAL(15, 4),
    volume_qty BIGINT,
    turnover_amt DECIMAL(20, 2),
    pre_close_price DECIMAL(15, 4),
    change_price DECIMAL(15, 4),
    change_pct DECIMAL(10, 4),
    turnover_rate DECIMAL(10, 4),
    adj_type CHAR(1) DEFAULT '3',
    is_st BOOLEAN DEFAULT FALSE,
    is_suspended BOOLEAN DEFAULT FALSE,
    data_source VARCHAR(20) NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (trade_date, stock_code)
);

CREATE INDEX idx_daily_bar_stock ON t_daily_bar(stock_code, trade_date DESC);

-- 3.7 时序表：指数日线行情 (t_daily_index)
DROP TABLE IF EXISTS t_daily_index;
CREATE TABLE t_daily_index (
    trade_date DATE NOT NULL,
    index_code VARCHAR(20) NOT NULL,
    open_price DECIMAL(15, 4),
    high_price DECIMAL(15, 4),
    low_price DECIMAL(15, 4),
    close_price DECIMAL(15, 4),
    pre_close_price DECIMAL(15, 4),
    change_price DECIMAL(15, 4),
    change_pct DECIMAL(10, 4),
    volume_qty BIGINT,
    turnover_amt DECIMAL(20, 2),
    turnover_rate DECIMAL(10, 4),
    adj_type CHAR(1) DEFAULT '3',
    is_st BOOLEAN DEFAULT FALSE,
    is_suspended BOOLEAN DEFAULT FALSE,
    data_source VARCHAR(20) NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (trade_date, index_code)
);

CREATE INDEX idx_daily_index_code ON t_daily_index(index_code, trade_date DESC);

-- 3.8 时序表：每日指标 (t_daily_indicator)
DROP TABLE IF EXISTS t_daily_indicator;
CREATE TABLE t_daily_indicator (
    trade_date DATE NOT NULL,
    stock_code VARCHAR(20) NOT NULL,
    close_price DECIMAL(15, 4),
    turnover_rate DECIMAL(10, 4),
    turnover_rate_f DECIMAL(10, 4),
    volume_ratio DECIMAL(10, 4),
    pe DECIMAL(15, 4),
    pe_ttm DECIMAL(15, 4),
    pb_ratio DECIMAL(15, 4),
    ps DECIMAL(15, 4),
    ps_ttm DECIMAL(15, 4),
    dv_ratio DECIMAL(15, 4),
    dv_ttm DECIMAL(15, 4),
    pcf_ncf_ttm DECIMAL(15, 4),
    total_share DECIMAL(20, 2),
    float_share DECIMAL(20, 2),
    free_share DECIMAL(20, 2),
    total_mv DECIMAL(20, 2),
    circ_mv DECIMAL(20, 2),
    data_source VARCHAR(20) NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (trade_date, stock_code)
);

CREATE INDEX idx_daily_indicator_stock ON t_daily_indicator(stock_code, trade_date DESC);

-- 3.9 时序表：复权因子 (t_adj_factor)
DROP TABLE IF EXISTS t_adj_factor;
CREATE TABLE t_adj_factor (
    trade_date DATE NOT NULL,
    stock_code VARCHAR(20) NOT NULL,
    adj_factor DECIMAL(18, 8),
    adj_type CHAR(1) NOT NULL,
    data_source VARCHAR(20) NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (trade_date, stock_code, adj_type)
);

CREATE INDEX idx_adj_factor_stock ON t_adj_factor(stock_code, trade_date DESC);

-- 3.10 时序表：交易日历 (t_trading_calendar)
DROP TABLE IF EXISTS t_trading_calendar;
CREATE TABLE t_trading_calendar (
    cal_date DATE NOT NULL,
    is_trading_day BOOLEAN DEFAULT FALSE,
    is_weekend BOOLEAN DEFAULT FALSE,
    is_holiday BOOLEAN DEFAULT FALSE,
    holiday_name VARCHAR(100),
    created_at TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (cal_date, exchange_code)
);

CREATE INDEX idx_trading_calendar ON t_trading_calendar(cal_date);

-- 3.11 财务表：利润表 (f_income)
DROP TABLE IF EXISTS f_income;
CREATE TABLE f_income (
    id SERIAL PRIMARY KEY,
    stock_code VARCHAR(20) NOT NULL,
    end_date DATE NOT NULL,
    report_type INTEGER DEFAULT 1,
    comp_type INTEGER,
    total_revenue DECIMAL(20, 2),
    interest_income DECIMAL(20, 2),
    operating_profit DECIMAL(20, 2),
    total_profit DECIMAL(20, 2),
    income_tax DECIMAL(20, 2),
    net_profit DECIMAL(20, 2),
    minority_income DECIMAL(20, 2),
    basic_eps DECIMAL(15, 4),
    diluted_eps DECIMAL(15, 4),
    total_cogs DECIMAL(20, 2),
    operating_cost DECIMAL(20, 2),
    sales_sg DECIMAL(20, 2),
    management_exp DECIMAL(20, 2),
    financial_exp DECIMAL(20, 2),
    assets_impairment_loss DECIMAL(20, 2),
    operating_income DECIMAL(20, 2),
    net_income DECIMAL(20, 2),
    data_source VARCHAR(20) NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(stock_code, end_date, report_type)
);

CREATE INDEX idx_f_income_stock ON f_income(stock_code, end_date DESC);
CREATE INDEX idx_f_income_report ON f_income(end_date, report_type);

-- 3.12 财务表：资产负债表 (f_balance_sheet)
DROP TABLE IF EXISTS f_balance_sheet;
CREATE TABLE f_balance_sheet (
    id SERIAL PRIMARY KEY,
    stock_code VARCHAR(20) NOT NULL,
    end_date DATE NOT NULL,
    report_type INTEGER DEFAULT 1,
    comp_type INTEGER,
    total_assets DECIMAL(20, 2),
    liab_deferred_tax DECIMAL(20, 2),
    total_liab DECIMAL(20, 2),
    total_equity DECIMAL(20, 2),
    cash DECIMAL(20, 2),
    tradable_fi_assets DECIMAL(20, 2),
    accounts_receivable DECIMAL(20, 2),
    inventory DECIMAL(20, 2),
    other_current_assets DECIMAL(20, 2),
    long_term_assets DECIMAL(20, 2),
    short_term_loan DECIMAL(20, 2),
    accounts_payable DECIMAL(20, 2),
    other_current_liab DECIMAL(20, 2),
    long_term_loan DECIMAL(20, 2),
    bonds_payable DECIMAL(20, 2),
    data_source VARCHAR(20) NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(stock_code, end_date, report_type)
);

CREATE INDEX idx_f_balance_sheet_stock ON f_balance_sheet(stock_code, end_date DESC);
CREATE INDEX idx_f_balance_sheet_report ON f_balance_sheet(end_date, report_type);

-- 3.13 财务表：现金流量表 (f_cashflow)
DROP TABLE IF EXISTS f_cashflow;
CREATE TABLE f_cashflow (
    id SERIAL PRIMARY KEY,
    stock_code VARCHAR(20) NOT NULL,
    end_date DATE NOT NULL,
    report_type INTEGER DEFAULT 1,
    comp_type INTEGER,
    cfo DECIMAL(20, 2),
    cfo_yoy DECIMAL(15, 4),
    cfi DECIMAL(20, 2),
    cfi_yoy DECIMAL(15, 4),
    cff DECIMAL(20, 2),
    cff_yoy DECIMAL(15, 4),
    net_cashflow DECIMAL(20, 2),
    net_cashflow_yoy DECIMAL(15, 4),
    data_source VARCHAR(20) NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(stock_code, end_date, report_type)
);

CREATE INDEX idx_f_cashflow_stock ON f_cashflow(stock_code, end_date DESC);
CREATE INDEX idx_f_cashflow_report ON f_cashflow(end_date, report_type);

-- 3.14 财务表：财务指标 (f_fina_indicator)
DROP TABLE IF EXISTS f_fina_indicator;
CREATE TABLE f_fina_indicator (
    id SERIAL PRIMARY KEY,
    stock_code VARCHAR(20) NOT NULL,
    end_date DATE NOT NULL,
    roe DECIMAL(15, 4),
    roe_yearly DECIMAL(15, 4),
    netprofit_margin DECIMAL(15, 4),
    grossprofit_margin DECIMAL(15, 4),
    expense_ratio DECIMAL(15, 4),
    asset_turnover DECIMAL(15, 4),
    operating_income_growth DECIMAL(15, 4),
    net_profit_growth DECIMAL(15, 4),
    total_assets_growth DECIMAL(15, 4),
    current_ratio DECIMAL(15, 4),
    quick_ratio DECIMAL(15, 4),
    debt_to_assets DECIMAL(15, 4),
    debt_to_equit DECIMAL(15, 4),
    interest_cover DECIMAL(15, 4),
    data_source VARCHAR(20) NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(stock_code, end_date)
);

CREATE INDEX idx_f_fina_indicator_stock ON f_fina_indicator(stock_code, end_date DESC);



-- APScheduler jobs表
DROP TABLE IF EXISTS apscheduler_jobs;
CREATE TABLE apscheduler_jobs (
    id VARCHAR(191) PRIMARY KEY,
    next_run_time DOUBLE PRECISION,
    job_state BYTEA NOT NULL
);

CREATE INDEX idx_apscheduler_jobs_next_run_time ON apscheduler_jobs(next_run_time);


-- 4.1 jnl_plan - 采集计划
DROP TABLE IF EXISTS jnl_plan;
CREATE TABLE jnl_plan (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,              -- 采集任务名称
    source VARCHAR(20) NOT NULL,             -- 数据源: tushare/baostock
    business_type VARCHAR(20) NOT NULL,      -- 业务类型：行情/估值/利润/资产负债/现金流量/经营/成长/杜邦/业绩预报/业绩快报
    matching_strategy VARCHAR(20) NOT NULL,  -- 策略匹配方式：timeline/code
    code_pattern VARCHAR(100),               -- 股票代码模式
    trade_date_pattern VARCHAR(50),          -- 交易日模式
    timeline_cut_strategy VARCHAR(10),       -- 1m/5m/15m/30m/60m/120m/day/week/month/quarter/year

    status VARCHAR(20) DEFAULT 'initializing',-- initializing/running/finished
    created_at TIMESTAMP DEFAULT NOW(),       -- 记录创建时间
    started_at TIMESTAMP,                    -- 批量插入完日志表时更新
    finished_at TIMESTAMP,                   -- 完成时更新
    
    UNIQUE(business_type, source, code_pattern, trade_date_pattern, timeline_cut_strategy)
);

CREATE INDEX idx_jnl_plan_status ON jnl_plan(status);
CREATE INDEX idx_jnl_plan_name ON jnl_plan(name);

-- 4.2 jnl_timeline_period - 时间线采集（日/周/月/季/年周期）
DROP TABLE IF EXISTS jnl_timeline_period;
CREATE TABLE jnl_timeline_period (
    id SERIAL PRIMARY KEY,
    plan_id INTEGER NOT NULL,                -- 执行计划ID
    period CHAR(1) NOT NULL,                 -- 周期标识：D/W/M/Q/Y
    timeline_date DATE NOT NULL,             -- 周期最后一个交易日
    status VARCHAR(20) DEFAULT 'pending',   -- pending/processing/done/error
    record_read INTEGER DEFAULT 0,           -- Reader完成时更新
    record_write INTEGER DEFAULT 0,          -- Writer完成时更新
    record_fail INTEGER DEFAULT 0,           -- Writer失败时更新
    csv_file_path VARCHAR(125),             -- Reader加载的文件路径   
    created_at TIMESTAMP DEFAULT NOW(),     -- jnl_plan创建时批量插入时间    
    started_at TIMESTAMP,                   -- Reader调用beginStep时更新
    finished_at TIMESTAMP,                  -- Writer调用done时更新
    error_msg TEXT,                          -- Writer失败时记录
    try_count INTEGER DEFAULT 0,            -- 尝试次数
    
    CONSTRAINT fk_timeline_period_plan FOREIGN KEY (plan_id) REFERENCES jnl_plan(id)
);

CREATE INDEX idx_jnl_timeline_period_plan ON jnl_timeline_period(plan_id);
CREATE INDEX idx_jnl_timeline_period_status ON jnl_timeline_period(status);
CREATE UNIQUE INDEX idx_jnl_timeline_period_unique ON jnl_timeline_period(plan_id, period, timeline_date);

-- 4.3 jnl_code_period - 编码采集（周期）
DROP TABLE IF EXISTS jnl_code_period;
CREATE TABLE jnl_code_period (
    id SERIAL PRIMARY KEY,                   
    plan_id INTEGER NOT NULL,                -- 执行计划ID
    code VARCHAR(20) NOT NULL,               -- 股票代码
    period CHAR(1) NOT NULL,                -- 周期标识：D/W/M/Q/Y
    timeline_start DATE NOT NULL,            -- 采集区间开始日期
    timeline_end DATE NOT NULL,             -- 采集区间结束日期
    status VARCHAR(20) DEFAULT 'pending',  -- pending/processing/done/error
    record_read INTEGER DEFAULT 0,           -- Reader完成时更新
    record_write INTEGER DEFAULT 0,          -- Writer完成时更新
    record_fail INTEGER DEFAULT 0,          -- Writer失败时更新
    csv_file_path VARCHAR(125),              -- Reader加载的文件路径       
    created_at TIMESTAMP DEFAULT NOW(),     -- jnl_plan创建时批量插入时间
    started_at TIMESTAMP,                   -- Reader调用beginStep时更新
    finished_at TIMESTAMP,                  -- Writer调用done时更新
    error_msg TEXT,                          -- Writer失败时记录
    try_count INTEGER DEFAULT 0,             -- 尝试次数
    
    CONSTRAINT fk_code_period_plan FOREIGN KEY (plan_id) REFERENCES jnl_plan(id)
);

CREATE INDEX idx_jnl_code_period_plan ON jnl_code_period(plan_id);
CREATE INDEX idx_jnl_code_period_status ON jnl_code_period(status);
CREATE UNIQUE INDEX idx_jnl_code_period_unique ON jnl_code_period(plan_id, code, period, timeline_start, timeline_end);

-- 4.4 jnl_code_min - 编码采集（分钟）
DROP TABLE IF EXISTS jnl_code_min;
CREATE TABLE jnl_code_min (
    id SERIAL PRIMARY KEY,
    plan_id INTEGER NOT NULL,                -- 执行计划ID
    code VARCHAR(20) NOT NULL,               -- 股票代码
    freq INTEGER NOT NULL,                   -- 分钟频度（1/5/15/30/60/120）
    timeline_start DATE NOT NULL,            -- 采集区间开始日期
    timeline_end DATE NOT NULL,              -- 采集区间结束日期
    status VARCHAR(20) DEFAULT 'pending',   -- pending/processing/done/error
    record_read INTEGER DEFAULT 0,           -- Reader完成时更新
    record_write INTEGER DEFAULT 0,          -- Writer完成时更新
    record_fail INTEGER DEFAULT 0,          -- Writer失败时更新
    csv_file_path VARCHAR(125),              -- Reader加载的文件路径       
    created_at TIMESTAMP DEFAULT NOW(),     -- jnl_plan创建时批量插入时间
    started_at TIMESTAMP,                    -- Reader调用beginStep时更新
    finished_at TIMESTAMP,                   -- Writer调用done时更新
    error_msg TEXT,                          -- Writer失败时记录
    try_count INTEGER DEFAULT 0,             -- 尝试次数
    
    CONSTRAINT fk_code_min_plan FOREIGN KEY (plan_id) REFERENCES jnl_plan(id)
);

CREATE INDEX idx_jnl_code_min_plan ON jnl_code_min(plan_id);
CREATE INDEX idx_jnl_code_min_status ON jnl_code_min(status);
CREATE UNIQUE INDEX idx_jnl_code_min_unique ON jnl_code_min(plan_id, code, freq, timeline_start, timeline_end);




-- 不要删除以下代码

COPY public.base_stock (
    code,
    symbol,
    name,
    area,
    industry,
    fullname,
    enname,
    cnspell,
    market,
    exchange_code,
    curr_type,
    list_status,
    list_date,
    delist_date,
    is_hs,
    act_name,
    act_ent_type,
    match_flag
)
FROM '/Users/martin/workspace/trae/quant/data/output/all_stock.csv'
WITH (
    FORMAT csv,
    HEADER true,
    DELIMITER ',',
    NULL ''
);

COPY public.t_trading_calendar (
    cal_date,
    is_trading_day
)
FROM '/Users/martin/workspace/trae/quant/data/input/trade_calendars.csv'
WITH (
    FORMAT csv,
    HEADER true,
    DELIMITER ',',
    NULL ''
);