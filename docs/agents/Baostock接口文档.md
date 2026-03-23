# Baostock 接口文档

本文档详细记录 Baostock 提供的A股相关接口及其完整字段，来源于官方文档：<https://www.baostock.com/mainContent?file=pythonAPI.md>

***

## 一、基础信息

- **官网**: <https://www.baostock.com>
- **注册**: 无需注册，免费使用
- **数据质量**: ⭐⭐⭐⭐ (较高)
- **稳定性**: ⭐⭐⭐⭐ (官方维护)

***

## 二、接口概览

| 接口名称                                  | 功能          | 积分要求 |
| ------------------------------------- | ----------- | ---- |
| query\_stock\_basic                   | 证券基本资料      | 免费   |
| query\_all\_stock                     | 证券代码查询      | 免费   |
| query\_history\_k\_data\_plus         | 历史K线数据      | 免费   |
| query\_trade\_dates                   | 交易日查询       | 免费   |
| query\_dividend\_data                 | 除权除息信息      | 免费   |
| query\_adjust\_factor                 | 复权因子        | 免费   |
| query\_profit\_data                   | 季频盈利能力      | 免费   |
| query\_operation\_data                | 季频营运能力      | 免费   |
| query\_growth\_data                   | 季频成长能力      | 免费   |
| query\_balance\_data                  | 季频偿债能力      | 免费   |
| query\_cash\_flow\_data               | 季频现金流量      | 免费   |
| query\_dupont\_data                   | 季频杜邦指数      | 免费   |
| query\_performance\_express\_report   | 季频公司业绩快报    | 免费   |
| query\_forecast\_report               | 季频公司业绩预告    | 免费   |
| query\_stock\_industry                | 行业分类        | 免费   |
| query\_sz50\_stocks                   | 上证50成分股     | 免费   |
| query\_hs300\_stocks                  | 沪深300成分股    | 免费   |
| query\_zz500\_stocks                  | 中证500成分股    | 免费   |
| query\_deposit\_rate\_data            | 存款利率        | 免费   |
| query\_loan\_rate\_data               | 贷款利率        | 免费   |
| query\_required\_reserve\_ratio\_data | 存款准备金率      | 免费   |
| query\_money\_supply\_data\_month     | 货币供应量       | 免费   |
| query\_money\_supply\_data\_year      | 货币供应量(年底余额) | 免费   |

***

## 三、接口详细说明

### 3.1 登录与登出

**login()** - 登录系统

```python
import baostock as bs
lg = bs.login()
print('login respond error_code:'+lg.error_code)
print('login respond  error_msg:'+lg.error_msg)
```

返回信息：

- `error_code`: 错误代码，"0"表示成功
- `error_msg`: 错误信息

**logout()** - 登出系统

```python
bs.logout()
```

***

### 3.2 历史K线数据 (query\_history\_k\_data\_plus)

获取A股历史K线数据 (支持日线/周线/月线/分钟线)

**接口调用**:

```python
rs = bs.query_history_k_data_plus(
    code="sz.000001",
    fields="date,code,open,high,low,close,preclose,volume,amount,adjustflag,turn,tradestatus,pctChg,peTTM,pbMRQ,psTTM,pcfNcfTTM,isST",
    start_date='2024-01-01',
    end_date='2024-12-31',
    frequency="d",
    adjustflag="3"
)

data_list = []
while (rs.error_code == '0') & rs.next():
    data_list.append(rs.get_row_data())
df = pd.DataFrame(data_list, columns=rs.fields)
```

**输入参数**:

| 参数名         | 类型  | 必填 | 说明                         |
| ----------- | --- | -- | -------------------------- |
| code        | str | Y  | 股票代码 (sh.xxxxxx/sz.xxxxxx) |
| start\_date | str | Y  | 开始日期 (YYYY-MM-DD)          |
| end\_date   | str | Y  | 结束日期 (YYYY-MM-DD)          |
| frequency   | str | N  | 数据频率 (d:日线 w:周线 m:月线)      |
| adjustflag  | str | N  | 复权类型 (1:后复权 2:前复权 3:不复权)   |
| fields      | str | N  | 返回字段 (逗号分隔)                |

