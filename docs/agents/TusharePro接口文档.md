# Tushare Pro 接口文档

本文档详细记录Tushare Pro提供的A股相关接口及其完整字段。

***

## 一、接口概览

| 接口名称             | 功能     | 积分要求 | 调用限制    |
| ---------------- | ------ | ---- | ------- |
| stock\_basic     | 股票基本信息 | 2000 | 50次/分   |
| daily            | 日线行情   | 0    | 5000次/分 |
| adj\_factor      | 复权因子   | 0    | 5000次/分 |
| trade\_cal       | 交易日历   | 0    | 50次/分   |
| income           | 利润表    | 2000 | 100次/分  |
| balance\_sheet   | 资产负债表  | 2000 | 100次/分  |
| cashflow         | 现金流量表  | 2000 | 100次/分  |
| fina\_indicator  | 财务指标   | 1200 | 100次/分  |
| daily\_basic     | 每日指标   | 1000 | 500次/分  |
| disclosure\_date | 财报披露日期 | 500  | 60次/分   |
| index\_basic     | 指数基本信息 | 200  | 50次/分   |
| index\_daily     | 指数日线   | 200  | 200次/分  |

***

## 二、接口详细说明

### 2.1 股票基本信息 (stock\_basic)

获取A股股票列表及基本信息

**官方文档**: <https://tushare.pro/document/2?doc_id=25>

**接口调用**:

```python
import tushare as ts
pro = ts.pro_api('your_token')
df = pro.stock_basic()
```

**输入参数**:

| 参数名          | 类型  | 必填 | 说明                        |
| ------------ | --- | -- | ------------------------- |
| ts\_code     | str | N  | TS股票代码，如 000001.SZ        |
| name         | str | N  | 股票名称                      |
| market       | str | N  | 市场类别 (主板/创业板/科创板/CDR/北交所) |
| exchange     | str | N  | 交易所 (SSE/SZSE/BSE)        |
| list\_status | str | N  | 上市状态 (L/D/P/G)，默认L        |
| is\_hs       | str | N  | 沪深港通标的 (N/H/S)            |

**输出字段**:

| 字段             | 类型  | 说明      | 示例                     |
| -------------- | --- | ------- | ---------------------- |
| ts\_code       | str | TS代码    | 000001.SZ              |
| symbol         | str | 股票代码    | 000001                 |
| name           | str | 股票名称    | 平安银行                   |
| area           | str | 地域      | 深圳                     |
| industry       | str | 所属行业    | 银行                     |
| fullname       | str | 股票全称    | 中国平安银行股份有限公司           |
| enname         | str | 英文全称    | Ping An Bank Co., Ltd. |
| cnspell        | str | 拼音缩写    | payh                   |
| market         | str | 市场类型    | 主板                     |
| exchange       | str | 交易所代码   | SZSE                   |
| curr\_type     | str | 交易货币    | CNY                    |
| list\_status   | str | 上市状态    | L:上市 D:退市 G:过会未交易 P:暂停 |
| list\_date     | str | 上市日期    | 19910403               |
| delist\_date   | str | 退市日期    | -                      |
| is\_hs         | str | 是否沪深港通  | N:否 H:沪股通 S:深股通        |
| act\_name      | str | 实控人名称   | 中国平安保险(集团)股份有限公司       |
| act\_ent\_type | str | 实控人企业性质 | 央企                     |

***

### 2.2 日线行情 (daily)

获取股票日线行情数据

**官方文档**: <https://tushare.pro/document/2?doc_id=27>

**接口调用**:

```python
df = pro.daily(ts_code='000001.SZ', start_date='20240101', end_date='20241231')
```

**输入参数**:

| 参数名         | 类型  | 必填 | 说明              |
| ----------- | --- | -- | --------------- |
| ts\_code    | str | N  | 股票代码            |
| trade\_date | str | N  | 交易日期 (YYYYMMDD) |
| start\_date | str | N  | 开始日期            |
| end\_date   | str | N  | 结束日期            |
| fields      | str | N  | 输出字段            |

**输出字段**:

