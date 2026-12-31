from datetime import datetime
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, Field

Category = Literal["earned_income_candidate", "internal_self_transfer_candidate", "refund_reversal_candidate", "loan_proceeds_candidate", "existing_debt_repayment_candidate", "rent_housing_candidate", "utilities_candidate", "business_supplier_candidate", "everyday_spending_candidate", "investment_savings_transfer_candidate", "betting_gambling_candidate", "atm_cash_withdrawal", "cheque_nach_return", "unknown_review_needed"]

class CorrectionRequest(BaseModel):
    expected_category: str
    category: Category
    reason: str = Field(min_length=3, max_length=500)

class CorrectionResponse(BaseModel):
    model_config = {"from_attributes": True}
    event_id: UUID
    transaction_id: UUID
    statement_id: UUID
    actor: str
    old_category: str
    new_category: str
    reason: str
    previous_classification: dict[str, str | None]
    created_at: datetime
