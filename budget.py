"""結構化預算設定（存放在 TiDB 的 budget_settings 表）：預設值、驗證、讀寫。

由 Python 比對預算，不讓 AI 讀文字算金額。
"""

from __future__ import annotations

import copy
import json
from datetime import datetime

from config import CATEGORIES, TZ
from database import get_connection

BUDGET_KEY = "default"

# 預設值取自家規文件（Vector Store）的每月預算與特殊限制。
# 首次啟動、TiDB 裡還沒有預算時自動寫入；之後家規有調整，按「更新家規」會更新。
DEFAULT_BUDGET = {
    "monthly_budgets": {
        "餐飲": 8000,
        "交通": 2000,
        "日用品": 5000,
        "娛樂": 3000,
        "居家": 4000,
        "其他": 2000,
    },
    "special_limits": [
        {"person": "爸爸", "category": "娛樂", "limit": 2000},
    ],
}


def _now() -> str:
    return datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S")


def write_budget(budget: dict) -> None:
    """驗證後寫入 TiDB；同一個 key 重複寫入會更新，不會變成兩列。"""
    budget = validate_budget(budget)

    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO budget_settings (setting_key, content, updated_at)
                VALUES (%s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    content = VALUES(content),
                    updated_at = VALUES(updated_at)
                """,
                (BUDGET_KEY, json.dumps(budget, ensure_ascii=False), _now()),
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_budget_storage() -> None:
    """TiDB 裡還沒有預算時才寫入預設值，已有內容不會被覆蓋。

    函式名稱沿用舊的，這樣 chat.py 不用改。
    """
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT IGNORE INTO budget_settings
                    (setting_key, content, updated_at)
                VALUES (%s, %s, %s)
                """,
                (
                    BUDGET_KEY,
                    json.dumps(copy.deepcopy(DEFAULT_BUDGET), ensure_ascii=False),
                    _now(),
                ),
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _is_amount(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def validate_budget(budget: dict) -> dict:
    """驗證預算資料結構；有問題丟出 ValueError，沒問題原樣回傳。"""
    monthly = budget.get("monthly_budgets", {})
    missing = [c for c in CATEGORIES if c not in monthly]
    if missing:
        raise ValueError(f"預算設定缺少分類：{'、'.join(missing)}")
    bad = [c for c, v in monthly.items() if not _is_amount(v)]
    if bad:
        raise ValueError(f"預算金額必須是不小於 0 的整數：{'、'.join(bad)}")

    for limit in budget.get("special_limits", []):
        if (
            not {"person", "category", "limit"} <= limit.keys()
            or limit["category"] not in CATEGORIES
            or not _is_amount(limit["limit"])
        ):
            raise ValueError(f"特殊限制格式錯誤：{limit}")

    return budget


def load_budget() -> dict:
    """從 TiDB 讀取並驗證預算；格式有誤時給出明確的錯誤訊息。"""
    init_budget_storage()  # 資料表是空的時，自動補上預設值

    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT content FROM budget_settings WHERE setting_key = %s",
                (BUDGET_KEY,),
            )
            row = cursor.fetchone()
    finally:
        conn.close()

    if not row:
        raise ValueError("TiDB 中找不到預算設定。")

    try:
        budget = json.loads(row["content"])
    except json.JSONDecodeError as e:
        raise ValueError(
            f"TiDB 中的預算設定 JSON 格式錯誤：{e}。"
            "請到資料庫刪除 budget_settings 中 setting_key = 'default' 那一列，"
            "重新啟動後會自動產生預設值。"
        ) from None

    return validate_budget(budget)
