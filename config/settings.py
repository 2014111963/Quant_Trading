"""
全局配置：交易对、参数、API 凭证
"""

# ── 交易所 ──────────────────────────────────────────────
EXCHANGE = "binance"
USE_TESTNET = True  # True=沙盒模拟盘, False=实盘

# 从环境变量读取，不要硬编码到代码里
import os
API_KEY    = os.getenv("BINANCE_API_KEY", "")
API_SECRET = os.getenv("BINANCE_API_SECRET", "")

# ── 交易对 ──────────────────────────────────────────────
SYMBOLS = ["BTC/USDT", "ETH/USDT"]
DEFAULT_SYMBOL = "BTC/USDT"
TIMEFRAME = "1h"          # K线周期：1m 5m 15m 1h 4h 1d
LIMIT     = 500           # 每次拉取K线数量

# ── 均值回归策略参数（布林带）──────────────────────────
BOLL_PERIOD = 20          # 布林带周期
BOLL_STD    = 2.0         # 标准差倍数
RSI_PERIOD  = 14          # RSI 过滤周期
RSI_OVERSOLD  = 35        # RSI 超卖阈值（做多信号辅助）
RSI_OVERBOUGHT = 65       # RSI 超买阈值（做空信号辅助）

# ── 风控参数 ────────────────────────────────────────────
POSITION_SIZE_PCT = 0.10  # 单笔仓位占总资金比例（10%）
STOP_LOSS_PCT     = 0.03  # 止损比例（3%）
TAKE_PROFIT_PCT   = 0.06  # 止盈比例（6%）
MAX_POSITIONS     = 3     # 最大同时持仓数

# ── 回测参数 ────────────────────────────────────────────
BACKTEST_INITIAL_CASH = 10_000   # 初始资金（USDT）
BACKTEST_COMMISSION   = 0.001    # 手续费 0.1%
BACKTEST_START = "2024-01-01"
BACKTEST_END   = "2025-01-01"

# ── 数据存储 ────────────────────────────────────────────
DB_PATH = "data/market.db"

# ── 日志 ────────────────────────────────────────────────
LOG_LEVEL = "INFO"
LOG_FILE  = "logs/trading.log"