| 字段          | 类型    | 说明       | 示例          |
| ----------- | ----- | -------- | ----------- |
| ts\_code    | str   | 股票代码     | 000001.SZ   |
| trade\_date | str   | 交易日期     | 20240102    |
| open        | float | 开盘价      | 10.50       |
| high        | float | 最高价      | 10.80       |
| low         | float | 最低价      | 10.30       |
| close       | float | 收盘价      | 10.65       |
| pre\_close  | float | 昨收价      | 10.40       |
| change      | float | 涨跌额      | 0.25        |
| pct\_chg    | float | 涨跌幅      | 2.40        |
| vol         | float | 成交量 (手)  | 1234567.0   |
| amount      | float | 成交额 (千元) | 1234567.890 |

**说明**:

* 数据说明：交易日每天15点～16点之间入库

* 本接口是**未复权行情**

* 停牌期间不提供数据

***

### 2.3 复权因子 (adj\_factor)

获取复权因子，用于计算前后复权价格

**接口调用**:

```python
df = pro.adj_factor(ts_code='000001.SZ', start_date='20240101', end_date='20241231')
```

**输入参数**:

| 参数名         | 类型  | 必填 | 说明   |
| ----------- | --- | -- | ---- |
| ts\_code    | str | N  | 股票代码 |
| trade\_date | str | N  | 交易日期 |
| start\_date | str | N  | 开始日期 |
| end\_date   | str | N  | 结束日期 |

**输出字段**:

| 字段          | 类型    | 说明   |
| ----------- | ----- | ---- |
| ts\_code    | str   | 股票代码 |
| trade\_date | str   | 交易日期 |
| adj\_factor | float | 复权因子 |

**复权计算公式**:

* **向后复权价格** = 原始价格 × adj\_factor

* **向前复权价格** = 原始价格 × 最新adj\_factor / 历史adj\_factor

***

### 2.4 交易日历 (trade\_cal)

获取交易日历

**接口调用**:

```python
df = pro.trade_cal(exchange='SSE', start_date='20240101', end_date='20241231')
```

**输入参数**:

| 参数名         | 类型  | 必填 | 说明                 |
| ----------- | --- | -- | ------------------ |
| exchange    | str | N  | 交易所 (SSE/SZSE/BSE) |
| start\_date | str | N  | 开始日期               |
| end\_date   | str | N  | 结束日期               |
| is\_open    | str | N  | 是否交易 (1/0)         |

**输出字段**:

| 字段             | 类型  | 说明             |
| -------------- | --- | -------------- |
| exchange       | str | 交易所            |
| cal\_date      | str | 日期 (YYYYMMDD)  |
| is\_open       | int | 是否交易 (1:是 0:否) |
| pretrade\_date | str | 上一个交易日         |

***

### 2.5 每日指标 (daily\_basic)

获取每日指标数据 (PE/PB/股本等)

**官方文档**: <https://tushare.pro/document/2?doc_id=32>

**接口调用**:

```python
df = pro.daily_basic(ts_code='000001.SZ', start_date='20240101', end_date='20241231')
```

**输入参数**:

| 参数名         | 类型  | 必填 | 说明   |
| ----------- | --- | -- | ---- |
| ts\_code    | str | N  | 股票代码 |
| trade\_date | str | N  | 交易日期 |
| start\_date | str | N  | 开始日期 |
| end\_date   | str | N  | 结束日期 |
| fields      | str | N  | 输出字段 |

**输出字段**:

| 字段                | 类型    | 说明          |
| ----------------- | ----- | ----------- |
| ts\_code          | str   | 股票代码        |
| trade\_date       | str   | 交易日期        |
| close             | float | 收盘价         |
| turnover\_rate    | float | 换手率 (%)     |
| turnover\_rate\_f | float | 换手率 (自由流通股) |
| volume\_ratio     | float | 量比          |
| pe                | float | 市盈率 (TMT)   |
| pe\_ttm           | float | 市盈率 (TTM)   |
| pb                | float | 市净率         |
| ps                | float | 市销率         |
| ps\_ttm           | float | 市销率 (TTM)   |
| dv\_ratio         | float | 股息率 (%)     |
| dv\_ttm           | float | 股息率 (TTM)   |
| total\_share      | float | 总股本 (万股)    |
| float\_share      | float | 流通股本 (万股)   |
| free\_share       | float | 自由流通股 (万股)  |
| total\_mv         | float | 总市值 (万元)    |
| circ\_mv          | float | 流通市值 (万元)   |

