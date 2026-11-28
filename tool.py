"""所有給 Agent 使用的 @function_tool。

分組：預算/月報、個人習慣、家規、記帳操作、統計。
"""

from __future__ import annotations

import uuid
import logging
from datetime import date, datetime, timedelta

from agents import function_tool

from config import CATEGORIES, TZ, Category, RuleTopic
from ledger import (
    filter_expenses,
    format_category_report,
    format_expense,
    read_expenses,
    add_expense_record,
    delete_expense_records,
    clear_expenses,
    sorted_expenses,
    total_by,
)
from preferences import find_preferred_category
from report import build_monthly_report, render_monthly_report
from rules import get_house_rules_text
from database import get_connection
from utils import get_current_month, get_today, validate_month
logger = logging.getLogger(__name__)

# ==========================================
# 預算 / 月報
# ==========================================

@function_tool
def get_monthly_budget_status(month: str = "") -> str:
    """
    取得指定月份的預算執行狀況：各分類預算、已花金額、剩餘或超支金額、
    成員特殊限制（如爸爸娛樂上限）、總支出與最大筆支出。
    所有數字皆由 Python 依預算設定檔與帳本計算。

    Args:
        month: 指定月份，格式 YYYY-MM。留空則使用目前月份。
    """
    if month and not validate_month(month):
        return "查詢失敗：月份格式錯誤，請使用 YYYY-MM。"

    try:
        return render_monthly_report(build_monthly_report(month))
    except Exception as e:
        return f"預算狀況計算失敗：{e}"


# ==========================================
# 個人分類習慣
# ==========================================

@function_tool
def save_category_preference(
    keyword: str,
    category: Category,
    person: str = "",
) -> str:
    """
    保存使用者指定的分類習慣。

    Args:
        keyword: 關鍵字，例如全聯、便利商店。
        category: 使用者指定的分類。
        person: 適用對象，空白代表所有家庭成員。
    """
    keyword, person = keyword.strip(), person.strip()

    if not keyword:
        return "儲存失敗：關鍵字不能為空。"
    if category not in CATEGORIES:
        return "儲存失敗：分類不合法。"

    conn = get_connection()

    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO category_preferences
                    (keyword, category, person, updated_at)
                VALUES (%s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    category = VALUES(category),
                    updated_at = VALUES(updated_at)
                """,
                (
                    keyword,
                    category,
                    person,
                    datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S"),
                ),
            )

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()

    return (
        "個人習慣已保存！\n"
        f"關鍵字：{keyword}\n"
        f"分類：{category}\n"
        f"適用對象：{person or '所有家庭成員'}"
    )


@function_tool
def get_category_preferences(person: str = "") -> str:
    """
    查詢已保存的個人分類習慣。

    Args:
        person: 家庭成員姓名，預設查詢一般習慣。
    """
    conn = get_connection()

    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT keyword, category, person
                FROM category_preferences
                WHERE person = '' OR person = %s
                ORDER BY person DESC, updated_at DESC
                """,
                (person,),
            )

            rows = cursor.fetchall()

    finally:
        conn.close()

    if not rows:
        return "目前沒有已保存的個人分類習慣。"

    lines = ["已保存的個人分類習慣："]
    lines += [
        f"{row['keyword']} → {row['category']}（適用：{row['person'] or '所有家庭成員'}）"
        for row in rows
    ]

    return "\n".join(lines)


# ==========================================
# 家規查詢
# ==========================================

@function_tool
def get_house_rules(topic: RuleTopic, question: str) -> str:
    """
    查詢家庭規則，優先使用 SQLite 快取。

    Args:
        topic: 家規主題。
            monthly_budget：每月預算規則說明（實際金額以 get_monthly_budget_status 為準）
            weekly_allowance：每週零用錢
            large_purchase：大筆花費
        question: 使用者實際提出的問題。
    """
    return get_house_rules_text(topic, question)


