"""個人分類習慣資料庫（非 tool 的部分）。

給 AI 呼叫的 tool 版本（save / get）在 tool.py。
"""

from __future__ import annotations

from config import PREFERENCES_DB
from utils import db


def init_preferences_db() -> None:
    with db(PREFERENCES_DB) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS category_preferences (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                keyword TEXT NOT NULL,
                category TEXT NOT NULL,
                person TEXT DEFAULT '',
                updated_at TEXT NOT NULL,
                UNIQUE(keyword, person)
            )
        """)


def find_preferred_category(item: str, person: str) -> tuple[str, str] | None:
    """依個人習慣找分類：成員專屬優先於通用，同層取最長的關鍵字。回傳 (分類, 關鍵字)。"""
    with db(PREFERENCES_DB) as conn:
        rows = conn.execute(
            "SELECT keyword, category, person FROM category_preferences "
            "WHERE person = '' OR person = ?",
            (person,),
        ).fetchall()

    matches = [
        (target != "", len(keyword), keyword, category)
        for keyword, category, target in rows
        if keyword and keyword.lower() in item.lower()
    ]
    if not matches:
        return None
    _, _, keyword, category = max(matches)
    return category, keyword
