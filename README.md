# 量化交易程序

基于布林带均值回归策略的加密货币自动交易系统（币安现货）。

## 快速开始

```bash
cd C:\work\code\quant\trading

# 1. 安装依赖
pip install -r requirements.txt

# 2. 配置 API（可选，回测不需要）
set BINANCE_API_KEY=你的key
set BINANCE_API_SECRET=你的secret

# 3. 拉取历史数据
python main.py fetch

# 4. 运行回测
python main.py backtest

# 5. 启动模拟盘（需要沙盒 API Key）
python main.py paper
```

## 项目结构

```
trading/
├── main.py              入口（fetch / backtest / paper）
├── config/
│   ├── settings.py      全局参数配置
│   └── logger.py        日志
├── data/
│   └── fetcher.py       币安K线拉取 + SQLite存储
├── strategy/
│   └── bollinger.py     布林带均值回归信号
├── backtest/
│   └── engine.py        backtrader 回测引擎
├── risk/
│   └── manager.py       仓位管理、止损止盈
├── broker/
│   └── paper_trader.py  模拟盘执行器
├── data/                SQLite 数据库
├── logs/                日志文件
└── reports/             回测报告
```

## 策略逻辑

**布林带均值回归**：
- 买入：收盘价 < 下轨 且 RSI < 35（超卖）
- 卖出：收盘价 > 上轨 且 RSI > 65（超买）
- 平仓：价格回归均线 或 触发止损(3%) / 止盈(6%)

## 关键参数（config/settings.py）

| 参数 | 默认值 | 说明 |
|------|--------|------|
| BOLL_PERIOD | 20 | 布林带周期 |
| BOLL_STD | 2.0 | 标准差倍数 |
| POSITION_SIZE_PCT | 10% | 单笔仓位比例 |
| STOP_LOSS_PCT | 3% | 止损 |
| TAKE_PROFIT_PCT | 6% | 止盈 |
| MAX_POSITIONS | 3 | 最大持仓数 |

## 获取币安沙盒 API Key

1. 访问 https://testnet.binance.vision/
2. 用 GitHub 账号登录
3. 生成 API Key/Secret
4. 设置环境变量后运行模拟盘
