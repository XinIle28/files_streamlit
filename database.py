
"""TiDB Cloud 資料庫連線"""

import os
from pathlib import Path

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
    """建立家庭記帳資料表"""

    conn = get_connection()

    try:
        with conn.cursor() as cursor:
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

        conn.commit()
        print("expenses 資料表建立成功！")

    finally:
        conn.close()

