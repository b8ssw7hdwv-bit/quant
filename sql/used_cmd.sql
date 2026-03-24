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