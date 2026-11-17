"""CSV 帳本存取與帳目格式化。"""

from __future__ import annotations

import csv
import uuid
from collections import Counter
from typing import Iterable

from config import CATEGORIES, CSV_FIELDS, CSV_FILE


def save_expenses(rows: list[dict]) -> None:
    """原子寫入：先寫暫存檔再取代，避免寫到一半當機而毀損帳本。"""
    tmp = CSV_FILE.with_suffix(".csv.tmp")
    with open(tmp, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(CSV_FILE)


def read_expenses() -> list[dict]:
    """讀取所有記帳資料；舊資料若沒有 id，會自動補上唯一編號。"""
    if not CSV_FILE.exists():
        return []

    with open(CSV_FILE, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        has_id_column = "id" in (reader.fieldnames or [])

    changed = not has_id_column
    for row in rows:
        if not row.get("id"):
            row["id"] = uuid.uuid4().hex[:8]
            changed = True

    if changed:
        save_expenses(rows)

    return rows


def sorted_expenses(rows: Iterable[dict]) -> list[dict]:
    """列表與刪除共用同一個排序，確保使用者看到的編號與刪除目標一致。"""
    return sorted(rows, key=lambda r: r["date"], reverse=True)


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
    lines += [f"{c}：{totals[c]} 元" for c in CATEGORIES]
    # 帳本中若有不在六大分類內的舊資料，也要列出，避免總計對不上
    lines += [f"{c}：{a} 元" for c, a in totals.items() if c not in CATEGORIES]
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
