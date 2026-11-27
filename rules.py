"""家規：SQLite 快取 + OpenAI File Search（Vector Store）。

給 AI 呼叫的 tool 版本（get_house_rules）在 tool.py。
"""

from __future__ import annotations

from datetime import datetime
from functools import cache

from openai import OpenAI

from config import MODEL, RULES_VERSION, TZ, VECTOR_STORE_ID, RuleTopic
from database import get_connection


@cache
def get_client() -> OpenAI:
    """延遲建立 OpenAI client，只有真的需要查家規時才初始化。"""
    return OpenAI()


# ------------------------------------------
# 家規快取資料庫
# ------------------------------------------

def init_rule_cache_db() -> None:
    """初始化 TiDB 家規快取，並清除舊版本快取。"""

    conn = get_connection()

    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS rule_cache (
                    topic VARCHAR(100) PRIMARY KEY,
                    content TEXT NOT NULL,
                    version VARCHAR(100) NOT NULL,
                    updated_at VARCHAR(40) NOT NULL
                )
            """)

            # 家規版本更新後，清除舊版快取
            cursor.execute(
                "DELETE FROM rule_cache WHERE version != %s",
                (RULES_VERSION,),
            )

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def get_cached_rule(topic: str) -> str | None:
    """從 TiDB 取得指定主題的家規快取。"""

    conn = get_connection()

    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT content
                FROM rule_cache
                WHERE topic = %s AND version = %s
                """,
                (topic, RULES_VERSION),
            )

            row = cursor.fetchone()

        return row["content"] if row else None

    finally:
        conn.close()


def save_cached_rule(topic: str, content: str) -> None:
    """將家規搜尋結果保存至 TiDB。"""

    conn = get_connection()

    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO rule_cache
                    (topic, content, version, updated_at)
                VALUES (%s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    content = VALUES(content),
                    version = VALUES(version),
                    updated_at = VALUES(updated_at)
                """,
                (
                    topic,
                    content,
                    RULES_VERSION,
                    datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S"),
                ),
            )

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()

# ------------------------------------------
# 家規查詢（快取 + Vector Store）
# ------------------------------------------

RULE_SEARCH_PROMPTS: dict[str, str] = {
    "monthly_budget": """
請完整搜尋家庭規則文件中與每月預算有關的內容。
包含：
1. 所有分類的每月預算金額。
2. 每月計算期間（每月 1 日至月底）。
3. 不同家庭成員的特殊預算限制。
4. 爸爸每月娛樂支出上限。
5. 各分類預算的適用對象。
6. 超出預算時的處理及提醒規則。

請保留原始金額、分類與適用對象。
不要自行推測、修改或編造任何規則。
""",
    "weekly_allowance": """
請完整搜尋家庭規則文件中與每週零用錢有關的內容。
包含：
1. 每週零用錢金額。
2. 適用的家庭成員。
3. 每週計算期間。
4. 其他家庭成員是否有不同規定。
請保留原始金額與適用對象，不要自行推測。
""",
    "large_purchase": """
請完整搜尋家庭規則文件中與大筆花費有關的內容。
包含：
1. 單筆消費金額門檻。
2. 超過門檻後的處理方式。
3. 媽媽是否有例外。
4. 爸爸是否有特殊限制。
5. 爸爸每月娛樂支出上限。
請保留原始金額與適用對象，不要自行推測。
""",
}


class RuleSearchError(Exception):
    """搜尋 Vector Store 失敗（訊息可直接顯示給使用者）。"""


def search_house_rules(topic: RuleTopic, question: str) -> str:
    """實際呼叫 OpenAI File Search 搜尋 Vector Store；失敗時丟出 RuleSearchError。"""
    if not VECTOR_STORE_ID or VECTOR_STORE_ID == "**":
        raise RuleSearchError("家規查詢失敗：尚未設定正確的 Vector Store ID。")
    if not MODEL:
        raise RuleSearchError("家規查詢失敗：尚未設定 MODEL。")

    search_prompt = f"""
你是家庭記帳小管家的家規檢索助手。

使用者問題：
{question}

搜尋主題：
{RULE_SEARCH_PROMPTS[topic]}

請根據 Vector Store 中的文件回答。
只整理文件中明確存在的規則。
如果文件沒有相關資料，請明確說明找不到，
不要自行編造規則。
"""

    try:
        response = get_client().responses.create(
            model=MODEL,
            input=search_prompt,
            reasoning={"effort": "low"},
            tools=[{"type": "file_search",
                "vector_store_ids": [VECTOR_STORE_ID],
                "max_num_results": 4,   # 只撈最相關的 4 個片段
                }],
        )
        content = response.output_text.strip()
    except Exception as e:
        raise RuleSearchError(f"家規查詢發生錯誤：{e}") from e

    if not content:
        raise RuleSearchError("家規查詢失敗：Vector Store 沒有回傳有效內容。")
    return content


def get_house_rules_text(topic: RuleTopic, question: str) -> str:
    """先查本機快取，沒有才搜尋 Vector Store（成功才寫入快取）。"""
    # 1. 先查本機快取
    cached = get_cached_rule(topic)
    if cached:
        return f"[TiDB 家規快取命中，不需要重新搜尋 Vector Store]\n{cached}"

    # 2. 沒有快取才搜尋 Vector Store，成功才寫入快取
    try:
        content = search_house_rules(topic, question)
    except RuleSearchError as e:
        return str(e)

    save_cached_rule(topic, content)
    return f"[首次搜尋完成，已保存至 TiDB 家規快取]\n{content}"