**日线指标参数**:

| 字段          | 类型    | 说明       | 精度/单位             | 算法说明                      |
| ----------- | ----- | -------- | ----------------- | ------------------------- |
| date        | str   | 交易所行情日期  | YYYY-MM-DD        | -                         |
| code        | str   | 证券代码     | sh.600000格式       | -                         |
| open        | float | 今开盘价格    | 小数点后4位，人民币元       | -                         |
| high        | float | 最高价      | 小数点后4位，人民币元       | -                         |
| low         | float | 最低价      | 小数点后4位，人民币元       | -                         |
| close       | float | 今收盘价     | 小数点后4位，人民币元       | -                         |
| preclose    | float | 昨日收盘价    | 小数点后4位，人民币元       | 见下方说明                     |
| volume      | float | 成交数量     | 股                 | -                         |
| amount      | float | 成交金额     | 小数点后4位，人民币元       | -                         |
| adjustflag  | str   | 复权状态     | 1:后复权 2:前复权 3:不复权 | -                         |
| turn        | float | 换手率      | 小数点后6位，%          | 成交量(股)/流通股总数(股)\*100%     |
| tradestatus | str   | 交易状态     | 1:正常交易 0:停牌       | -                         |
| pctChg      | float | 涨跌幅(百分比) | 小数点后6位            | (收盘价-前收盘价)/前收盘价\*100%     |
| peTTM       | float | 滚动市盈率    | 小数点后6位            | 收盘价\*总股本/归属母公司股东净利润TTM    |
| pbMRQ       | float | 市净率      | 小数点后6位            | 总市值/(归属母公司股东权益-其他权益工具)    |
| psTTM       | float | 滚动市销率    | 小数点后6位            | 收盘价\*总股本/营业总收入TTM         |
| pcfNcfTTM   | float | 滚动市现率    | 小数点后6位            | 收盘价\*总股本/现金以及现金等价物净增加额TTM |
| isST        | str   | 是否ST     | 1:是 0:否           | -                         |

**前收盘价说明**:
证券在指定交易日行情数据的前收盘价，当日发生除权除息时，"前收盘价"不是前一天的实际收盘价，而是根据股权登记日收盘价与分红现金的数量、配送股的数里和配股价的高低等结合起来算出来的价格。

具体计算方法如下:

1. 计算除息价: 除息价=股息登记日的收盘价-每股所分红利现金额
2. 计算除权价: 送红股后的除权价=股权登记日的收盘价/(1+每股送红股数)
3. 计算除权除息价: 除权除息价=(股权登记日的收盘价-每股所分红利现金额+配股价\*每股配股数)/(1+每股送红股数+每股配股数)
   "前收盘价"由交易所计算并公布。首发日的"前收盘价"等于"首发价格"。

**周/月线指标参数**:

| 字段         | 类型    | 说明      | 算法说明                                       |
| ---------- | ----- | ------- | ------------------------------------------ |
| date       | str   | 交易所行情日期 | -                                          |
| code       | str   | 证券代码    | -                                          |
| open       | float | 开盘价格    | -                                          |
| high       | float | 最高价     | -                                          |
| low        | float | 最低价     | -                                          |
| close      | float | 收盘价     | -                                          |
| volume     | float | 成交数量    | -                                          |
| amount     | float | 成交金额    | -                                          |
| adjustflag | str   | 复权状态    | -                                          |
| turn       | float | 换手率     | -                                          |
| pctChg     | float | 涨跌幅     | (区间最后交易日收盘价-区间首个交易日前收盘价)/区间首个交易日前收盘价\*100% |

**分钟线指标参数 (不包含指数)**:

| 字段         | 类型    | 说明                          |
| ---------- | ----- | --------------------------- |
| date       | str   | 交易所行情日期 (YYYY-MM-DD)        |
| time       | str   | 交易所行情时间 (YYYYMMDDHHMMSSsss) |
| code       | str   | 证券代码                        |
| open       | float | 开盘价格                        |
| high       | float | 最高价                         |
| low        | float | 最低价                         |
| close      | float | 收盘价                         |
| volume     | float | 成交数量(时间范围内累计)               |
| amount     | float | 成交金额(时间范围内累计)               |
| adjustflag | str   | 复权状态                        |

