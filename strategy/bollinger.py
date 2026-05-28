"""
策略层：布林带均值回归信号
- 价格跌破下轨 + RSI 超卖 → 做多信号
- 价格突破上轨 + RSI 超买 → 做空/平多信号
- 价格回归中轨 → 止盈平仓
"""

import pandas as pd
import numpy as np
from dataclasses import dataclass
from enum import Enum

from config.settings import (
    BOLL_PERIOD, BOLL_STD,
    RSI_PERIOD, RSI_OVERSOLD, RSI_OVERBOUGHT
)
from config.logger import get_logger

log = get_logger("strategy.bollinger")


class Signal(Enum):
    BUY   = "BUY"
    SELL  = "SELL"
    CLOSE = "CLOSE"
    HOLD  = "HOLD"


@dataclass
class TradeSignal:
    signal:    Signal
    price:     float
    timestamp: pd.Timestamp
    reason:    str


# ── 指标计算 ──────────────────────────────────────────────────────────────────

def calc_bollinger(df: pd.DataFrame,
                   period: int = BOLL_PERIOD,
                   std_mult: float = BOLL_STD) -> pd.DataFrame:
    df = df.copy()
    df["ma"]    = df["close"].rolling(period).mean()
    df["std"]   = df["close"].rolling(period).std()
    df["upper"] = df["ma"] + std_mult * df["std"]
    df["lower"] = df["ma"] - std_mult * df["std"]
    df["bw"]    = (df["upper"] - df["lower"]) / df["ma"]  # 带宽（波动率参考）
    return df


def calc_rsi(df: pd.DataFrame, period: int = RSI_PERIOD) -> pd.DataFrame:
    df = df.copy()
    delta = df["close"].diff()
    gain  = delta.clip(lower=0)
    loss  = -delta.clip(upper=0)
    avg_gain = gain.ewm(com=period - 1, min_periods=period).mean()
    avg_loss = loss.ewm(com=period - 1, min_periods=period).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    df["rsi"] = 100 - 100 / (1 + rs)
    return df


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    df = calc_bollinger(df)
    df = calc_rsi(df)
    return df


# ── 信号生成 ──────────────────────────────────────────────────────────────────

def generate_signals(df: pd.DataFrame) -> pd.DataFrame:
    """在 DataFrame 上打信号列，返回含 signal 列的 DataFrame"""
    df = add_indicators(df)
    df["signal"] = Signal.HOLD.value

    close  = df["close"]
    upper  = df["upper"]
    lower  = df["lower"]
    ma     = df["ma"]
    rsi    = df["rsi"]

    # 做多：收盘价跌破下轨 且 RSI 超卖
    buy_cond = (close < lower) & (rsi < RSI_OVERSOLD)

    # 平多/做空：收盘价突破上轨 且 RSI 超买
    sell_cond = (close > upper) & (rsi > RSI_OVERBOUGHT)

    # 回归中轨（浮盈平仓）
    close_long  = (close >= ma)   # 持多单，价格回到均线上方平仓
    close_short = (close <= ma)   # 持空单，价格回到均线下方平仓

    df.loc[buy_cond,  "signal"] = Signal.BUY.value
    df.loc[sell_cond, "signal"] = Signal.SELL.value

    log.debug(f"信号统计: BUY={buy_cond.sum()}, SELL={sell_cond.sum()}")
    return df


def get_latest_signal(df: pd.DataFrame) -> TradeSignal:
    """获取最新一根K线的交易信号（用于实时/模拟盘）"""
    df = add_indicators(df)
    latest = df.iloc[-1]

    close = latest["close"]
    upper = latest["upper"]
    lower = latest["lower"]
    ma    = latest["ma"]
    rsi   = latest["rsi"]
    ts    = df.index[-1] if hasattr(df.index[-1], 'timestamp') else pd.Timestamp.now()

    if close < lower and rsi < RSI_OVERSOLD:
        return TradeSignal(Signal.BUY, close, ts,
                           f"价格({close:.2f}) < 下轨({lower:.2f}), RSI={rsi:.1f}")
    if close > upper and rsi > RSI_OVERBOUGHT:
        return TradeSignal(Signal.SELL, close, ts,
                           f"价格({close:.2f}) > 上轨({upper:.2f}), RSI={rsi:.1f}")
    if abs(close - ma) / ma < 0.005:  # 距均线 0.5% 以内，视为回归
        return TradeSignal(Signal.CLOSE, close, ts,
                           f"价格({close:.2f}) 回归均线({ma:.2f})")

    return TradeSignal(Signal.HOLD, close, ts, "无信号")
