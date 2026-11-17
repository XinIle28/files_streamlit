"""通用小工具：日期、月份驗證、SQLite 連線。"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path

from config import MONTH_PATTERN, TZ


def get_today() -> date:
    return datetime.now(TZ).date()


def get_current_month() -> str:
    return get_today().strftime("%Y-%m")


def validate_month(month: str) -> bool:
    """檢查是否為 YYYY-MM。"""
    return bool(MONTH_PATTERN.fullmatch(month))


@contextmanager
def db(path: Path):
    """SQLite 連線：成功自動 commit、失敗自動 rollback，並確保連線關閉。

    （sqlite3 內建的 `with conn` 只管 commit，不會 close。）
    """
    conn = sqlite3.connect(path)
    try:
        with conn:
            yield conn
    finally:
        conn.close()
