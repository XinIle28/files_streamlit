
"""TiDB Cloud 資料庫連線"""

import os
import pymysql
from config import BASE_DIR


CA_CERT_PATH = BASE_DIR / "tidb-ca.pem"


def get_connection():
    """建立 TiDB Cloud MySQL 連線"""

    required_settings = [
        "TIDB_HOST",
        "TIDB_PORT",
        "TIDB_USER",
        "TIDB_PASSWORD",
        "TIDB_DATABASE",
    ]

    missing = [
        key for key in required_settings
        if not os.getenv(key)
    ]

    if missing:
        raise ValueError(
            f"缺少資料庫環境變數：{', '.join(missing)}"
        )

    if not CA_CERT_PATH.exists():
        raise FileNotFoundError(
            f"找不到 TiDB CA 憑證：{CA_CERT_PATH}"
        )

    return pymysql.connect(
        host=os.getenv("TIDB_HOST"),
        port=int(os.getenv("TIDB_PORT", "4000")),
        user=os.getenv("TIDB_USER"),
        password=os.getenv("TIDB_PASSWORD"),
        database=os.getenv("TIDB_DATABASE"),
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        connect_timeout=10,
        ssl={
            "ca": str(CA_CERT_PATH)
        },
    )


def test_connection():
    """測試資料庫連線"""

    conn = get_connection()

    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT VERSION() AS version")
            result = cursor.fetchone()

        return result
    finally:
        conn.close()



def init_db():
    """建立家庭記帳所需的 TiDB 資料表"""

    conn = get_connection()

    try:
        with conn.cursor() as cursor:

            # 1. 記帳紀錄
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS expenses (
                    id VARCHAR(64) PRIMARY KEY,
                    date DATE NOT NULL,
                    person VARCHAR(50) NOT NULL,
                    amount DECIMAL(12, 2) NOT NULL,
                    category VARCHAR(50) NOT NULL,
                    item VARCHAR(255) NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # 2. 個人分類習慣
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

            # 3. 家規快取
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS rule_cache (
                    topic VARCHAR(100) PRIMARY KEY,
                    content TEXT NOT NULL,
                    version VARCHAR(100) NOT NULL,
                    updated_at VARCHAR(40) NOT NULL
                )
            """)
            # 4. 預算設定（整份 JSON 存一列）
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS budget_settings (
                    setting_key VARCHAR(50) PRIMARY KEY,
                    content TEXT NOT NULL,
                    updated_at VARCHAR(40) NOT NULL
                )
            """)

            # 5. Demo 全域每日用量計數
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS demo_usage (
                    usage_date DATE PRIMARY KEY,
                    count INT NOT NULL DEFAULT 0
                )
            """)

        conn.commit()
        print("TiDB 資料表建立成功！")

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()



def try_consume_demo_quota(daily_limit: int = 100) -> bool:
    """全域每日上限：今天總呼叫未達上限才 +1 並回傳 True，達上限回傳 False。

    用 INSERT ... ON DUPLICATE KEY UPDATE 原子遞增，避免多人同時送出時超額。
    """
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                INSERT INTO demo_usage (usage_date, count) VALUES (CURDATE(), 1)
                ON DUPLICATE KEY UPDATE count = count + 1
            """)
            cursor.execute(
                "SELECT count FROM demo_usage WHERE usage_date = CURDATE()"
            )
            row = cursor.fetchone()
        conn.commit()
        return row["count"] <= daily_limit
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