***

### 2.6 利润表 (income)

获取上市公司利润表

**接口调用**:

```python
df = pro.income(ts_code='000001.SZ', start_date='20240101', end_date='20240630')
```

**输入参数**:

| 参数名          | 类型  | 必填 | 说明                                                                                 |
| ------------ | --- | -- | ---------------------------------------------------------------------------------- |
| ts\_code     | str | N  | 股票代码                                                                               |
| start\_date  | str | N  | 开始日期                                                                               |
| end\_date    | str | N  | 结束日期                                                                               |
| report\_type | str | N  | 报告类型 (1:合并报表 2:单季报 3:调整单季报表 4:调整报表 5:调整前合并报表 6:母公司报表 7:母公司单季表 8:母公司调整单季表 9:母公司调整表) |
| fields       | str | N  | 输出字段                                                                               |

**输出字段** (常用):

| 字段                       | 类型    | 说明        |
| ------------------------ | ----- | --------- |
| ts\_code                 | str   | 股票代码      |
| end\_date                | str   | 报告期       |
| report\_type             | str   | 报告类型      |
| comp\_type               | str   | 公司类型      |
| total\_revenue           | float | 营业收入      |
| interest\_income         | float | 利息收入      |
| operating\_profit        | float | 营业利润      |
| total\_profit            | float | 利润总额      |
| income\_tax              | float | 所得税费用     |
| net\_profit              | float | 净利润       |
| minORITY\_income         | float | 少数股东损益    |
| basic\_eps               | float | 基本每股收益    |
| diluted\_eps             | float | 稀释每股收益    |
| total\_cogs              | float | 营业成本      |
| operating\_cost          | float | 营业成本      |
| sales\_sg                | float | 销售费用      |
| management\_exp          | float | 管理费用      |
| financial\_exp           | float | 财务费用      |
| assets\_impairment\_loss | float | 资产减值损失    |
| operating\_income        | float | 经营活动净收益   |
| net\_income              | float | 归属于母公司净利润 |

***

### 2.7 资产负债表 (balance\_sheet)

获取上市公司资产负债表

**接口调用**:

```python
df = pro.balancesheet(ts_code='000001.SZ', start_date='20240101', end_date='20240630')
```

**输入参数**: 同 income 接口

**输出字段** (常用):

| 字段                     | 类型    | 说明      |
| ---------------------- | ----- | ------- |
| ts\_code               | str   | 股票代码    |
| end\_date              | str   | 报告期     |
| report\_type           | str   | 报告类型    |
| total\_assets          | float | 资产总计    |
| liab\_deferred\_tax    | float | 负债合计    |
| total\_liab            | float | 负债合计    |
| total\_equity          | float | 所有者权益   |
| cash                   | float | 货币资金    |
| tradable\_fi\_assets   | float | 交易性金融资产 |
| accounts\_receivable   | float | 应收账款    |
| inventory              | float | 存货      |
| other\_current\_assets | float | 其他流动资产  |
| long\_term\_assets     | float | 长期资产    |
| short\_term\_loan      | float | 短期借款    |
| accounts\_payable      | float | 应付账款    |
| other\_current\_liab   | float | 其他流动负债  |
| long\_term\_loan       | float | 长期借款    |
| bonds\_payable         | float | 应付债券    |

***

### 2.8 现金流量表 (cashflow)

获取上市公司现金流量表

**接口调用**:

```python
df = pro.cashflow(ts_code='000001.SZ', start_date='20240101', end_date='20240630')
```

**输入参数**: 同 income 接口

**输出字段** (常用):

| 字段                 | 类型    | 说明                |
| ------------------ | ----- | ----------------- |
| ts\_code           | str   | 股票代码              |
| end\_date          | str   | 报告期               |
| report\_type       | str   | 报告类型              |
| cfo                | float | 经营活动产生的现金流量净额     |
| cfo\_yoy           | float | 经营活动产生的现金流量净额同比增长 |
| cfi                | float | 投资活动产生的现金流量净额     |
| cfi\_yoy           | float | 投资活动产生的现金流量净额同比增长 |
| cff                | float | 筹资活动产生的现金流量净额     |
| cff\_yoy           | float | 筹资活动产生的现金流量净额同比增长 |
| net\_cashflow      | float | 现金及现金等价物净增加额      |
| net\_cashflow\_yoy | float | 现金及现金等价物净增加额同比增长  |