**复权说明**:
BaoStock使用"涨跌幅复权法"进行复权。不同系统间采用复权方式可能不一致，导致数据不一致。与同花顺、通达信等存在不同。

***

### 3.3 除权除息信息 (query\_dividend\_data)

通过API接口获取除权除息信息数据（预披露、预案、正式都已通过）

**接口调用**:

```python
rs_dividend = bs.query_dividend_data(code="sh.600000", year="2015", yearType="report")
```

**输入参数**:

| 参数名      | 类型  | 必填 | 说明                                   |
| -------- | --- | -- | ------------------------------------ |
| code     | str | Y  | 股票代码                                 |
| year     | str | Y  | 年份                                   |
| yearType | str | Y  | 年份类别 (report:预案公告年份, operate:除权除息年份) |

**输出字段**:

| 字段                    | 类型    | 说明       |
| --------------------- | ----- | -------- |
| code                  | str   | 证券代码     |
| dividPreNoticeDate    | str   | 预批露公告日   |
| dividAgmPumDate       | str   | 股东大会公告日期 |
| dividPlanAnnounceDate | str   | 预案公告日    |
| dividPlanDate         | str   | 分红实施公告日  |
| dividRegistDate       | str   | 股权登记日    |
| dividOperateDate      | str   | 除权除息日期   |
| dividPayDate          | str   | 派息日      |
| dividStockMarketDate  | str   | 红股上市交易日  |
| dividCashPsBeforeTax  | float | 每股股利税前   |
| dividCashPsAfterTax   | float | 每股股利税后   |
| dividStocksPs         | float | 每股红股     |
| dividCashStock        | str   | 分红送转     |
| dividReserveToStockPs | float | 每股转增资本   |

***

### 3.4 复权因子 (query\_adjust\_factor)

通过API接口获取复权因子信息数据

**接口调用**:

```python
rs_factor = bs.query_adjust_factor(code="sh.600000", start_date="2015-01-01", end_date="2017-12-31")
```

**输入参数**:

| 参数名         | 类型  | 必填 | 说明                  |
| ----------- | --- | -- | ------------------- |
| code        | str | Y  | 股票代码                |
| start\_date | str | N  | 开始日期 (默认2015-01-01) |
| end\_date   | str | N  | 结束日期 (默认当前日期)       |

**输出字段**:

| 字段               | 类型    | 说明     | 算法说明                               |
| ---------------- | ----- | ------ | ---------------------------------- |
| code             | str   | 证券代码   | -                                  |
| dividOperateDate | str   | 除权除息日期 | -                                  |
| foreAdjustFactor | float | 向前复权因子 | 除权除息日前一个交易日的收盘价/除权除息日最近的一个交易日的前收盘价 |
| backAdjustFactor | float | 向后复权因子 | 除权除息日最近的一个交易日的前收盘价/除权除息日前一个交易日的收盘价 |
| adjustFactor     | float | 本次复权因子 | -                                  |

BaoStock提供的是涨跌幅复权算法复权因子。

***

### 3.5 季频财务数据

#### 3.5.1 季频盈利能力 (query\_profit\_data)

通过API接口获取季频盈利能力信息，提供2007年至今数据

**接口调用**:

```python
rs_profit = bs.query_profit_data(code="sh.600000", year=2017, quarter=2)
```

**输入参数**:

| 参数名     | 类型  | 必填 | 说明             |
| ------- | --- | -- | -------------- |
| code    | str | Y  | 股票代码           |
| year    | int | N  | 统计年份 (默认当前年)   |
| quarter | int | N  | 统计季度 (1,2,3,4) |

**输出字段**:

