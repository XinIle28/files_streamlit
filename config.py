"""基本設定：環境變數、路徑、常數、共用型別。

這個檔案不依賴專案內的其他模組，其他模組都可以安全地從這裡匯入。
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Literal, get_args
from zoneinfo import ZoneInfo

from agents import ModelSettings
from dotenv import load_dotenv
from openai.types.shared import Reasoning

load_dotenv()

MODEL = os.getenv("MODEL")
# 守門員每則訊息都會跑一次，可在 .env 另設較小、較便宜的模型；沒設就沿用 MODEL
GUARDRAIL_MODEL = os.getenv("GUARDRAIL_MODEL") or MODEL
VECTOR_STORE_ID = os.getenv("VECTOR_STORE_ID")

REASONING_EFFORT = os.getenv("REASONING_EFFORT", "low")
GUARDRAIL_REASONING_EFFORT = os.getenv("GUARDRAIL_REASONING_EFFORT", "low")

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

CSV_FILE = DATA_DIR / "expenses.csv"
CONVERSATION_DB = DATA_DIR / "conversations.db"  # 對話記憶
PREFERENCES_DB = DATA_DIR / "preferences.db"     # 個人分類習慣
RULE_CACHE_DB = DATA_DIR / "rule_cache.db"       # 家規快取
BUDGET_FILE = DATA_DIR / "budget.json"           # 結構化預算設定（月報、預算查詢的唯一來源）

# 家規版本：修改版本號會清除所有舊快取
RULES_VERSION = "2026-11-12-v1"

TZ = ZoneInfo("Asia/Taipei")

Category = Literal["餐飲", "交通", "日用品", "娛樂", "居家", "其他"]
CATEGORIES: tuple[str, ...] = get_args(Category)  # 與 Category 單一來源，避免兩份清單不同步

RuleTopic = Literal["monthly_budget", "weekly_allowance", "large_purchase"]

CSV_FIELDS = ["id", "date", "person", "amount", "category", "item"]

MONTH_PATTERN = re.compile(r"\d{4}-(0[1-9]|1[0-2])")


def settings(effort: str) -> ModelSettings:
    """建立 Agent 的 model_settings（推理強度）。"""
    return ModelSettings(reasoning=Reasoning(effort=effort))