***

### 2.9 财务指标 (fina\_indicator)

获取财务指标数据

**接口调用**:

```python
df = pro.fina_indicator(ts_code='000001.SZ', start_date='20240101', end_date='20240630')
```

**输入参数**: 同 income 接口

**输出字段** (常用):

| 字段                        | 类型    | 说明          |
| ------------------------- | ----- | ----------- |
| ts\_code                  | str   | 股票代码        |
| end\_date                 | str   | 报告期         |
| roe                       | float | 净资产收益率 (%)  |
| roe\_yearly               | float | 净资产收益率 (年化) |
| netprofit\_margin         | float | 净利率 (%)     |
| grossprofit\_margin       | float | 毛利率 (%)     |
| expense\_ratio            | float | 费用率 (%)     |
| asset\_turnover           | float | 资产周转率       |
| operating\_income\_growth | float | 营业收入增长率     |
| net\_profit\_growth       | float | 净利润增长率      |
| total\_assets\_growth     | float | 总资产增长率      |
| current\_ratio            | float | 流动比率        |
| quick\_ratio              | float | 速动比率        |
| debt\_to\_assets          | float | 资产负债率 (%)   |
| debt\_to\_equit           | float | 产权比率        |
| interest\_cover           | float | 利息保障倍数      |

***

### 2.10 财报披露日期 (disclosure\_date)

获取财报披露计划日期

**官方文档**: <https://tushare.pro/document/2?doc_id=162>

**接口调用**:

```python
df = pro.disclosure_date(end_date='20241231')
```

**输入参数**:

| 参数名       | 类型  | 必填 | 说明   |
| --------- | --- | -- | ---- |
| ts\_code  | str | N  | 股票代码 |
| end\_date | str | N  | 财报周期 |

**输出字段**:

| 字段           | 类型  | 说明       |
| ------------ | --- | -------- |
| ts\_code     | str | 股票代码     |
| ann\_date    | str | 最新披露公告日  |
| end\_date    | str | 报告期      |
| pre\_date    | str | 预计披露日期   |
| actual\_date | str | 实际披露日期   |
| modify\_date | str | 披露日期修正记录 |

***

## 三、积分说明

| 积分   | 权限                                             |
| ---- | ---------------------------------------------- |
| 0    | daily, adj\_factor, trade\_cal                 |
| 500  | disclosure\_date                               |
| 1000 | daily\_basic                                   |
| 1200 | fina\_indicator                                |
| 2000 | stock\_basic, income, balance\_sheet, cashflow |

***

## 四、使用示例

### 4.1 获取股票列表

```python
# 获取所有正常上市股票
stocks = pro.stock_basic(list_status='L')
print(f"共有 {len(stocks)} 只股票")
```

### 4.2 获取日线数据

```python
# 获取单只股票日线
df = pro.daily(ts_code='000001.SZ', start_date='20240101', end_date='20241231')
```

### 4.3 获取财务数据

```python
# 获取利润表
income = pro.income(ts_code='000001.SZ', start_date='20240101', end_date='20240630')

# 获取资产负债表
balance = pro.balancesheet(ts_code='000001.SZ', start_date='20240101', end_date='20240630')

# 获取财务指标
indicator = pro.fina_indicator(ts_code='000001.SZ', start_date='20240101', end_date='20240630')
```

***

## 五、版本历史

* v1.0 (2025-03): 初始版本，基于官方文档

* v1.1 (2025-03): 新增指数接口

***

## 六、指数接口详细说明

### 6.1 指数基本信息 (index\_basic)

获取指数基本信息

**接口调用**:

```python
# 获取所有指数列表
df = pro.index_basic()

# 获取常见指数代码
# 000001.SH - 上证指数
# 399001.SZ - 深证成指
# 399006.SZ - 创业板指
# 000300.SH - 沪深300
# 000016.SH - 上证50
# 000905.SH - 中证500
```

**输入参数**:

