"""結構化預算設定（data/budget.json）：預設值、驗證、讀寫。

由 Python 比對預算，不讓 AI 讀文字算金額。
"""

from __future__ import annotations

import json

from config import BUDGET_FILE, CATEGORIES

# 預設值取自家規文件（Vector Store）的每月預算與特殊限制。
# 首次啟動會自動寫入 data/budget.json；之後家規有調整，請直接修改該檔。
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


def write_budget(budget: dict) -> None:
    """原子寫入 budget.json。"""
    tmp = BUDGET_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(budget, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(BUDGET_FILE)


def init_budget_file() -> None:
    """預算檔不存在、或是空檔時，寫入預設值（有內容的檔案不會被覆蓋）。"""
    try:
        missing_or_empty = (
            not BUDGET_FILE.exists()
            or not BUDGET_FILE.read_text(encoding="utf-8-sig").strip()
        )
    except (OSError, UnicodeDecodeError):
        missing_or_empty = False  # 讀不了的檔案交給 load_budget 回報原因

    if missing_or_empty:
        write_budget(DEFAULT_BUDGET)


def _is_amount(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def validate_budget(budget: dict) -> dict:
    """驗證預算資料結構；有問題丟出 ValueError，沒問題原樣回傳。"""
    monthly = budget.get("monthly_budgets", {})
    missing = [c for c in CATEGORIES if c not in monthly]
    if missing:
        raise ValueError(f"預算設定檔缺少分類：{'、'.join(missing)}")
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
    """讀取並驗證 budget.json；格式有誤時給出明確的錯誤訊息。"""
    init_budget_file()  # 檔案不見或被清空時，自動補上預設值

    try:
        # utf-8-sig：Windows 記事本存檔常帶 BOM，一併相容
        budget = json.loads(BUDGET_FILE.read_text(encoding="utf-8-sig"))
    except UnicodeDecodeError:
        raise ValueError(
            f"預算設定檔不是 UTF-8 編碼（{BUDGET_FILE}），請另存為 UTF-8，"
            "或刪除該檔後重新啟動以產生預設檔。"
        ) from None
    except json.JSONDecodeError as e:
        raise ValueError(
            f"預算設定檔 JSON 格式錯誤（{BUDGET_FILE}）：{e}。"
            "請修正該檔，或刪除該檔後重新啟動以產生預設檔。"
        ) from None

    return validate_budget(budget)
