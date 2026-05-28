"""
主入口：支持三种模式
  python main.py fetch    — 拉取历史数据
  python main.py backtest — 运行回测
  python main.py paper    — 启动模拟盘
"""

import sys

def cmd_fetch():
    from data.fetcher import fetch_history
    from config.settings import SYMBOLS, TIMEFRAME, BACKTEST_START

    for symbol in SYMBOLS:
        print(f"\n正在拉取 {symbol} 历史K线...")
        df = fetch_history(symbol, TIMEFRAME, start=BACKTEST_START)
        print(f"  完成: {len(df)} 条数据")


def cmd_backtest():
    from data.fetcher import load_klines
    from backtest.engine import run_backtest
    from config.settings import DEFAULT_SYMBOL, TIMEFRAME, BACKTEST_START, BACKTEST_END

    print(f"\n加载 {DEFAULT_SYMBOL} K线数据...")
    df = load_klines(DEFAULT_SYMBOL, TIMEFRAME,
                     start=BACKTEST_START, end=BACKTEST_END)
    if df.empty:
        print("数据不存在，请先运行: python main.py fetch")
        return

    print(f"开始回测（{BACKTEST_START} ~ {BACKTEST_END}）...")
    report = run_backtest(df, start=BACKTEST_START, end=BACKTEST_END, plot=True)

    print("\n" + "═" * 40)
    print("回测结果汇总")
    print("═" * 40)
    for k, v in report.items():
        print(f"  {k}: {v}")


def cmd_paper():
    from broker.paper_trader import PaperTrader
    from config.settings import DEFAULT_SYMBOL

    trader = PaperTrader(symbol=DEFAULT_SYMBOL)
    trader.run_loop(interval_seconds=3600)


COMMANDS = {
    "fetch":    cmd_fetch,
    "backtest": cmd_backtest,
    "paper":    cmd_paper,
}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print("用法: python main.py [fetch | backtest | paper]")
        print("  fetch    — 拉取历史K线数据")
        print("  backtest — 运行历史回测")
        print("  paper    — 启动模拟盘")
        sys.exit(1)

    COMMANDS[sys.argv[1]]()
