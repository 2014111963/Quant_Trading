# 项目构建记录

## 背景

用户需求：从 0 到 1 构建一个量化交易程序。

最终确定方向：
- 交易品种：加密货币（币安现货）
- 策略类型：均值回归（布林带 + RSI）
- 阶段目标：回测验证 → 模拟盘

---

## 技术选型

| 模块 | 选型 | 原因 |
|------|------|------|
| 交易所接入 | `ccxt` | 统一接口，支持 100+ 交易所，币安沙盒支持好 |
| 回测引擎 | `backtrader` | Python 生态最成熟的回测框架 |
| 数据存储 | `SQLite` + `pandas` | 轻量无需部署，本地开发友好 |
| 模拟盘 | `ccxt` + 币安 Testnet | 官方沙盒环境，真实下单流程 |
| 可视化 | `matplotlib` | backtrader 内置集成 |

---

## 项目结构

```
C:\work\code\quant\trading\
├── main.py                  入口（fetch / backtest / paper 三种模式）
├── requirements.txt         依赖列表
├── README.md                使用说明
├── config/
│   ├── settings.py          全局参数配置
│   └── logger.py            统一日志（输出到控制台 + 文件）
├── data/
│   └── fetcher.py           K线拉取（支持分批拉取历史）+ SQLite 存储
├── strategy/
│   └── bollinger.py         布林带均值回归信号（含 RSI 过滤）
├── backtest/
│   └── engine.py            backtrader 回测引擎 + 结果报告
├── risk/
│   └── manager.py           仓位管理、止损止盈、最大持仓数
├── broker/
│   └── paper_trader.py      模拟盘主循环（每根K线触发一次）
├── data/                    SQLite 数据库（运行后生成）
├── logs/                    日志文件（运行后生成）
└── reports/                 回测图表（运行后生成）
```

---

## 各模块说明

### config/settings.py
所有可调参数集中在此，主要分四类：

```python
# 策略参数
BOLL_PERIOD = 20       # 布林带周期
BOLL_STD    = 2.0      # 标准差倍数
RSI_PERIOD  = 14
RSI_OVERSOLD   = 35    # 低于此值视为超卖（做多信号）
RSI_OVERBOUGHT = 65    # 高于此值视为超买（做空/平多信号）

# 风控参数
POSITION_SIZE_PCT = 0.10   # 单笔仓位占总资金 10%
STOP_LOSS_PCT     = 0.03   # 止损 3%
TAKE_PROFIT_PCT   = 0.06   # 止盈 6%
MAX_POSITIONS     = 3      # 最多同时持 3 个仓位

# 回测参数
BACKTEST_INITIAL_CASH = 10_000   # 初始资金（USDT）
BACKTEST_COMMISSION   = 0.001    # 手续费 0.1%
BACKTEST_START = "2024-01-01"
BACKTEST_END   = "2025-01-01"
```

### data/fetcher.py
- `fetch_history()` — 分批拉取长周期历史数据（自动处理分页，每批 1000 条）
- `fetch_klines()` — 拉取最新 N 根 K 线（用于模拟盘）
- `save_klines()` / `load_klines()` — SQLite 读写，表名格式：`kline_BTC_USDT_1h`

### strategy/bollinger.py
信号逻辑：

| 信号 | 条件 |
|------|------|
| BUY  | 收盘价 < 布林下轨 且 RSI < 35 |
| SELL | 收盘价 > 布林上轨 且 RSI > 65 |
| CLOSE | 价格距均线 < 0.5%（回归） |
| HOLD | 其他 |

两个函数：
- `generate_signals(df)` — 给整个 DataFrame 打信号列（用于回测分析）
- `get_latest_signal(df)` — 只看最后一根K线，返回 `TradeSignal`（用于模拟盘）

### backtest/engine.py
- 基于 `backtrader` 实现完整回测策略类 `BollingerMeanReversionStrategy`
- 内置止损/止盈/均线回归三种平仓条件
- 输出指标：总收益率、夏普比率、最大回撤、总交易次数、胜率

### risk/manager.py
`RiskManager` 类，职责：
- `can_open()` — 检查是否允许开仓（已持仓/超最大仓位数则拒绝）
- `calc_size()` — 根据总资产和单仓比例计算下单数量
- `record_open/close()` — 记录持仓状态（含入场价、止损线、止盈线）
- `check_exit()` — 实时检查是否触发止损或止盈

### broker/paper_trader.py
`PaperTrader` 类，模拟盘执行器：
- 连接币安 Testnet（`USE_TESTNET=True`）
- `run_once()` — 拉最新K线 → 生成信号 → 调用风控 → 市价下单
- `run_loop()` — 每 3600 秒（1根1h K线）循环执行一次

---

## 策略逻辑图

```
每根K线结束
     │
     ▼
拉取最新 K 线（fetcher）
     │
     ▼
计算布林带 + RSI（strategy/bollinger）
     │
     ├─ BUY 信号 ─→ 风控检查（can_open / calc_size）─→ 市价买入
     │
     ├─ SELL/CLOSE 信号 ─→ 有持仓? ─→ 市价卖出
     │
     └─ HOLD ─→ 检查止损/止盈 ─→ 触发则卖出
```

---

## 使用方式

```bash
cd C:\work\code\quant\trading

# 安装依赖
pip install -r requirements.txt

# 第一步：拉取历史数据（无需 API Key）
python main.py fetch

# 第二步：运行回测，查看策略表现
python main.py backtest

# 第三步：模拟盘（需要币安沙盒 API Key）
# 沙盒 Key 申请地址：https://testnet.binance.vision/
set BINANCE_API_KEY=你的key
set BINANCE_API_SECRET=你的secret
python main.py paper
```

---

## 待扩展方向

- [ ] 参数优化（网格搜索最优布林带周期/标准差）
- [ ] 多品种同时运行（BTC + ETH 各自独立信号）
- [ ] 做空支持（当前只做多）
- [ ] 通知推送（微信/钉钉/Telegram）
- [ ] Web 看板（持仓、收益曲线实时展示）