| 字段         | 类型    | 说明            | 算法说明                                   |
| ---------- | ----- | ------------- | -------------------------------------- |
| code       | str   | 证券代码          | -                                      |
| pubDate    | str   | 公司发布财报的日期     | -                                      |
| statDate   | str   | 财报统计的季度的最后一天  | -                                      |
| roeAvg     | float | 净资产收益率(平均)(%) | 归属母公司股东净利润/\[(期初+期末归属母公司股东权益)/2]\*100% |
| npMargin   | float | 销售净利率(%)      | 净利润/营业收入\*100%                         |
| gpMargin   | float | 销售毛利率(%)      | (营业收入-营业成本)/营业收入\*100%                 |
| netProfit  | float | 净利润(元)        | -                                      |
| epsTTM     | float | 每股收益          | 归属母公司股东的净利润TTM/最新总股本                   |
| MBRevenue  | float | 主营营业收入(元)     | -                                      |
| totalShare | float | 总股本           | -                                      |
| liqaShare  | float | 流通股本          | -                                      |

#### 3.5.2 季频营运能力 (query\_operation\_data)

通过API接口获取季频营运能力信息，提供2007年至今数据

**接口调用**:

```python
rs_operation = bs.query_operation_data(code="sh.600000", year=2017, quarter=2)
```

**输出字段**:

| 字段             | 类型    | 说明           | 算法说明                         |
| -------------- | ----- | ------------ | ---------------------------- |
| code           | str   | 证券代码         | -                            |
| pubDate        | str   | 公司发布财报的日期    | -                            |
| statDate       | str   | 财报统计的季度的最后一天 | -                            |
| NRTurnRatio    | float | 应收账款周转率(次)   | 营业收入/\[(期初+期末应收票据及应收账款净额)/2] |
| NRTurnDays     | float | 应收账款周转天数(天)  | 季报天数/应收账款周转率                 |
| INVTurnRatio   | float | 存货周转率(次)     | 营业成本/\[(期初+期末存货净额)/2]        |
| INVTurnDays    | float | 存货周转天数(天)    | 季报天数/存货周转率                   |
| CATurnRatio    | float | 流动资产周转率(次)   | 营业总收入/\[(期初+期末流动资产)/2]       |
| AssetTurnRatio | float | 总资产周转率       | 营业总收入/\[(期初+期末资产总额)/2]       |

#### 3.5.3 季频成长能力 (query\_growth\_data)

通过API接口获取季频成长能力信息，提供2007年至今数据

**接口调用**:

```python
rs_growth = bs.query_growth_data(code="sh.600000", year=2017, quarter=2)
```

**输出字段**:

| 字段          | 类型    | 说明              | 算法说明                                        |
| ----------- | ----- | --------------- | ------------------------------------------- |
| code        | str   | 证券代码            | -                                           |
| pubDate     | str   | 公司发布财报的日期       | -                                           |
| statDate    | str   | 财报统计的季度的最后一天    | -                                           |
| YOYEquity   | float | 净资产同比增长率        | (本期净资产-上年同期净资产)/上年同期净资产绝对值\*100%            |
| YOYAsset    | float | 总资产同比增长率        | (本期总资产-上年同期总资产)/上年同期总资产绝对值\*100%            |
| YOYNI       | float | 净利润同比增长率        | (本期净利润-上年同期净利润)/上年同期净利润绝对值\*100%            |
| YOYEPSBasic | float | 基本每股收益同比增长率     | (本期基本每股收益-上年同期基本每股收益)/上年同期基本每股收益绝对值\*100%   |
| YOYPNI      | float | 归属母公司股东净利润同比增长率 | (本期归属母公司股东净利润-上年同期)/上年同期归属母公司股东净利润绝对值\*100% |

#### 3.5.4 季频偿债能力 (query\_balance\_data)

通过API接口获取季频偿债能力信息，提供2007年至今数据

**接口调用**:

```python
rs_balance = bs.query_balance_data(code="sh.600000", year=2017, quarter=2)
```

**输出字段**:

