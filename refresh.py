"""「更新家規」指令：重新搜尋 Vector Store、更新本機快取，並同步 TiDB 預算設定。

這裡會呼叫 budget_extractor_agent，所以放在 agents_ss 之後，避免循環匯入。
"""

from __future__ import annotations

from typing import get_args

from agents import Runner

from agents_ss import budget_extractor_agent
from budget import load_budget, validate_budget, write_budget
from config import CATEGORIES, RuleTopic
from models import ExtractedBudget
from rules import RuleSearchError, save_cached_rule, search_house_rules


def _budget_from_extracted(extracted: ExtractedBudget) -> dict:
    """把抽取結果轉成預算資料結構並驗證；有缺漏或衝突就丟出 ValueError。"""
    monthly: dict[str, int] = {}

    for item in extracted.monthly_budgets:
        if monthly.get(item.category, item.amount) != item.amount:
            raise ValueError(
                f"家規中「{item.category}」出現不同的預算金額，無法判斷"
            )
        monthly[item.category] = item.amount

    missing = [c for c in CATEGORIES if c not in monthly]
    if missing:
        raise ValueError(
            f"家規文字中找不到這些分類的預算：{'、'.join(missing)}"
        )

    limits: dict[tuple[str, str], int] = {}

    for rule in extracted.special_limits:
        key = (rule.person.strip(), rule.category)

        if key in limits:
            raise ValueError(
                f"家規中{key[0]}的「{key[1]}」出現重複的特殊限制"
            )

        limits[key] = rule.limit

    return validate_budget(
        {
            "monthly_budgets": {
                c: monthly[c] for c in CATEGORIES
            },
            "special_limits": [
                {
                    "person": person,
                    "category": category,
                    "limit": limit,
                }
                for (person, category), limit in limits.items()
            ],
        }
    )


def _describe_budget_changes(old: dict | None, new: dict) -> str:
    """比較更新前後的預算差異。"""
    if old is None:
        return "（原本的 TiDB 預算設定無法讀取，已重新寫入）"

    changes = [
        f"  {c}：{old['monthly_budgets'][c]} → {new['monthly_budgets'][c]}"
        for c in CATEGORIES
        if old["monthly_budgets"][c] != new["monthly_budgets"][c]
    ]

    if old.get("special_limits", []) != new["special_limits"]:
        changes.append("  特殊限制已更新")

    return (
        "變動：\n" + "\n".join(changes)
        if changes
        else "內容與原本相同，沒有變動"
    )



def sync_budget_from_rules(rules_text: str) -> str:
    """依 Vector Store 搜尋到的家規更新 TiDB 預算設定。

    抽取、驗證或讀取舊預算失敗時，停止更新。
    寫入失敗時，透過資料庫交易回滾。
    """
    # 1. AI 抽取並驗證新預算
    try:
        result = Runner.run_sync(budget_extractor_agent, rules_text)
        new_budget = _budget_from_extracted(result.final_output)

    except Exception as e:
        return f"❌ TiDB 預算設定未更新：{e}（已保留原本的預算設定）"

    # 2. 讀取原本預算，失敗就停止
    try:
        old_budget = load_budget()

    except Exception as e:
        return (
            f"❌ 無法讀取原本的 TiDB 預算設定：{e}"
            "（已停止更新，原本資料未被覆寫）"
        )

    # 3. 寫入新預算
    try:
        write_budget(new_budget)

    except Exception as e:
        return (
            f"❌ TiDB 預算設定寫入失敗：{e}"
            "（原本的預算設定未成功更新）"
        )

    # 4. 整理更新結果
    summary = "、".join(
        f"{c} {a}"
        for c, a in new_budget["monthly_budgets"].items()
    )

    for rule in new_budget["special_limits"]:
        summary += (
            f"；{rule['person']}的"
            f"{rule['category']}上限 {rule['limit']}"
        )

    return (
        "✅ TiDB 預算設定已依家規更新\n"
        f"  {summary}\n"
        f"{_describe_budget_changes(old_budget, new_budget)}"
    )



def refresh_house_rules() -> str:
    """重新搜尋 Vector Store、更新本機快取，並同步 TiDB 預算設定。"""

    out = []

    for topic in get_args(RuleTopic):
        # 1. 搜尋 Vector Store
        try:
            content = search_house_rules(
                topic,
                "請完整整理此主題的所有家規。",
            )

        except RuleSearchError as e:
            out.append(
                f"❌ {topic}：{e}（已保留原本的快取）"
            )
            continue

        # 2. 月預算先同步 TiDB，成功後才更新快取
        if topic == "monthly_budget":
            sync_result = sync_budget_from_rules(content)
            out.append(sync_result)

            # 預算同步失敗，不更新家規快取
            if sync_result.startswith("❌"):
                out.append(
                    f"⚠️ {topic}：預算同步失敗，"
                    "已保留原本的家規快取。"
                )
                continue

        # 3. 更新本機快取
        try:
            save_cached_rule(topic, content)

        except Exception as e:
            out.append(
                f"❌ {topic}：快取更新失敗：{e}"
            )

            if topic == "monthly_budget":
                out.append(
                    "⚠️ TiDB 預算已更新，但家規快取仍保留舊資料，"
                    "請稍後重新執行更新家規。"
                )

            continue

        out.append(
            f"✅ {topic}：已從 Vector Store 更新本機快取\n{content}"
        )

    return "\n\n".join(out)