# ==========================================
# 記帳工具：新增 / 列出 / 刪除 / 清空
# ==========================================

@function_tool
def add_expense(
    amount: int,
    category: Category,
    item: str,
    expense_date: str = "",
    person: str = "我",
) -> str:
    """新增一筆家庭支出，並將資料寫入 TiDB。

    日期可接受 YYYY-MM-DD、今天、昨天、前天；
    未提供日期時預設使用台灣今天的日期。
    """
    item, person = item.strip(), person.strip() or "我"

    if amount <= 0:
        return "新增失敗：金額必須大於零。"
    if category not in CATEGORIES:
        return "新增失敗：不允許使用此分類。"
    if not item:
        return "新增失敗：品項不能為空。"

    try:
        expense_date = (expense_date or "").strip()

        # 自然語言日期轉換，由 Python 負責，不依賴 AI 轉換
        today = get_today()

        relative_dates = {
            "今天": today,
            "今日": today,
            "昨天": today - timedelta(days=1),
            "昨日": today - timedelta(days=1),
            "前天": today - timedelta(days=2),
        }

        if not expense_date:
            parsed_date = today
        elif expense_date in relative_dates:
            parsed_date = relative_dates[expense_date]
        else:
            parsed_date = date.fromisoformat(expense_date)

        # 統一儲存為 YYYY-MM-DD
        expense_date = parsed_date.isoformat()

    except ValueError:
        return "新增失敗：日期格式錯誤，請使用 YYYY-MM-DD、今天、昨天或前天。"

    try:
        # 個人分類習慣由 Python 套用
        note = ""
        preferred = find_preferred_category(item, person)

        if preferred and preferred[0] != category:
            category, keyword = preferred
            note = f"\n（依個人習慣，「{keyword}」歸類為{category}）"

        record = {
            "id": uuid.uuid4().hex[:8],
            "date": expense_date,
            "person": person,
            "amount": amount,
            "category": category,
            "item": item,
        }

        add_expense_record(record)

        return f"記帳成功！\n{format_expense(record)}{note}"

    except Exception:
        logger.exception("新增記帳失敗，詳細錯誤如下：")
        raise


@function_tool
def list_recent_expenses(n: int = 30) -> str:
    """列出最近 N 筆記帳紀錄，並以連續數字顯示編號。"""
    rows = read_expenses()
    if not rows:
        return "目前沒有任何記帳紀錄。"
    if n < 1:
        return "查詢失敗：筆數必須大於零。"

    lines = ["最近的記帳紀錄："]
    for index, row in enumerate(sorted_expenses(rows)[:n], start=1):
        lines.append(
            f"{index}. 日期：{row['date']} | 姓名：{row['person']} | "
            f"金額：{row['amount']} | 分類：{row['category']} | "
            f"品項：{row['item']}"
        )
    return "\n".join(lines)


@function_tool
def delete_expense(record_numbers: list[int]) -> str:
    """
    根據使用者看到的連續編號，刪除一筆或多筆家庭支出紀錄。

    Args:
        record_numbers: 要刪除的紀錄編號，例如 [1, 2, 3]。

    範例：
        「刪除第 2 筆」→ [2]
        「刪除第 2、3 筆」→ [2, 3]
        「刪除第 2 到第 5 筆」→ [2, 3, 4, 5]
        「幫我刪除午餐的紀錄」→ 先查詢記帳紀錄，確認編號後再刪除。

    注意：
        1. 必須依照使用者目前看到的編號刪除，不可自行猜測。
        2. 刪除目標不明確時，必須先詢問使用者。
        3. 多筆刪除時，所有編號放入同一個 list。
    """
    rows = read_expenses()
    if not rows:
        return "刪除失敗：目前沒有任何記帳資料。"

    ordered = sorted_expenses(rows)  # 與 list_recent_expenses 相同排序
    numbers = sorted(set(record_numbers))
    invalid = [n for n in numbers if not 1 <= n <= len(ordered)]
    if not numbers or invalid:
        return f"刪除失敗：找不到這些編號：{invalid or '未指定'}"

    targets = [ordered[n - 1] for n in numbers]
    ids = [t["id"] for t in targets]

    deleted_count = delete_expense_records(ids)

    if deleted_count != len(ids):
        return (
            f"刪除未完全成功：原本預計刪除 {len(ids)} 筆，"
            f"實際刪除 {deleted_count} 筆。"
        )

    return "刪除成功！\n" + "\n\n".join(format_expense(t) for t in targets)