| 字段               | 类型    | 说明           | 算法说明                            |
| ---------------- | ----- | ------------ | ------------------------------- |
| code             | str   | 证券代码         | -                               |
| pubDate          | str   | 公司发布财报的日期    | -                               |
| statDate         | str   | 财报统计的季度的最后一天 | -                               |
| currentRatio     | float | 流动比率         | 流动资产/流动负债                       |
| quickRatio       | float | 速动比率         | (流动资产-存货净额)/流动负债                |
| cashRatio        | float | 现金比率         | (货币资金+交易性金融资产)/流动负债             |
| YOYLiability     | float | 总负债同比增长率     | (本期总负债-上年同期总负债)/上年同期负债绝对值\*100% |
| liabilityToAsset | float | 资产负债率        | 负债总额/资产总额                       |
| assetToEquity    | float | 权益乘数         | 资产总额/股东权益总额=1/(1-资产负债率)         |

#### 3.5.5 季频现金流量 (query\_cash\_flow\_data)

通过API接口获取季频现金流量信息，提供2007年至今数据

**接口调用**:

```python
rs_cash_flow = bs.query_cash_flow_data(code="sh.600000", year=2017, quarter=2)
```

**输出字段**:

| 字段                   | 类型    | 说明                  | 算法说明       |
| -------------------- | ----- | ------------------- | ---------- |
| code                 | str   | 证券代码                | -          |
| pubDate              | str   | 公司发布财报的日期           | -          |
| statDate             | str   | 财报统计的季度的最后一天        | -          |
| CAToAsset            | float | 流动资产除以总资产           | -          |
| NCAToAsset           | float | 非流动资产除以总资产          | -          |
| tangibleAssetToAsset | float | 有形资产除以总资产           | -          |
| ebitToInterest       | float | 已获利息倍数              | 息税前利润/利息费用 |
| CFOToOR              | float | 经营活动产生的现金流量净额除以营业收入 | -          |
| CFOToNP              | float | 经营性现金净流量除以净利润       | -          |
| CFOToGr              | float | 经营性现金净流量除以营业总收入     | -          |

#### 3.5.6 季频杜邦指数 (query\_dupont\_data)

通过API接口获取季频杜邦指数信息，提供2007年至今数据

**接口调用**:

```python
rs_dupont = bs.query_dupont_data(code="sh.600000", year=2017, quarter=2)
```

**输出字段**:

| 字段                   | 类型    | 说明              | 算法说明                                   |
| -------------------- | ----- | --------------- | -------------------------------------- |
| code                 | str   | 证券代码            | -                                      |
| pubDate              | str   | 公司发布财报的日期       | -                                      |
| statDate             | str   | 财报统计的季度的最后一天    | -                                      |
| dupontROE            | float | 净资产收益率          | 归属母公司股东净利润/\[(期初+期末归属母公司股东权益)/2]\*100% |
| dupontAssetStoEquity | float | 权益乘数            | 平均总资产/平均归属于母公司的股东权益                    |
| dupontAssetTurn      | float | 总资产周转率          | 营业总收入/\[(期初+期末资产总额)/2]                 |
| dupontPnitoni        | float | 归属母公司股东的净利润/净利润 | 反映母公司控股子公司百分比                          |
| dupontNitogr         | float | 净利润/营业总收入       | 反映企业销售获利率                              |
| dupontTaxBurden      | float | 净利润/利润总额        | 反映企业税负水平                               |
| dupontIntburden      | float | 利润总额/息税前利润      | 反映企业利息负担                               |
| dupontEbittogr       | float | 息税前利润/营业总收入     | 反映企业经营利润率                              |

***

### 3.6 季频公司报告信息

#### 3.6.1 季频公司业绩快报 (query\_performance\_express\_report)

通过API接口获取季频公司业绩快报信息，提供2006年至今数据

**接口调用**:

```python
rs = bs.query_performance_express_report("sh.600000", start_date="2015-01-01", end_date="2017-12-31")
```

**输入参数**:

| 参数名         | 类型  | 必填 | 说明   |
| ----------- | --- | -- | ---- |
| code        | str | Y  | 股票代码 |
| start\_date | str | N  | 开始日期 |
| end\_date   | str | N  | 结束日期 |

