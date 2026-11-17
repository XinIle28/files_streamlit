"""月報：計算、組裝、排版、存檔。所有金額與超支判斷都由 Python 完成。"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Iterable

from budget import load_budget
from config import BASE_DIR, CATEGORIES, DATA_DIR
from ledger import filter_expenses, read_expenses, total_by
from models import BiggestItem, MonthlyReport, ReportLine, SpecialLimit
from utils import get_current_month, validate_month


def calculate_monthly_report_data(month: str = "") -> dict:
    """從 CSV 帳本計算指定月份的月報資料（只負責計算，不含預算與 AI 建議）。"""
    month = month or get_current_month()
    if not validate_month(month):
        raise ValueError("月份格式錯誤，請使用 YYYY-MM")

    rows = filter_expenses(read_expenses(), month=month)
    totals = total_by(rows, "category")

    biggest = max(rows, key=lambda r: int(r["amount"]), default=None)
    biggest_item = (
        {
            "date": biggest["date"].strip(),
            "person": biggest["person"].strip(),
            "category": biggest["category"].strip(),
            "item": biggest["item"].strip(),
            "amount": int(biggest["amount"]),
        }
        if biggest
        else None
    )

    return {
        "month": month,
        "total": sum(totals.values()),
        "category_totals": {c: totals[c] for c in CATEGORIES}
        | {c: a for c, a in totals.items() if c not in CATEGORIES},
        "biggest_item": biggest_item,
    }


def build_monthly_report(month: str = "", advice: Iterable[str] = ()) -> MonthlyReport:
    """用帳本 + 預算檔組出完整月報；所有金額與超支判斷都由 Python 完成。"""
    data = calculate_monthly_report_data(month)
    month = data["month"]
    budget = load_budget()
    spent_by_category = data["category_totals"]

    lines = []
    for category in CATEGORIES:
        spent = spent_by_category.get(category, 0)
        limit = budget["monthly_budgets"][category]
        lines.append(
            ReportLine(
                category=category, spent=spent, budget=limit, over_budget=spent > limit
            )
        )

    month_rows = filter_expenses(read_expenses(), month=month)
    special_limits = []
    for rule in budget.get("special_limits", []):
        spent = sum(
            int(r["amount"])
            for r in month_rows
            if r["person"] == rule["person"] and r["category"] == rule["category"]
        )
        special_limits.append(
            SpecialLimit(
                person=rule["person"],
                category=rule["category"],
                spent=spent,
                limit=rule["limit"],
                over_limit=spent > rule["limit"],
            )
        )

    biggest = data["biggest_item"]
    return MonthlyReport(
        month=month,
        total=data["total"],
        lines=lines,
        special_limits=special_limits,
        biggest_item=BiggestItem(**biggest) if biggest else None,
        advice=list(advice)[:3],
    )


def render_monthly_report(report: MonthlyReport) -> str:
    """給人看的月報排版。JSON 檔（供程式讀取）的欄位不受影響。"""
    year, month = report.month.split("-")
    out = [f"📊 {year} 年 {int(month)} 月 家庭月報", "", f"本月總共花了 {report.total:,} 元", ""]

    # 各分類：名稱補成全形 3 格、金額靠右，終端機裡比較整齊
    out.append("【各分類花費】")
    for l in report.lines:
        if l.over_budget:
            status = f"⚠️ 超支 {l.spent - l.budget:,} 元"
        else:
            status = f"還剩 {l.budget - l.spent:,} 元"
        out.append(f"{l.category.ljust(3, '　')} {l.spent:>6,} / {l.budget:>6,} 元　{status}")

    over = [l.category for l in report.lines if l.over_budget]
    out.append("")
    out.append(f"⚠️ 超支的分類：{'、'.join(over)}" if over else "✅ 各分類都在預算內")

    out += ["", "【本月最大一筆】"]
    if report.biggest_item:
        b = report.biggest_item
        try:
            d = date.fromisoformat(b.date)
            when = f"{d.month} 月 {d.day} 日"
        except ValueError:
            when = b.date
        out.append(f"{when}，{b.person}買了「{b.item}」（{b.category}），{b.amount:,} 元")
    else:
        out.append("本月還沒有任何支出紀錄")

    if report.advice:
        out += ["", "【省錢小建議】"]
        out += [f"{i}. {a}" for i, a in enumerate(report.advice, start=1)]

    return "\n".join(out)


def report_path(month: str) -> Path:
    return DATA_DIR / f"report_{month}.json"


def save_report(report: MonthlyReport) -> Path:
    """將月報存成 data/report_YYYY-MM.json（同月份重新產生會覆蓋）。"""
    path = report_path(report.month)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(
        json.dumps(report.model_dump(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    tmp.replace(path)
    return path


def publish_report(draft: MonthlyReport, month: str = "") -> str:
    """
    把 AI 產生的月報草稿定稿：
    - 所有數字欄位（total、lines、special_limits、biggest_item）一律由 Python 重新計算並覆蓋；
    - 只採用 AI 寫的 advice；
    - 存檔後回傳要印在畫面上的文字。

    month：指令明確指定的月份（/月報 YYYY-MM）；沒有指定時採用草稿的月份。
    """
    month = month or (draft.month if validate_month(draft.month) else "")
    report = build_monthly_report(month, draft.advice)
    path = save_report(report)
    return (
        f"月報專員：\n{render_monthly_report(report)}\n\n"
        f"（月報已儲存：{path.relative_to(BASE_DIR)}）"
    )