@function_tool
def clear_all_expenses(confirmed: bool = False) -> str:
    """
    刪除 TiDB 中所有記帳紀錄。

    Args:
        confirmed: 只有在使用者已明確確認要清空時才能傳 True。
    """
    if not confirmed:
        return "清空失敗：尚未取得使用者的明確確認。"

    deleted_count = clear_expenses()
    return f"已成功刪除全部記帳紀錄，共刪除 {deleted_count} 筆。"


# ==========================================
# 統計工具
# ==========================================

@function_tool
def monthly_category_statistics(month: str = "") -> str:
    """
    統計指定月份各個支出分類的金額及總支出。

    Args:
        month: 要統計的月份，格式為 YYYY-MM。沒有提供則統計目前月份。
    """
    month = month or get_current_month()
    if not validate_month(month):
        return "統計失敗：月份格式必須為 YYYY-MM。"

    rows = filter_expenses(read_expenses(), month=month)
    return format_category_report(
        f"{month} 各分類支出統計：", total_by(rows, "category")
    )


@function_tool
def person_monthly_category_statistics(person: str, month: str = "") -> str:
    """
    統計指定家庭成員某月份的各分類支出。

    Args:
        person: 家庭成員姓名。
        month: 統計月份，格式 YYYY-MM。
    """
    month = month or get_current_month()
    if not validate_month(month):
        return "統計失敗：月份格式必須為 YYYY-MM。"

    rows = filter_expenses(read_expenses(), month=month, person=person)
    return format_category_report(
        f"{person} {month} 支出統計：", total_by(rows, "category")
    )


@function_tool
def weekly_person_statistics(person: str = "我") -> str:
    """
    統計指定家庭成員本週一至週日的支出。

    Args:
        person: 家庭成員姓名，預設為我。
    """
    today = get_today()
    week_start = today - timedelta(days=today.weekday())
    week_end = week_start + timedelta(days=6)

    # 日期是 ISO 格式，可直接字串比較；壞掉的資料列也不會讓整個統計崩潰
    start, end = week_start.isoformat(), week_end.isoformat()
    rows = [
        r for r in filter_expenses(read_expenses(), person=person)
        if start <= r["date"] <= end
    ]
    total = sum(int(r["amount"]) for r in rows)

    return (
        f"{person} 本週支出統計：\n"
        f"期間：{week_start} 至 {week_end}\n"
        f"本週支出：{total} 元"
    )


@function_tool
def family_member_statistics(month: str = "") -> str:
    """
    統計指定月份每位家庭成員的支出金額及總支出。

    Args:
        month: 要統計的月份，格式為 YYYY-MM。沒有提供則統計目前月份。
    """
    month = month or get_current_month()
    if not validate_month(month):
        return "統計失敗：月份格式必須為 YYYY-MM。"

    totals = total_by(filter_expenses(read_expenses(), month=month), "person")
    if not totals:
        return f"{month} 沒有任何家庭支出紀錄。"

    lines = [f"{month} 家庭成員支出統計："]
    lines += [f"{p}：{a} 元" for p, a in sorted(totals.items())]
    lines.append("--------------------")
    lines.append(f"家庭總支出：{sum(totals.values())} 元")
    return "\n".join(lines)


STATS_TOOLS = [
    monthly_category_statistics,
    family_member_statistics,
    weekly_person_statistics,
    person_monthly_category_statistics,
]