**输出字段**:

| 字段                           | 类型    | 说明               |
| ---------------------------- | ----- | ---------------- |
| code                         | str   | 证券代码             |
| performanceExpPubDate        | str   | 业绩快报披露日          |
| performanceExpStatDate       | str   | 业绩快报统计日期         |
| performanceExpUpdateDate     | str   | 业绩快报披露日(最新)      |
| performanceExpressTotalAsset | float | 业绩快报总资产          |
| performanceExpressNetAsset   | float | 业绩快报净资产          |
| performanceExpressEPSChgPct  | float | 业绩每股收益增长率        |
| performanceExpressROEWa      | float | 业绩快报净资产收益率ROE-加权 |
| performanceExpressEPSDiluted | float | 业绩快报每股收益EPS-摊薄   |
| performanceExpressGRYOY      | float | 业绩快报营业总收入同比      |
| performanceExpressOPYOY      | float | 业绩快报营业利润同比       |

#### 3.6.2 季频公司业绩预告 (query\_forecast\_report)

通过API接口获取季频公司业绩预告信息，提供2003年至今数据

**接口调用**:

```python
rs_forecast = bs.query_forecast_report("sh.600000", start_date="2010-01-01", end_date="2017-12-31")
```

**输出字段**:

| 字段                       | 类型    | 说明                  |
| ------------------------ | ----- | ------------------- |
| code                     | str   | 证券代码                |
| profitForcastExpPubDate  | str   | 业绩预告发布日期            |
| profitForcastExpStatDate | str   | 业绩预告统计日期            |
| profitForcastType        | str   | 业绩预告类型              |
| profitForcastAbstract    | str   | 业绩预告摘要              |
| profitForcastChgPctUp    | float | 预告归属于母公司的净利润增长上限(%) |
| profitForcastChgPctDwn   | float | 预告归属于母公司的净利润增长下限(%) |

***

### 3.7 证券基本资料 (query\_stock\_basic)

获取证券基本资料

**接口调用**:

```python
rs = bs.query_stock_basic(code="sh.600000")
# 或支持模糊查询
rs = bs.query_stock_basic(code_name="浦发银行")
```

**输入参数**:

| 参数名        | 类型  | 必填 | 说明                 |
| ---------- | --- | -- | ------------------ |
| code       | str | N  | 股票代码 (可为空，为空时返回全部) |
| code\_name | str | N  | 股票名称 (支持模糊查询)      |

**输出字段**:

| 字段         | 类型  | 说明                                |
| ---------- | --- | --------------------------------- |
| code       | str | 证券代码                              |
| code\_name | str | 证券名称                              |
| ipoDate    | str | 上市日期                              |
| outDate    | str | 退市日期                              |
| type       | str | 证券类型 (1:股票 2:指数 3:其它 4:可转债 5:ETF) |
| status     | str | 上市状态 (1:上市 0:退市)                  |

***

### 3.8 证券元信息

#### 3.8.1 交易日查询 (query\_trade\_dates)

获取股票交易日信息，提供上交所1990年至今数据

**接口调用**:

```python
rs = bs.query_trade_dates(start_date="2017-01-01", end_date="2017-06-30")
```

**输入参数**:

| 参数名         | 类型  | 必填 | 说明                  |
| ----------- | --- | -- | ------------------- |
| start\_date | str | N  | 开始日期 (默认2015-01-01) |
| end\_date   | str | N  | 结束日期 (默认当前日期)       |

**输出字段**:

| 字段               | 类型  | 说明                   |
| ---------------- | --- | -------------------- |
| calendar\_date   | str | 日期                   |
| is\_trading\_day | str | 是否交易日 (0:非交易日 1:交易日) |

#### 3.8.2 证券代码查询 (query\_all\_stock)

获取指定交易日期所有股票列表

**接口调用**:

```python
rs = bs.query_all_stock(day="2017-06-30")
```

**输入参数**:

| 参数名 | 类型  | 必填 | 说明            |
| --- | --- | -- | ------------- |
| day | str | N  | 交易日期 (默认当前日期) |

