"""家庭記帳小管家：程式入口。

資料流：
    使用者 → 櫃台(reception) → 記帳員 / 分析師 / 預算管家 / 省錢教練 / 月報專員
    金額一律由 Python 計算，AI 只負責理解需求與產生文字。

執行方式：python main.py
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from agents import InputGuardrailTripwireTriggered, Runner, SQLiteSession

from agents_ss import reception_agent, report_agent
from budget import init_budget_file
from config import CONVERSATION_DB, MODEL
from models import MonthlyReport
from prompts import guardrail_reply
from preferences import init_preferences_db
from refresh import refresh_house_rules
from report import build_monthly_report, publish_report
from rules import init_rule_cache_db
from utils import validate_month


def main() -> None:
    if not MODEL:
        raise SystemExit("尚未設定環境變數 MODEL，請檢查 .env。")

    # 每次程式啟動時，自動清除舊的對話記憶資料庫與 WAL 暫存檔
    for suffix in ("", "-wal", "-shm"):
        db_file = Path(f"{CONVERSATION_DB}{suffix}")
        if db_file.exists():
            db_file.unlink()

    init_preferences_db()
    init_rule_cache_db()
    init_budget_file()

    session = SQLiteSession("family_expense_session", str(CONVERSATION_DB))

    print("\n記帳系統已啟動！")
    print("櫃台人員為您服務")
    print("輸入 /月報 產生本月月報（或 /月報 YYYY-MM 指定月份）。")
    print("輸入 更新家規 可重新從 Vector Store 搜尋，並更新本機快取與預算檔。")
    print("輸入 exit 即可結束對話。")

    while True:
        try:
            user_input = input("\n你：").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n櫃台人員：下次見！")
            break

        if user_input.lower() == "exit":
            print("櫃台人員：下次見！")
            break
        if not user_input:
            continue

        try:
            if user_input == "更新家規":
                # 固定指令：重新搜尋 Vector Store，更新本機快取與 budget.json
                print(refresh_house_rules())
                continue

            month_override = ""

            words = user_input.removeprefix("/").split(maxsplit=1)
            if words and words[0] == "月報":
                # 固定指令（/月報、月報、/月報 YYYY-MM）：
                # Python 先算好所有數字，AI 只呼叫 1 次來寫建議
                month_override = words[1].strip() if len(words) > 1 else ""
                if month_override and not validate_month(month_override):
                    print("月份格式錯誤，請使用 /月報 或 /月報 YYYY-MM。")
                    continue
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
            if os.getenv("SHOW_USAGE"):
                u = result.context_wrapper.usage
                reasoning = getattr(u.output_tokens_details, "reasoning_tokens", "?")
                print(f"[token] 輸入 {u.input_tokens} / 輸出 {u.output_tokens}"
                      f"（其中推理 {reasoning}）/ 共 {u.total_tokens}，{u.requests} 次呼叫")

            output = result.final_output
            if isinstance(output, MonthlyReport):
                # 月報（含櫃台轉交的「月報」）：數字由 Python 定稿並存檔
                print(publish_report(output, month_override))
            else:
                print(output)
        except InputGuardrailTripwireTriggered as e:
            info = e.guardrail_result.output.output_info
            print(guardrail_reply(getattr(info, "category", "off_topic")))
        except Exception as e:
            print(f"\n系統錯誤：{e}")


if __name__ == "__main__":
    main()
