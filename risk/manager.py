"""
风控层：仓位管理、资金分配、最大持仓数检查
"""

from config.settings import (
    POSITION_SIZE_PCT, STOP_LOSS_PCT,
    TAKE_PROFIT_PCT, MAX_POSITIONS
)
from config.logger import get_logger

log = get_logger("risk.manager")


class RiskManager:
    def __init__(self,
                 size_pct:       float = POSITION_SIZE_PCT,
                 stop_loss_pct:  float = STOP_LOSS_PCT,
                 take_profit_pct:float = TAKE_PROFIT_PCT,
                 max_positions:  int   = MAX_POSITIONS):
        self.size_pct        = size_pct
        self.stop_loss_pct   = stop_loss_pct
        self.take_profit_pct = take_profit_pct
        self.max_positions   = max_positions
        self._positions: dict[str, dict] = {}   # symbol → {size, entry_price}

    # ── 仓位检查 ──────────────────────────────────────────────────────────────

    def can_open(self, symbol: str) -> bool:
        if symbol in self._positions:
            log.warning(f"{symbol} 已有持仓，跳过开仓")
            return False
        if len(self._positions) >= self.max_positions:
            log.warning(f"已达最大持仓数 {self.max_positions}，跳过")
            return False
        return True

    def calc_size(self, total_equity: float, price: float) -> float:
        """根据总资产计算本次下单数量"""
        usdt_amount = total_equity * self.size_pct
        size = usdt_amount / price
        log.info(f"仓位计算: 总资产={total_equity:.2f}, 单仓={usdt_amount:.2f} USDT, "
                 f"数量={size:.6f}")
        return size

    # ── 开/平仓记录 ──────────────────────────────────────────────────────────

    def record_open(self, symbol: str, size: float, entry_price: float) -> None:
        self._positions[symbol] = {
            "size":        size,
            "entry_price": entry_price,
            "stop_loss":   entry_price * (1 - self.stop_loss_pct),
            "take_profit": entry_price * (1 + self.take_profit_pct),
        }
        log.info(f"开仓记录 {symbol}: 入场={entry_price:.2f}, "
                 f"止损={self._positions[symbol]['stop_loss']:.2f}, "
                 f"止盈={self._positions[symbol]['take_profit']:.2f}")

    def record_close(self, symbol: str) -> None:
        if symbol in self._positions:
            del self._positions[symbol]
            log.info(f"平仓记录 {symbol}")

    # ── 实时检查是否触发止损/止盈 ────────────────────────────────────────────

    def check_exit(self, symbol: str, current_price: float) -> str | None:
        """返回 'stop_loss' / 'take_profit' / None"""
        pos = self._positions.get(symbol)
        if not pos:
            return None
        if current_price <= pos["stop_loss"]:
            log.warning(f"{symbol} 触发止损: 当前={current_price:.2f}, "
                        f"止损线={pos['stop_loss']:.2f}")
            return "stop_loss"
        if current_price >= pos["take_profit"]:
            log.info(f"{symbol} 触发止盈: 当前={current_price:.2f}, "
                     f"止盈线={pos['take_profit']:.2f}")
            return "take_profit"
        return None

    @property
    def positions(self) -> dict:
        return self._positions.copy()