| 参数名       | 类型  | 必填 | 说明            |
| --------- | --- | -- | ------------- |
| ts\_code  | str | N  | 指数代码          |
| name      | str | N  | 指数名称          |
| market    | str | N  | 市场 (SSE/SZSE) |
| publisher | str | N  | 发布方           |
| category  | str | N  | 指数类别          |

**输出字段**:

| 字段           | 类型    | 说明   |
| ------------ | ----- | ---- |
| ts\_code     | str   | 指数代码 |
| name         | str   | 简称   |
| fullname     | str   | 指数全称 |
| market       | str   | 市场   |
| publisher    | str   | 发布方  |
| index\_type  | str   | 指数风格 |
| category     | str   | 指数类别 |
| base\_date   | str   | 基期   |
| base\_point  | float | 基点   |
| list\_date   | str   | 发布日期 |
| weight\_rule | str   | 加权方式 |
| desc         | str   | 描述   |
| exp\_date    | str   | 终止日期 |

**市场说明 (market)**:

| 代码   | 说明     |
| ---- | ------ |
| SSE  | 上交所指数  |
| SZSE | 深交所指数  |
| CSI  | 中证指数   |
| MSCI | MSCI指数 |
| SW   | 申万指数   |
| CICC | 中金指数   |

***

### 6.2 指数日线行情 (index\_daily)

获取指数日线行情数据

**接口调用**:

```python
# 获取上证指数日线
df = pro.index_daily(ts_code='000001.SH', start_date='20240101', end_date='20241231')

# 获取沪深300日线
df = pro.index_daily(ts_code='000300.SH', start_date='20240101', end_date='20241231')
```

**输入参数**:

| 参数名         | 类型  | 必填 | 说明   |
| ----------- | --- | -- | ---- |
| ts\_code    | str | N  | 指数代码 |
| trade\_date | str | N  | 交易日期 |
| start\_date | str | N  | 开始日期 |
| end\_date   | str | N  | 结束日期 |
| fields      | str | N  | 输出字段 |

**输出字段**:

| 字段          | 类型    | 说明       |
| ----------- | ----- | -------- |
| ts\_code    | str   | 指数代码     |
| trade\_date | str   | 交易日期     |
| open        | float | 开盘点位     |
| high        | float | 最高点位     |
| low         | float | 最低点位     |
| close       | float | 收盘点位     |
| pre\_close  | float | 昨收点位     |
| change      | float | 涨跌点位     |
| pct\_chg    | float | 涨跌幅 (%)  |
| vol         | float | 成交量 (手)  |
| amount      | float | 成交额 (千元) |

***

### 6.3 常用指数代码

| 代码        | 名称     |
| --------- | ------ |
| 000001.SH | 上证指数   |
| 399001.SZ | 深证成指   |
| 399006.SZ | 创业板指   |
| 000300.SH | 沪深300  |
| 000016.SH | 上证50   |
| 000905.SH | 中证500  |
| 000852.SH | 中证1000 |
| 399005.SZ | 中小板指   |
| 399300.SZ | 中小板综   |
| 000688.SH | 科创50   |

***

## 七、积分说明 (重要)

### 7.1 指数数据积分

根据官方文档，**指数日线数据需要 2000积分**：

* `index_daily` 接口：2000积分

* `pro_bar(asset='I')` 接口：2000积分

### 7.2 积分建议

| 需求      | 建议积分    |
| ------- | ------- |
| 仅股票数据   | 2000积分  |
| 股票 + 指数 | 5000+积分 |
| 分钟线数据   | 6000+积分 |

### 7.3 pro\_bar 通用行情接口

也可以用 `pro_bar` 获取指数数据：

```python
import tushare as ts
ts.set_token('your_token')

# 获取上证指数 (asset='I' 表示指数)
df = ts.pro_bar(ts_code='000001.SH', asset='I', start_date='20200101', end_date='20241231')

# 获取股票 (asset='E')
df = ts.pro_bar(ts_code='000001.SZ', asset='E', adj='qfq', start_date='20200101', end_date='20241231')
```

**pro\_bar 参数**:

* `ts_code`: 证券代码

* `asset`: 资产类别 (E股票/I指数/C数字货币/FT期货/FD基金/O期权)

* `adj`: 复权类型 (None/qfq/hfq)

* `freq`: 频度 (D/W/M/1min/5min/15min/30min/60min)

