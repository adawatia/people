from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from schemas.approval_flows import ApprovalInstanceSummary


class WorkArrangementCreate(BaseModel):
    employee_id: int
    arrangement_type: Literal["WORK_FROM_HOME"]
    from_date: date
    to_date: date
    reason: str
    destination_location: str | None = None
    contact_phone: str | None = None


class WorkArrangementAction(BaseModel):
    rejection_reason: str | None = None


class WorkArrangementRead(BaseModel):
    id: int
    employee_id: int
    employee_name: str | None = None
    employee_code: str | None = None
    employee_photo_url: str | None = None
    arrangement_type: str
    from_date: date
    to_date: date
    reason: str
    destination_location: str | None = None
    contact_phone: str | None = None
    status: str
    actioned_by: int | None = None
    actioned_at: datetime | None = None
    rejection_reason: str | None = None
    created_at: datetime
    approval_summary: ApprovalInstanceSummary | None = None
    model_config = ConfigDict(from_attributes=True)
