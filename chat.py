"""處理一則使用者訊息：命令列（main.py）和網頁（app.py）共用同一份邏輯。

固定指令：
    /月報、月報、/月報 YYYY-MM   產生月報（Python 先算好數字，AI 只呼叫 1 次寫建議）
    更新家規                     重新搜尋 Vector Store，更新本機快取與 budget.json
其他訊息交給櫃台（含護欄判斷）。
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass

from agents import InputGuardrailTripwireTriggered, Runner

from agents_ss import reception_agent, report_agent
from budget import init_budget_file
from models import MonthlyReport
from preferences import init_preferences_db
from prompts import guardrail_reply
from refresh import refresh_house_rules
from report import build_monthly_report, publish_report
from rules import init_rule_cache_db
from utils import validate_month


@dataclass
class Reply:
    text: str
    preformatted: bool = False  # True：欄位靠空白對齊（月報、更新家規），介面要用等寬字型顯示
    usage: str = ""             # 設定 SHOW_USAGE=1 時才有值


def init_storage() -> None:
    """建立資料庫與預設預算檔（不存在才建立，可重複呼叫）。"""
    init_preferences_db()
    init_rule_cache_db()
    init_budget_file()


def _usage_text(result) -> str:
    if not os.getenv("SHOW_USAGE"):
        return ""
    u = result.context_wrapper.usage
    reasoning = getattr(u.output_tokens_details, "reasoning_tokens", "?")
    return (
        f"[token] 輸入 {u.input_tokens} / 輸出 {u.output_tokens}"
        f"（其中推理 {reasoning}）/ 共 {u.total_tokens}，{u.requests} 次呼叫"
    )


def handle_message(user_input: str, session) -> Reply:
    """處理一則訊息並回傳要顯示的內容。任何錯誤都轉成文字，不會丟出例外。"""
    try:
        if user_input == "更新家規":
            # 固定指令：重新搜尋 Vector Store，更新本機快取與 budget.json
            return Reply(refresh_house_rules(), preformatted=True)

        month_override = ""

        words = user_input.removeprefix("/").split(maxsplit=1)
        if words and words[0] == "月報":
            # 固定指令（/月報、月報、/月報 YYYY-MM）：
            # Python 先算好所有數字，AI 只呼叫 1 次來寫建議
            month_override = words[1].strip() if len(words) > 1 else ""
            if month_override and not validate_month(month_override):
                return Reply("月份格式錯誤，請使用 /月報 或 /月報 YYYY-MM。")
            report = build_monthly_report(month_override)
            month_override = report.month  # 一律以 Python 算出的月份為準
            prompt = (
                f"{report.month} 月報資料：\n"
                f"{json.dumps(report.model_dump(), ensure_ascii=False)}"
            )
            # 不帶 session：月報資料不進對話歷史，也不吃歷史
            result = Runner.run_sync(report_agent, prompt, max_turns=3)
        else:
            result = Runner.run_sync(
                reception_agent, user_input, session=session, max_turns=12
            )

        usage = _usage_text(result)
        output = result.final_output
        if isinstance(output, MonthlyReport):
            # 月報（含櫃台轉交的「月報」）：數字由 Python 定稿並存檔
            return Reply(publish_report(output, month_override), preformatted=True, usage=usage)
        return Reply(str(output), usage=usage)

    except InputGuardrailTripwireTriggered as e:
        info = e.guardrail_result.output.output_info
        return Reply(guardrail_reply(getattr(info, "category", "off_topic")))
    except Exception as e:
        return Reply(f"系統錯誤：{e}")
