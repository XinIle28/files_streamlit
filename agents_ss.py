"""所有 Agent 的定義與組裝。

資料流：
    使用者 → 櫃台(reception) → 記帳員 / 分析師 / 預算管家 / 省錢教練
    月報專員(report_agent) 由 /月報 指令直接呼叫，不經過櫃台。

提示詞在 prompts.py，工具在 tool.py。

（檔名刻意不叫 agents.py，避免蓋掉 openai-agents 套件的 `agents`。）
"""

from __future__ import annotations

from agents import (
    Agent,
    GuardrailFunctionOutput,
    RunContextWrapper,
    Runner,
    ToolsToFinalOutputResult,
    TResponseInputItem,
    input_guardrail,
)

from config import GUARDRAIL_MODEL, MODEL, REASONING_EFFORT, settings
from models import ExtractedBudget, MonthlyReport, ScopeCheck
from prompts import (
    ACCOUNTANT_INSTRUCTIONS,
    ANALYST_INSTRUCTIONS,
    BUDGET_EXTRACTOR_INSTRUCTIONS,
    BUDGET_MANAGER_INSTRUCTIONS,
    RECEPTION_INSTRUCTIONS,
    REPORT_INSTRUCTIONS,
    SAVINGS_COACH_INSTRUCTIONS,
    SCOPE_GUARDRAIL_INSTRUCTIONS,
)
from tool import (
    STATS_TOOLS,
    add_expense,
    clear_all_expenses,
    delete_expense,
    get_category_preferences,
    get_house_rules,
    get_monthly_budget_status,
    list_recent_expenses,
    monthly_category_statistics,
    person_monthly_category_statistics,
    save_category_preference,
    weekly_person_statistics,
)


# ------------------------------------------
# 預算抽取
# ------------------------------------------

budget_extractor_agent = Agent(
    name="budget_extractor",
    model=MODEL,
    model_settings=settings(REASONING_EFFORT),
    instructions=BUDGET_EXTRACTOR_INSTRUCTIONS,
    output_type=ExtractedBudget,
)


# ------------------------------------------
# 記帳員
# ------------------------------------------

def finish_after_add_expense(context, results) -> ToolsToFinalOutputResult:
    """這一輪只呼叫了 add_expense 時，直接用工具結果當回覆，
    省掉「讓模型復述結果」的那次呼叫；一次記多筆時會全部列出。"""
    outputs = [str(r.output) for r in results if r.tool.name == "add_expense"]
    if outputs and len(outputs) == len(results):
        return ToolsToFinalOutputResult(
            is_final_output=True, final_output="記帳員：\n" + "\n\n".join(outputs)
        )
    return ToolsToFinalOutputResult(is_final_output=False)


accountant_agent = Agent(
    name="accountant",
    handoff_description=(
        "負責所有帳目操作：新增一筆支出、查看最近記帳紀錄、"
        "刪除使用者想刪除的一筆紀錄。"
        "使用者提到消費品項與金額，例如「晚餐火鍋 680」，"
        "或要求查看、刪除記帳紀錄時，必須轉交記帳員。"
        "不負責支出排名、預算剩餘金額或購買限制判斷。"
    ),
    model=MODEL,
    model_settings=settings(REASONING_EFFORT),
    instructions=ACCOUNTANT_INSTRUCTIONS,
    tools=[
        add_expense,
        list_recent_expenses,
        delete_expense,
        clear_all_expenses,
        get_category_preferences,
        save_category_preference,
    ],
    tool_use_behavior=finish_after_add_expense,
)


# ------------------------------------------
# 分析師
# ------------------------------------------

analyst_agent = Agent(
    name="analyst",
    handoff_description=(
        "負責分析已經發生的支出，包括家庭成員花費排名、"
        "每月分類統計、每週支出、個人每月支出及不同月份比較。"
        "使用者詢問「誰花最多」、「總共花多少」、"
        "「比較支出」等統計問題時，必須轉交分析師。"
        "不負責預算額度、零用錢限制或購買是否允許。"
    ),
    model=MODEL,
    model_settings=settings(REASONING_EFFORT),
    instructions=ANALYST_INSTRUCTIONS,
    tools=STATS_TOOLS,
)


# ------------------------------------------
# 預算管家
# ------------------------------------------

budget_agent = Agent(
    name="budget_manager",
    handoff_description=(
        "專門處理家庭預算及消費限制。"
        "包括每月分類預算、剩餘預算、是否超支、"
        "每週零用錢、大筆消費是否需要事先討論。"
        "使用者詢問「還剩多少預算」、「能不能買」、"
        "「是否超過零用錢」時，必須轉交預算管家。"
        "不負責一般記帳操作及單純支出排名。"
    ),
    model=MODEL,
    model_settings=settings(REASONING_EFFORT),
    instructions=BUDGET_MANAGER_INSTRUCTIONS,
    tools=[
        get_house_rules,  # 每週零用錢、大筆消費規則
        get_monthly_budget_status,
        monthly_category_statistics,
        weekly_person_statistics,
        person_monthly_category_statistics,
    ],
)


# ------------------------------------------
# 省錢教練
# ------------------------------------------

savings_coach_agent = Agent(
    name="savings_coach",
    model=MODEL,
    model_settings=settings(REASONING_EFFORT),
    handoff_description=(
        "負責分析家庭消費習慣、找出可以改善的支出，"
        "並提供具體、可執行的省錢建議。"
    ),
    instructions=SAVINGS_COACH_INSTRUCTIONS,
    tools=STATS_TOOLS,
)


# ------------------------------------------
# 月報專員
# ------------------------------------------

report_agent = Agent(
    name="monthly_report",
    model=MODEL,
    model_settings=settings(REASONING_EFFORT),
    instructions=REPORT_INSTRUCTIONS,
    output_type=MonthlyReport,
)


# ------------------------------------------
# 櫃台 input guardrail：先判斷問題是否在服務範圍內
# ------------------------------------------

scope_guardrail_agent = Agent(
    name="scope_guardrail",
    model=GUARDRAIL_MODEL,
    instructions=SCOPE_GUARDRAIL_INSTRUCTIONS,
    output_type=ScopeCheck,
)


@input_guardrail
async def scope_guardrail(
    ctx: RunContextWrapper[None],
    agent: Agent,
    user_input: str | list[TResponseInputItem],
) -> GuardrailFunctionOutput:
    """超出服務範圍就觸發 tripwire；與櫃台的第一次模型呼叫並行執行。"""
    result = await Runner.run(scope_guardrail_agent, user_input, context=ctx.context)
    check: ScopeCheck = result.final_output
    return GuardrailFunctionOutput(
        output_info=check,
        tripwire_triggered=check.category != "in_scope",
    )


# ------------------------------------------
# 櫃台
# ------------------------------------------

reception_agent = Agent(
    name="reception",
    model=MODEL,
    model_settings=settings(REASONING_EFFORT),
    instructions=RECEPTION_INSTRUCTIONS,
    input_guardrails=[scope_guardrail],
    handoffs=[
        accountant_agent,
        analyst_agent,
        budget_agent,
        savings_coach_agent,
    ],
)