**输出字段**:

| 字段          | 类型  | 说明                 |
| ----------- | --- | ------------------ |
| code        | str | 证券代码               |
| tradeStatus | str | 交易状态 (1:正常交易 0:停牌) |
| code\_name  | str | 证券名称               |

***

### 3.9 板块数据

#### 3.9.1 行业分类 (query\_stock\_industry)

获取股票行业分类信息，更新频率：每周一更新

**接口调用**:

```python
rs = bs.query_stock_industry()
# 或指定股票
rs = bs.query_stock_industry(code="sh.600000")
```

**输入参数**:

| 参数名  | 类型  | 必填 | 说明            |
| ---- | --- | -- | ------------- |
| code | str | N  | 股票代码          |
| date | str | N  | 查询日期 (默认最新日期) |

**输出字段**:

| 字段                     | 类型  | 说明     |
| ---------------------- | --- | ------ |
| updateDate             | str | 更新日期   |
| code                   | str | 证券代码   |
| code\_name             | str | 证券名称   |
| industry               | str | 所属行业   |
| industryClassification | str | 所属行业类别 |

#### 3.9.2 上证50成分股 (query\_sz50\_stocks)

获取上证50成分股信息，更新频率：每周一更新

**接口调用**:

```python
rs = bs.query_sz50_stocks()
```

**输出字段**:

| 字段         | 类型  | 说明   |
| ---------- | --- | ---- |
| updateDate | str | 更新日期 |
| code       | str | 证券代码 |
| code\_name | str | 证券名称 |

#### 3.9.3 沪深300成分股 (query\_hs300\_stocks)

获取沪深300成分股信息，更新频率：每周一更新

**接口调用**:

```python
rs = bs.query_hs300_stocks()
```

#### 3.9.4 中证500成分股 (query\_zz500\_stocks)

获取中证500成分股信息，更新频率：每周一更新

**接口调用**:

```python
rs = bs.query_zz500_stocks()
```

***

### 3.10 宏观经济数据

#### 3.10.1 存款利率 (query\_deposit\_rate\_data)

获取存款利率数据

**接口调用**:

```python
rs = bs.query_deposit_rate_data(start_date="2015-01-01", end_date="2015-12-31")
```

**输出字段**:

| 字段                               | 类型    | 说明                 |
| -------------------------------- | ----- | ------------------ |
| pubDate                          | str   | 发布日期               |
| demandDepositRate                | float | 活期存款(不定期)          |
| fixedDepositRate3Month           | float | 定期存款(三个月)          |
| fixedDepositRate6Month           | float | 定期存款(半年)           |
| fixedDepositRate1Year            | float | 定期存款整存整取(一年)       |
| fixedDepositRate2Year            | float | 定期存款整存整取(二年)       |
| fixedDepositRate3Year            | float | 定期存款整存整取(三年)       |
| fixedDepositRate5Year            | float | 定期存款整存整取(五年)       |
| installmentFixedDepositRate1Year | float | 零存整取/整存零取/存本取息(一年) |
| installmentFixedDepositRate3Year | float | 零存整取/整存零取/存本取息(三年) |
| installmentFixedDepositRate5Year | float | 零存整取/整存零取/存本取息(五年) |

#### 3.10.2 贷款利率 (query\_loan\_rate\_data)

获取贷款利率数据

**接口调用**:

```python
rs = bs.query_loan_rate_data(start_date="2010-01-01", end_date="2015-12-31")
```

**输出字段**:

| 字段                     | 类型    | 说明            |
| ---------------------- | ----- | ------------- |
| pubDate                | str   | 发布日期          |
| loanRate6Month         | float | 6个月贷款利率       |
| loanRate6MonthTo1Year  | float | 6个月至1年贷款利率    |
| loanRate1YearTo3Year   | float | 1年至3年贷款利率     |
| loanRate3YearTo5Year   | float | 3年至5年贷款利率     |
| loanRateAbove5Year     | float | 5年以上贷款利率      |
| mortgateRateBelow5Year | float | 5年以下住房公积金贷款利率 |
| mortgateRateAbove5Year | float | 5年以上住房公积金贷款利率 |

