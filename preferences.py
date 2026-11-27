"""個人分類習慣資料庫（TiDB 版本）。

給 AI 呼叫的 tool 版本（save / get）在 tool.py。
"""

from __future__ import annotations

from database import get_connection


def init_preferences_db() -> None:
    """初始化個人分類習慣資料表。"""

    conn = get_connection()

    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS category_preferences (
                    id BIGINT AUTO_INCREMENT PRIMARY KEY,
                    keyword VARCHAR(255) NOT NULL,
                    category VARCHAR(50) NOT NULL,
                    person VARCHAR(50) DEFAULT '',
                    updated_at VARCHAR(40) NOT NULL,
                    UNIQUE KEY unique_keyword_person (keyword, person)
                )
            """)

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def find_preferred_category(
    item: str,
    person: str
) -> tuple[str, str] | None:
    """依個人習慣找分類：成員專屬優先於通用，同層取最長的關鍵字。"""

    conn = get_connection()

    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT keyword, category, person
                FROM category_preferences
                WHERE person = '' OR person = %s
                """,
                (person,),
            )

            rows = cursor.fetchall()

    finally:
        conn.close()

    matches = [
        (target != "", len(keyword), keyword, category)
        for row in rows
        for keyword, category, target in [
            (row["keyword"], row["category"], row["person"])
        ]
        if keyword and keyword.lower() in item.lower()
    ]

    if not matches:
        return None

    _, _, keyword, category = max(matches)

    return category, keyword