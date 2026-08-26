"""
لایه دیتابیس - ذخیره‌سازی ساده روی SQLite (بدون نیاز به سرور جدا)
"""
import sqlite3
import pandas as pd
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "database.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS options_data (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    dataset TEXT NOT NULL,
    quote_date TEXT NOT NULL,
    symbol TEXT,
    underlying TEXT NOT NULL,
    option_type TEXT NOT NULL,      -- 'call' یا 'put'
    strike REAL NOT NULL,
    expiry TEXT NOT NULL,
    dte INTEGER,
    close REAL,
    bid REAL,
    ask REAL,
    volume INTEGER,
    open_interest INTEGER,
    iv REAL,
    delta REAL,
    gamma REAL,
    theta REAL,
    vega REAL,
    rho REAL
);
CREATE INDEX IF NOT EXISTS idx_underlying ON options_data(underlying);
CREATE INDEX IF NOT EXISTS idx_dataset ON options_data(dataset);
CREATE INDEX IF NOT EXISTS idx_quote_date ON options_data(quote_date);

CREATE TABLE IF NOT EXISTS underlying_data (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    dataset TEXT NOT NULL,
    quote_date TEXT NOT NULL,
    underlying TEXT NOT NULL,
    close REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_u_underlying ON underlying_data(underlying);
CREATE INDEX IF NOT EXISTS idx_u_quote_date ON underlying_data(quote_date);
"""


def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA)
    return conn


def save_dataframe(df: pd.DataFrame, dataset_name: str, replace_existing: bool = True):
    """ذخیره یک DataFrame تمیزشده در دیتابیس تحت یک نام Dataset مشخص."""
    conn = get_connection()
    try:
        if replace_existing:
            conn.execute("DELETE FROM options_data WHERE dataset = ?", (dataset_name,))
        df = df.copy()
        df["dataset"] = dataset_name
        cols = [
            "dataset", "quote_date", "symbol", "underlying", "option_type",
            "strike", "expiry", "dte", "close", "bid", "ask",
            "volume", "open_interest", "iv",
            "delta", "gamma", "theta", "vega", "rho",
        ]
        for c in cols:
            if c not in df.columns:
                df[c] = None
        df[cols].to_sql("options_data", conn, if_exists="append", index=False)
        conn.commit()
        return len(df)
    finally:
        conn.close()


def save_underlying_dataframe(df: pd.DataFrame, dataset_name: str, replace_existing: bool = True):
    """ذخیره قیمت دارایی پایه (برای استفاده در محاسبه Greeks و Backtest)."""
    conn = get_connection()
    try:
        if replace_existing:
            conn.execute("DELETE FROM underlying_data WHERE dataset = ?", (dataset_name,))
        df = df.copy()
        df["dataset"] = dataset_name
        cols = ["dataset", "quote_date", "underlying", "close"]
        for c in cols:
            if c not in df.columns:
                df[c] = None
        df[cols].to_sql("underlying_data", conn, if_exists="append", index=False)
        conn.commit()
        return len(df)
    finally:
        conn.close()


def load_underlying_data(dataset_name: str = None, underlying: str = None) -> pd.DataFrame:
    conn = get_connection()
    try:
        q = "SELECT * FROM underlying_data WHERE 1=1"
        params = []
        if dataset_name:
            q += " AND dataset = ?"
            params.append(dataset_name)
        if underlying:
            q += " AND underlying = ?"
            params.append(underlying)
        return pd.read_sql(q, conn, params=params)
    finally:
        conn.close()


def list_datasets():
    conn = get_connection()
    try:
        q = """
        SELECT dataset,
               COUNT(*) AS rows,
               MIN(quote_date) AS from_date,
               MAX(quote_date) AS to_date,
               COUNT(DISTINCT underlying) AS underlyings
        FROM options_data
        GROUP BY dataset
        ORDER BY to_date DESC
        """
        return pd.read_sql(q, conn)
    finally:
        conn.close()


def delete_dataset(dataset_name: str):
    conn = get_connection()
    try:
        conn.execute("DELETE FROM options_data WHERE dataset = ?", (dataset_name,))
        conn.commit()
    finally:
        conn.close()


def list_underlyings(dataset_name: str = None):
    conn = get_connection()
    try:
        if dataset_name:
            q = "SELECT DISTINCT underlying FROM options_data WHERE dataset = ? ORDER BY underlying"
            return pd.read_sql(q, conn, params=(dataset_name,))["underlying"].tolist()
        q = "SELECT DISTINCT underlying FROM options_data ORDER BY underlying"
        return pd.read_sql(q, conn)["underlying"].tolist()
    finally:
        conn.close()


def load_data(dataset_name: str = None, underlying: str = None,
              quote_date: str = None, expiry: str = None) -> pd.DataFrame:
    conn = get_connection()
    try:
        q = "SELECT * FROM options_data WHERE 1=1"
        params = []
        if dataset_name:
            q += " AND dataset = ?"
            params.append(dataset_name)
        if underlying:
            q += " AND underlying = ?"
            params.append(underlying)
        if quote_date:
            q += " AND quote_date = ?"
            params.append(quote_date)
        if expiry:
            q += " AND expiry = ?"
            params.append(expiry)
        return pd.read_sql(q, conn, params=params)
    finally:
        conn.close()
