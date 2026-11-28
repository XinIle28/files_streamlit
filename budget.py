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

    if not isinstance(budget, dict):
        raise ValueError("預算設定必須是字典格式")

    monthly = budget.get("monthly_budgets")

    if not isinstance(monthly, dict):
        raise ValueError("monthly_budgets 必須是字典格式")

    # 檢查是否缺少分類
    missing = [c for c in CATEGORIES if c not in monthly]

    if missing:
        raise ValueError(f"預算設定缺少分類：{'、'.join(missing)}")

    # 檢查是否出現未定義分類
    unknown = [c for c in monthly if c not in CATEGORIES]

    if unknown:
        raise ValueError(f"預算設定包含未知分類：{'、'.join(unknown)}")

    # 檢查預算金額
    bad = [c for c, v in monthly.items() if not _is_amount(v)]

    if bad:
        raise ValueError(
            f"預算金額必須是不小於 0 的整數：{'、'.join(bad)}"
        )

    # 檢查特殊限制格式
    special_limits = budget.get("special_limits", [])

    if not isinstance(special_limits, list):
        raise ValueError("special_limits 必須是清單格式")

    seen = set()

    for limit in special_limits:

        if not isinstance(limit, dict):
            raise ValueError(f"特殊限制格式錯誤：{limit}")

        if not {"person", "category", "limit"} <= limit.keys():
            raise ValueError(f"特殊限制缺少必要欄位：{limit}")

        person = limit["person"]
        category = limit["category"]
        amount = limit["limit"]

        if not isinstance(person, str) or not person.strip():
            raise ValueError("特殊限制的家庭成員不能為空")

        if category not in CATEGORIES:
            raise ValueError(f"特殊限制包含未知分類：{category}")

        if not _is_amount(amount):
            raise ValueError(
                f"特殊限制金額必須是不小於 0 的整數：{limit}"
            )

        # 同一個人、同一個分類只能有一筆限制
        key = (person.strip(), category)

        if key in seen:
            raise ValueError(
                f"{key[0]}的「{key[1]}」出現重複的特殊限制"
            )

        seen.add(key)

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