#### 3.10.3 存款准备金率 (query\_required\_reserve\_ratio\_data)

获取存款准备金率数据

**接口调用**:

```python
rs = bs.query_required_reserve_ratio_data(start_date="2010-01-01", end_date="2015-12-31")
```

**输入参数**:

| 参数名         | 类型  | 必填 | 说明                       |
| ----------- | --- | -- | ------------------------ |
| start\_date | str | N  | 开始日期                     |
| end\_date   | str | N  | 结束日期                     |
| yearType    | int | N  | 年份类别 (0:公告日期 1:生效日期，默认0) |

**输出字段**:

| 字段                           | 类型    | 说明            |
| ---------------------------- | ----- | ------------- |
| pubDate                      | str   | 公告日期          |
| effectiveDate                | str   | 生效日期          |
| bigInstitutionsRatioPre      | float | 大型存款类金融机构调整前  |
| bigInstitutionsRatioAfter    | float | 大型存款类金融机构调整后  |
| mediumInstitutionsRatioPre   | float | 中小型存款类金融机构调整前 |
| mediumInstitutionsRatioAfter | float | 中小型存款类金融机构调整后 |

#### 3.10.4 货币供应量 (query\_money\_supply\_data\_month)

获取货币供应量数据

**接口调用**:

```python
rs = bs.query_money_supply_data_month(start_date="2010-01", end_date="2015-12")
```

**输出字段**:

| 字段              | 类型    | 说明          |
| --------------- | ----- | ----------- |
| statYear        | str   | 统计年度        |
| statMonth       | str   | 统计月份        |
| m0Month         | float | 货币供应量M0(月)  |
| m0YOY           | float | 货币供应量M0(同比) |
| m0ChainRelative | float | 货币供应量M0(环比) |
| m1Month         | float | 货币供应量M1(月)  |
| m1YOY           | float | 货币供应量M1(同比) |
| m1ChainRelative | float | 货币供应量M1(环比) |
| m2Month         | float | 货币供应量M2(月)  |
| m2YOY           | float | 货币供应量M2(同比) |
| m2ChainRelative | float | 货币供应量M2(环比) |

#### 3.10.5 货币供应量(年底余额) (query\_money\_supply\_data\_year)

获取货币供应量(年底余额)数据

**接口调用**:

```python
rs = bs.query_money_supply_data_year(start_date="2010", end_date="2015")
```

**输出字段**:

| 字段        | 类型    | 说明           |
| --------- | ----- | ------------ |
| statYear  | str   | 统计年度         |
| m0Year    | float | 年货币供应量M0(亿元) |
| m0YearYOY | float | 年货币供应量M0(同比) |
| m1Year    | float | 年货币供应量M1(亿元) |
| m1YearYOY | float | 年货币供应量M1(同比) |
| m2Year    | float | 年货币供应量M2(亿元) |
| m2YearYOY | float | 年货币供应量M2(同比) |

***

## 四、数据覆盖

| 数据类型 | 覆盖范围          | 说明             |
| ---- | ------------- | -------------- |
| 股票   | A股全市场         | 主板/创业板/科创板/北交所 |
| 指数   | 部分指数          | 沪深300/上证指数等    |
| 日线   | 1990年12月19日至今 | <br />         |
| 分钟线  | 5/15/30/60分钟  | 不包含指数          |
| 财务   | 2007年至今       | 季度数据           |
| 业绩快报 | 2006年至今       | <br />         |
| 业绩预告 | 2003年至今       | <br />         |

***

## 五、积分说明

**Baostock 全部接口免费使用**，无需积分。

***

## 六、版本历史

- v2.0 (2025-03): 修订版本，对齐官方文档
  - 补充完整的字段说明和算法说明
  - 新增 psTTM、pcfNcfTTM 字段
  - 新增杜邦指数、业绩快报、业绩预告接口
  - 修正交易日历字段名称
  - 补充复权因子详细算法
- v1.0 (2025-03): 初始版本

