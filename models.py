"""Pydantic 資料模型：月報、預算抽取結果、守門員判斷結果。"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator, field_validator

from config import Category

from datetime import date, datetime



# ------------------------------------------
# 月報
# ------------------------------------------

class ReportLine(BaseModel):
    category: str = Field(description="支出分類")
    spent: int = Field(ge=0, description="本月該分類已花金額")
    budget: int = Field(ge=0, description="該分類每月預算")
    over_budget: bool = Field(description="是否超過該分類預算")

    @model_validator(mode="after")
    def validate_over_budget(self):
        expected = self.spent > self.budget

        if self.over_budget != expected:
            raise ValueError("超支狀態與實際支出金額不一致")

        return self
class BiggestItem(BaseModel):
    date: str = Field(description="消費日期 YYYY-MM-DD")
    person: str = Field(description="消費者")
    category: str = Field(description="支出分類")
    item: str = Field(description="消費品項")
    amount: int = Field(ge=0, description="消費金額")

    @field_validator("date")
    @classmethod
    def validate_date(cls, value: str) -> str:
        try:
            parsed = date.fromisoformat(value)
        except ValueError:
            raise ValueError("日期格式錯誤，必須使用 YYYY-MM-DD")

        if parsed.isoformat() != value:
            raise ValueError("日期格式必須是 YYYY-MM-DD")

        return value
    @field_validator("person", "category", "item")
    @classmethod
    def validate_required_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("欄位不可為空或只有空白")
        return value


class SpecialLimit(BaseModel):
    person: str = Field(description="適用的家庭成員")
    category: str = Field(description="特殊限制的支出分類")
    spent: int = Field(ge=0, description="該成員本月實際支出")
    limit: int = Field(ge=0, description="該成員每月支出上限")
    over_limit: bool = Field(description="是否超過特殊限制")

    @model_validator(mode="after")
    def validate_over_limit(self):
        expected = self.spent > self.limit

        if self.over_limit != expected:
            raise ValueError("特殊限制狀態與實際支出金額不一致")

        return self

    @field_validator("person", "category")
    @classmethod
    def validate_required_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("家庭成員與支出分類不可為空或只有空白")
        return value

class MonthlyReport(BaseModel):
    month: str = Field(description="月份 YYYY-MM")
    total: int = Field(ge=0, description="本月總花費")
    lines: list[ReportLine] = Field(min_length=1, description="各支出分類的金額與預算狀況")
    special_limits: list[SpecialLimit] = Field(
    default_factory=list, description="特定家庭成員的特殊支出上限狀況"
    )
    biggest_item: BiggestItem | None = Field(
        description="本月最大筆支出，沒有紀錄時為 null"
    )
    advice: list[str] = Field(
        max_length=3, description="最多三條具體且可執行的省錢建議"
    )

    @field_validator("month")
    @classmethod
    def validate_month_format(cls, value: str) -> str:
        try:
            parsed = datetime.strptime(value, "%Y-%m")
        except ValueError:
            raise ValueError("月份格式錯誤，必須使用 YYYY-MM")

        if parsed.strftime("%Y-%m") != value:
            raise ValueError("月份格式必須是 YYYY-MM")

        return value
        
    @model_validator(mode="after")
    def validate_total(self):
        expected_total = sum(line.spent for line in self.lines)

        if self.total != expected_total:
            raise ValueError("本月總花費與各分類支出加總不一致")

        return self
        
    @model_validator(mode="after")
    def validate_duplicate_categories(self):
        categories = [line.category for line in self.lines]

        if len(categories) != len(set(categories)):
            raise ValueError("月報中每個支出分類只能出現一次")

        return self

    @model_validator(mode="after")
    def validate_duplicate_special_limits(self):
        keys = [
            (item.person, item.category)
            for item in self.special_limits
        ]

        if len(keys) != len(set(keys)):
            raise ValueError("同一家庭成員的同一支出分類只能設定一筆特殊限制")

        return self

    @field_validator("advice")
    @classmethod
    def validate_advice(cls, value: list[str]) -> list[str]:
        if any(not item.strip() for item in value):
            raise ValueError("省錢建議不可為空或只有空白")
        return value
        

# ------------------------------------------
# 依家規（Vector Store）抽取預算
# ------------------------------------------

class BudgetItem(BaseModel):
    category: Category = Field(description="支出分類")
    amount: int = Field(
        ge=0,
        description="該分類的每月預算金額（非負整數，單位：元）"
    )

class ExtractedLimit(BaseModel):
    person: str = Field(description="適用的家庭成員")
    category: Category = Field(description="特殊限制的支出分類")
    limit: int = Field(
        ge=0,
        description="該成員每月支出上限（非負整數，單位：元）"
    )

class ExtractedBudget(BaseModel):
    monthly_budgets: list[BudgetItem] = Field(
        description="家規中明確寫出的各分類每月預算，每個分類一筆"
    )
    special_limits: list[ExtractedLimit] = Field(
        description="針對特定家庭成員的每月支出上限；沒有就給空陣列"
    )

    @model_validator(mode="after")
    def check_duplicate_categories(self):
        categories = [
            item.category for item in self.monthly_budgets
        ]

        if len(categories) != len(set(categories)):
            raise ValueError("每個支出分類只能設定一筆每月預算")

        return self

# ------------------------------------------
# 櫃台守門員
# ------------------------------------------

class ScopeCheck(BaseModel):
    category: Literal["in_scope", "off_topic", "investment_advice"] = Field(
        description="in_scope：放行；off_topic：與記帳無關；investment_advice：要求推薦投資標的"
    )
    reason: str = Field(description="一句話說明判斷理由")

    @field_validator("reason")
    @classmethod
    def validate_reason(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("判斷原因不可為空或只有空白")
        return value
