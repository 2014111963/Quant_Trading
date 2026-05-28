"""
回测层：基于 backtrader，接入布林带均值回归策略
"""

import backtrader as bt
import pandas as pd
import numpy as np
from pathlib import Path

from config.settings import (
    BOLL_PERIOD, BOLL_STD, RSI_PERIOD,
    RSI_OVERSOLD, RSI_OVERBOUGHT,
    STOP_LOSS_PCT, TAKE_PROFIT_PCT,
    POSITION_SIZE_PCT,
    BACKTEST_INITIAL_CASH, BACKTEST_COMMISSION,
    BACKTEST_START, BACKTEST_END
)
from config.logger import get_logger

log = get_logger("backtest.engine")


# ── backtrader 策略 ────────────────────────────────────────────────────────────

class BollingerMeanReversionStrategy(bt.Strategy):
    params = dict(
        boll_period   = BOLL_PERIOD,
        boll_std      = BOLL_STD,
        rsi_period    = RSI_PERIOD,
        rsi_oversold  = RSI_OVERSOLD,
        rsi_overbought= RSI_OVERBOUGHT,
        stop_loss_pct = STOP_LOSS_PCT,
        take_profit_pct = TAKE_PROFIT_PCT,
        size_pct      = POSITION_SIZE_PCT,
    )

    def __init__(self):
        self.boll   = bt.indicators.BollingerBands(
            self.data.close,
            period=self.p.boll_period,
            devfactor=self.p.boll_std
        )
        self.rsi    = bt.indicators.RSI(self.data.close, period=self.p.rsi_period)
        self.order  = None
        self.entry_price = None
        self.trade_log = []

    def log(self, txt):
        dt = self.datas[0].datetime.date(0)
        log.info(f"{dt} {txt}")

    def notify_order(self, order):
        if order.status in [order.Submitted, order.Accepted]:
            return
        if order.status == order.Completed:
            side = "买入" if order.isbuy() else "卖出"
            self.log(f"{side} 成交: 价格={order.executed.price:.2f}, "
                     f"数量={order.executed.size:.6f}, "
                     f"手续费={order.executed.comm:.4f}")
            if order.isbuy():
                self.entry_price = order.executed.price
        self.order = None

    def notify_trade(self, trade):
        if trade.isclosed:
            pnl_pct = trade.pnlcomm / (self.entry_price * trade.size) * 100 if self.entry_price else 0
            self.log(f"交易结束 净盈亏={trade.pnlcomm:.4f}  ({pnl_pct:.2f}%)")
            self.trade_log.append({
                "close_date": self.datas[0].datetime.date(0),
                "pnl":        trade.pnlcomm,
            })

    def next(self):
        if self.order:
            return

        price = self.data.close[0]
        cash  = self.broker.getcash()

        # 计算本次可用仓位
        size = (cash * self.p.size_pct) / price

        in_position = self.position.size > 0

        if not in_position:
            # 做多信号：价格跌破下轨 且 RSI 超卖
            if price < self.boll.lines.bot[0] and self.rsi[0] < self.p.rsi_oversold:
                self.log(f"BUY 信号 价格={price:.2f} 下轨={self.boll.lines.bot[0]:.2f} RSI={self.rsi[0]:.1f}")
                self.order = self.buy(size=size)
        else:
            ep = self.entry_price or price
            # 止盈：回归均线或超过目标收益
            take_profit_triggered = price >= ep * (1 + self.p.take_profit_pct)
            mean_revert_triggered = price >= self.boll.lines.mid[0]
            # 止损
            stop_loss_triggered   = price <= ep * (1 - self.p.stop_loss_pct)
            # 超买反转
            sell_signal = price > self.boll.lines.top[0] and self.rsi[0] > self.p.rsi_overbought

            if stop_loss_triggered:
                self.log(f"止损 价格={price:.2f} 入场={ep:.2f}")
                self.order = self.close()
            elif take_profit_triggered or mean_revert_triggered or sell_signal:
                self.log(f"止盈/平仓 价格={price:.2f} 入场={ep:.2f}")
                self.order = self.close()


# ── 回测入口 ──────────────────────────────────────────────────────────────────

def run_backtest(df: pd.DataFrame,
                 start: str = BACKTEST_START,
                 end:   str = BACKTEST_END,
                 plot:  bool = True) -> dict:
    """
    df: load_klines() 返回的 DataFrame（index=DatetimeIndex, 列含 open/high/low/close/volume）
    返回: 包含核心指标的 dict
    """
    # 过滤时间范围
    df = df.loc[start:end].copy()
    if df.empty:
        log.error("回测数据为空，请先运行数据拉取")
        return {}

    log.info(f"回测区间: {df.index[0].date()} ~ {df.index[-1].date()}，共 {len(df)} 根K线")

    # 转为 backtrader 数据源
    data_feed = bt.feeds.PandasData(
        dataname=df,
        datetime=None,   # 使用 index 作为时间
        open="open",
        high="high",
        low="low",
        close="close",
        volume="volume",
        openinterest=-1
    )

    cerebro = bt.Cerebro()
    cerebro.adddata(data_feed)
    cerebro.addstrategy(BollingerMeanReversionStrategy)
    cerebro.broker.setcash(BACKTEST_INITIAL_CASH)
    cerebro.broker.setcommission(commission=BACKTEST_COMMISSION)

    # 分析器
    cerebro.addanalyzer(bt.analyzers.SharpeRatio,   _name="sharpe",   riskfreerate=0.02)
    cerebro.addanalyzer(bt.analyzers.DrawDown,       _name="drawdown")
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer,  _name="trades")
    cerebro.addanalyzer(bt.analyzers.Returns,        _name="returns")

    start_val = cerebro.broker.getvalue()
    results   = cerebro.run()
    end_val   = cerebro.broker.getvalue()
    strat     = results[0]

    # 提取指标
    sharpe   = strat.analyzers.sharpe.get_analysis().get("sharpenratio", None)
    dd       = strat.analyzers.drawdown.get_analysis()
    trades   = strat.analyzers.trades.get_analysis()
    total    = trades.get("total", {}).get("total", 0)
    won      = trades.get("won",   {}).get("total", 0)
    win_rate = won / total * 100 if total else 0

    report = {
        "起始资金":   start_val,
        "最终资金":   round(end_val, 2),
        "总收益率":   round((end_val - start_val) / start_val * 100, 2),
        "夏普比率":   round(sharpe, 3) if sharpe else "N/A",
        "最大回撤%":  round(dd.get("max", {}).get("drawdown", 0), 2),
        "总交易次数": total,
        "盈利次数":   won,
        "胜率%":      round(win_rate, 2),
    }

    log.info("═" * 40)
    log.info("回测结果：")
    for k, v in report.items():
        log.info(f"  {k}: {v}")
    log.info("═" * 40)

    if plot:
        try:
            Path("reports").mkdir(exist_ok=True)
            cerebro.plot(style="candle", iplot=False)
        except Exception as e:
            log.warning(f"图表生成失败（无显示器环境正常）: {e}")

    return report
