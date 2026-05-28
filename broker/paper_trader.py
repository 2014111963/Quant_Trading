"""
模拟盘：每根K线结束后获取最新信号，通过 ccxt 向币安沙盒下单
"""

import time

from data.fetcher import get_exchange, fetch_klines, load_klines
from strategy.bollinger import get_latest_signal, Signal
from risk.manager import RiskManager
from config.settings import (
    DEFAULT_SYMBOL, TIMEFRAME, LIMIT,
    BACKTEST_INITIAL_CASH
)
from config.logger import get_logger

log = get_logger("broker.paper")


class PaperTrader:
    def __init__(self, symbol: str = DEFAULT_SYMBOL):
        self.symbol   = symbol
        self.exchange = get_exchange()
        self.risk     = RiskManager()
        self._equity  = float(BACKTEST_INITIAL_CASH)  # 模拟资金（沙盒账户余额覆盖此值）

    # ── 账户信息 ──────────────────────────────────────────────────────────────

    def get_equity(self) -> float:
        try:
            balance = self.exchange.fetch_balance()
            usdt = balance["free"].get("USDT", 0)
            log.info(f"沙盒账户 USDT 余额: {usdt:.2f}")
            return float(usdt)
        except Exception as e:
            log.warning(f"余额查询失败，使用本地记录: {e}")
            return self._equity

    # ── 下单 ─────────────────────────────────────────────────────────────────

    def place_buy(self, size: float) -> dict | None:
        try:
            order = self.exchange.create_market_buy_order(self.symbol, size)
            log.info(f"买入成功: {order}")
            return order
        except Exception as e:
            log.error(f"买入失败: {e}")
            return None

    def place_sell(self, size: float) -> dict | None:
        try:
            order = self.exchange.create_market_sell_order(self.symbol, size)
            log.info(f"卖出成功: {order}")
            return order
        except Exception as e:
            log.error(f"卖出失败: {e}")
            return None

    # ── 主循环（每根K线触发一次）────────────────────────────────────────────

    def run_once(self) -> None:
        """拉最新K线 → 生成信号 → 执行"""
        df = fetch_klines(self.symbol, TIMEFRAME, LIMIT)
        if df.empty:
            log.warning("K线数据为空，跳过")
            return

        import pandas as pd
        df["dt"] = pd.to_datetime(df["ts"], unit="ms", utc=True)
        df.set_index("dt", inplace=True)

        signal = get_latest_signal(df)
        log.info(f"最新信号: {signal.signal.value} | {signal.reason}")

        equity = self.get_equity()

        if signal.signal == Signal.BUY:
            if self.risk.can_open(self.symbol):
                size = self.risk.calc_size(equity, signal.price)
                order = self.place_buy(size)
                if order:
                    filled_price = order.get("average") or signal.price
                    self.risk.record_open(self.symbol, size, filled_price)

        elif signal.signal in (Signal.SELL, Signal.CLOSE):
            pos = self.risk.positions.get(self.symbol)
            if pos:
                order = self.place_sell(pos["size"])
                if order:
                    self.risk.record_close(self.symbol)

        else:
            # 检查止损/止盈
            exit_reason = self.risk.check_exit(self.symbol, signal.price)
            if exit_reason:
                pos = self.risk.positions.get(self.symbol)
                if pos:
                    order = self.place_sell(pos["size"])
                    if order:
                        self.risk.record_close(self.symbol)

    def run_loop(self, interval_seconds: int = 3600) -> None:
        """持续运行，每 interval_seconds 秒执行一次（默认 1 小时=1根1h K线）"""
        log.info(f"模拟盘启动: {self.symbol} {TIMEFRAME}, 间隔={interval_seconds}s")
        while True:
            try:
                self.run_once()
            except KeyboardInterrupt:
                log.info("手动停止")
                break
            except Exception as e:
                log.error(f"主循环异常: {e}", exc_info=True)
            log.info(f"等待 {interval_seconds}s 后下一次执行...")
            time.sleep(interval_seconds)
