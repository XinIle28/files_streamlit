
"""TiDB 帳本存取與帳目格式化。"""

from __future__ import annotations

from collections import Counter
from typing import Iterable

from database import get_connection
from config import CATEGORIES


def add_expense_record(row: dict) -> None:
    """新增單筆支出，不影響其他帳目。"""
    conn = get_connection()

    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO expenses
                    (id, date, person, amount, category, item)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    row["id"],
                    row["date"],
                    row["person"],
                    row["amount"],
                    row["category"],
                    row["item"],
                ),
            )

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def delete_expense_records(record_ids: Iterable[str]) -> int:
    """依照內部 ID 刪除指定支出，回傳實際刪除筆數。"""
    ids = list(dict.fromkeys(record_ids))

    if not ids:
        return 0

    conn = get_connection()

    try:
        with conn.cursor() as cursor:
            placeholders = ", ".join(["%s"] * len(ids))

            cursor.execute(
                f"""
                DELETE FROM expenses
                WHERE id IN ({placeholders})
                """,
                ids,
            )

            deleted_count = cursor.rowcount

        conn.commit()
        return deleted_count

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def clear_expenses() -> int:
    """清空所有支出紀錄，回傳刪除筆數。"""
    conn = get_connection()

    try:
        with conn.cursor() as cursor:
            cursor.execute("DELETE FROM expenses")
            deleted_count = cursor.rowcount

        conn.commit()
        return deleted_count

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def save_expenses(rows: list[dict]) -> None:
    """
    以整份替換方式儲存帳本資料。
    保留原始新增時間。

    注意：此函式只適合整份資料替換，
    一般新增或刪除請使用單筆操作函式。
    """
    conn = get_connection()

    try:
        with conn.cursor() as cursor:
            cursor.execute("DELETE FROM expenses")

            if rows:
                sql = """
                    INSERT INTO expenses
                    (id, date, person, amount, category, item, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s,
                            COALESCE(%s, CURRENT_TIMESTAMP))
                """

                data = [
                    (
                        row["id"],
                        row["date"],
                        row["person"],
                        row["amount"],
                        row["category"],
                        row["item"],
                        row.get("created_at"),
                    )
                    for row in rows
                ]

                cursor.executemany(sql, data)

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def read_expenses() -> list[dict]:
    """從 TiDB 讀取所有記帳資料。"""
    conn = get_connection()

    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT id, date, person, amount, category, item, created_at
                FROM expenses
            """)
            rows = cursor.fetchall()

        for row in rows:
            if row["date"] is not None:
                row["date"] = row["date"].isoformat()

            row["amount"] = int(row["amount"])

            if row["created_at"] is not None:
                row["created_at"] = row["created_at"].isoformat()
            else:
                row["created_at"] = ""

        return rows

    finally:
        conn.close()


def sorted_expenses(rows: Iterable[dict]) -> list[dict]:
    """依日期及新增時間排序，最新紀錄放在最底下。"""
    return sorted(
        rows,
        key=lambda r: (r["date"], r["created_at"] or "")
    )


def filter_expenses(
    rows: Iterable[dict],
    month: str | None = None,
    person: str | None = None,
) -> list[dict]:
    return [
        r for r in rows
        if (month is None or r["date"].startswith(month))
        and (person is None or r["person"] == person)
    ]


def total_by(rows: Iterable[dict], key: str) -> Counter:
    """依欄位（category / person）加總金額。"""
    totals: Counter = Counter()

    for r in rows:
        totals[r[key]] += int(r["amount"])

    return totals


def format_category_report(title: str, totals: Counter) -> str:
    lines = [title]

    lines += [
        f"{c}：{totals[c]} 元"
        for c in CATEGORIES
    ]

    lines += [
        f"{c}：{a} 元"
        for c, a in totals.items()
        if c not in CATEGORIES
    ]

    lines.append("--------------------")
    lines.append(f"總支出：{sum(totals.values())} 元")

    return "\n".join(lines)


def format_expense(row: dict) -> str:
    return (
        f"日期：{row['date']}\n"
        f"姓名：{row['person']}\n"
        f"金額：{row['amount']} 元\n"
        f"分類：{row['category']}\n"
        f"品項：{row['item']}"
    )
