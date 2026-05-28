"""
数据层：从币安拉取 K 线，存入 SQLite，提供 DataFrame 查询接口
"""

import sqlite3
import time
from pathlib import Path
from datetime import datetime, timezone

import ccxt
import pandas as pd

from config.settings import (
    API_KEY, API_SECRET, USE_TESTNET,
    TIMEFRAME, LIMIT, DB_PATH
)
from config.logger import get_logger

log = get_logger("data.fetcher")


# ── 交易所连接 ────────────────────────────────────────────────────────────────

def get_exchange() -> ccxt.binance:
    exchange = ccxt.binance({
        "apiKey": API_KEY,
        "secret": API_SECRET,
        "enableRateLimit": True,
        "options": {"defaultType": "spot"},
    })
    if USE_TESTNET:
        exchange.set_sandbox_mode(True)
        log.info("使用币安沙盒（Testnet）")
    return exchange


# ── SQLite 存储 ───────────────────────────────────────────────────────────────

def _get_conn() -> sqlite3.Connection:
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(DB_PATH)


def _ensure_table(conn: sqlite3.Connection, table: str) -> None:
    conn.execute(f"""
        CREATE TABLE IF NOT EXISTS {table} (
            ts      INTEGER PRIMARY KEY,
            open    REAL NOT NULL,
            high    REAL NOT NULL,
            low     REAL NOT NULL,
            close   REAL NOT NULL,
            volume  REAL NOT NULL
        )
    """)
    conn.commit()


def _table_name(symbol: str, timeframe: str) -> str:
    return f"kline_{symbol.replace('/', '_')}_{timeframe}"


def save_klines(df: pd.DataFrame, symbol: str, timeframe: str) -> None:
    table = _table_name(symbol, timeframe)
    with _get_conn() as conn:
        _ensure_table(conn, table)
        df[["ts", "open", "high", "low", "close", "volume"]].to_sql(
            table, conn, if_exists="replace", index=False
        )
    log.info(f"存储 {len(df)} 条 {symbol} {timeframe} K线")


def load_klines(symbol: str, timeframe: str,
                start: str = None, end: str = None) -> pd.DataFrame:
    table = _table_name(symbol, timeframe)
    with _get_conn() as conn:
        try:
            df = pd.read_sql(f"SELECT * FROM {table} ORDER BY ts ASC", conn)
        except Exception:
            return pd.DataFrame()

    df["dt"] = pd.to_datetime(df["ts"], unit="ms", utc=True)
    df.set_index("dt", inplace=True)

    if start:
        df = df[df.index >= pd.Timestamp(start, tz="UTC")]
    if end:
        df = df[df.index <= pd.Timestamp(end, tz="UTC")]
    return df


# ── 数据拉取 ──────────────────────────────────────────────────────────────────

def fetch_klines(symbol: str,
                 timeframe: str = TIMEFRAME,
                 limit: int = LIMIT,
                 since_ms: int = None) -> pd.DataFrame:
    """从币安拉取 K 线，返回 DataFrame（列：ts open high low close volume）"""
    exchange = get_exchange()
    log.info(f"拉取 {symbol} {timeframe} K线，limit={limit}")
    try:
        raw = exchange.fetch_ohlcv(symbol, timeframe=timeframe,
                                   since=since_ms, limit=limit)
    except ccxt.NetworkError as e:
        log.error(f"网络错误: {e}")
        raise
    except ccxt.ExchangeError as e:
        log.error(f"交易所错误: {e}")
        raise

    df = pd.DataFrame(raw, columns=["ts", "open", "high", "low", "close", "volume"])
    return df


def fetch_and_save(symbol: str,
                   timeframe: str = TIMEFRAME,
                   limit: int = LIMIT) -> pd.DataFrame:
    df = fetch_klines(symbol, timeframe, limit)
    save_klines(df, symbol, timeframe)
    return df


def fetch_history(symbol: str,
                  timeframe: str = TIMEFRAME,
                  start: str = "2024-01-01",
                  end: str = None) -> pd.DataFrame:
    """分批拉取较长历史数据（币安单次最多 1000 条）"""
    exchange = get_exchange()
    tf_ms = exchange.parse_timeframe(timeframe) * 1000
    since_ms = int(pd.Timestamp(start, tz="UTC").timestamp() * 1000)
    end_ms = (int(pd.Timestamp(end, tz="UTC").timestamp() * 1000)
              if end else int(time.time() * 1000))

    all_rows = []
    batch = 1000
    log.info(f"开始拉取 {symbol} 历史数据: {start} → {end or 'now'}")

    while since_ms < end_ms:
        raw = exchange.fetch_ohlcv(symbol, timeframe=timeframe,
                                   since=since_ms, limit=batch)
        if not raw:
            break
        all_rows.extend(raw)
        since_ms = raw[-1][0] + tf_ms
        log.info(f"  已拉取 {len(all_rows)} 条，进度到 "
                 f"{datetime.fromtimestamp(raw[-1][0]/1000, tz=timezone.utc).date()}")
        time.sleep(exchange.rateLimit / 1000)

    df = pd.DataFrame(all_rows, columns=["ts", "open", "high", "low", "close", "volume"])
    df.drop_duplicates(subset="ts", inplace=True)
    save_klines(df, symbol, timeframe)
    log.info(f"历史数据拉取完成，共 {len(df)} 条")
    return df
