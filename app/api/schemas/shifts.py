from datetime import date, datetime, time

from pydantic import BaseModel, ConfigDict, Field


class ShiftBase(BaseModel):
    name: str
    code: str | None = None
    start_time: time | str  # "HH:MM" or time object
    end_time: time | str  # "HH:MM" or time object
    grace_minutes: int = 10
    break_minutes: int = 30
    is_cross_midnight: bool = False
    is_active: bool = True

    # Margins and thresholds matching Frappe HR
    begin_check_in_before_minutes: int = 60
    allow_check_out_after_minutes: int = 60
    late_entry_grace_minutes: int = 10
    early_exit_grace_minutes: int = 10
    half_day_threshold_hours: float = 4.0
    absent_threshold_hours: float = 2.0
    enable_auto_attendance: bool = True


class ShiftCreate(ShiftBase):
    unit_id: int | None = None


class ShiftUpdate(BaseModel):
    name: str | None = None
    code: str | None = None
    start_time: time | str | None = None
    end_time: time | str | None = None
    grace_minutes: int | None = None
    break_minutes: int | None = None
    is_cross_midnight: bool | None = None
    is_active: bool | None = None
    begin_check_in_before_minutes: int | None = None
    allow_check_out_after_minutes: int | None = None
    late_entry_grace_minutes: int | None = None
    early_exit_grace_minutes: int | None = None
    half_day_threshold_hours: float | None = None
    absent_threshold_hours: float | None = None
    enable_auto_attendance: bool | None = None


class ShiftUpsert(ShiftUpdate):
    unit_erp_id: str | None = Field(default=None, min_length=1)
    model_config = ConfigDict(extra="forbid", json_schema_extra={"example": {"name": "General", "code": "GEN", "start_time": "09:00", "end_time": "18:00", "unit_erp_id": "UNIT-LDH", "is_active": True}})


class ShiftRead(ShiftBase):
    id: int
    erp_id: str | None = None
    unit_id: int | None = None
    model_config = ConfigDict(from_attributes=True)


class ShiftAssignmentCreate(BaseModel):
    employee_id: int
    shift_id: int
    effective_from: date
    effective_to: date | None = None


class BulkShiftAssignmentCreate(BaseModel):
    shift_id: int
    effective_from: date
    effective_to: date | None = None
    employee_ids: list[int] = []
    department_id: int | None = None
    unit_id: int | None = None


class ErpShiftAssignmentCreate(BaseModel):
    employee_erp_id: str = Field(min_length=1)
    shift_erp_id: str = Field(min_length=1)
    effective_from: date
    effective_to: date | None = None
    model_config = ConfigDict(extra="forbid", json_schema_extra={"example": {"employee_erp_id": "EMP-1001", "shift_erp_id": "SHIFT-GEN", "effective_from": "2026-09-20"}})


class ErpBulkShiftAssignmentCreate(BaseModel):
    shift_erp_id: str = Field(min_length=1)
    effective_from: date
    effective_to: date | None = None
    employee_erp_ids: list[str] = Field(default_factory=list, max_length=1000)
    department_erp_id: str | None = Field(default=None, min_length=1)
    unit_erp_id: str | None = Field(default=None, min_length=1)

    model_config = ConfigDict(extra="forbid", json_schema_extra={"example": {"shift_erp_id": "SHIFT-GEN", "effective_from": "2026-09-20", "employee_erp_ids": ["EMP-1001", "EMP-1002"], "department_erp_id": "DEPT-ENG", "unit_erp_id": "UNIT-LDH"}})


class ShiftAssignmentRead(BaseModel):
    id: int
    employee_id: int
    shift_id: int
    effective_from: date
    effective_to: date | None = None
    status: str = "ACTIVE"
    created_at: datetime | None = None

    # Nested info
    shift_name: str | None = None
    shift_code: str | None = None
    start_time: str | None = None
    end_time: str | None = None
    employee_name: str | None = None
    employee_code: str | None = None

    model_config = ConfigDict(from_attributes=True)


class ErpShiftAssignmentRead(BaseModel):
    """ERP-safe assignment response without HRMS surrogate identifiers."""

    employee_erp_id: str
    shift_erp_id: str
    effective_from: date
    effective_to: date | None = None
    status: str
    shift_name: str | None = None
    shift_code: str | None = None
    start_time: str | None = None
    end_time: str | None = None
    employee_name: str | None = None
    employee_code: str | None = None


class ShiftWindowDetail(BaseModel):
    shift_id: int
    shift_name: str
    shift_start: datetime
    shift_end: datetime
    actual_start: datetime
    actual_end: datetime
    is_cross_midnight: bool


class EmployeeShiftScheduleRead(BaseModel):
    employee_id: int
    # The shift scheduled for today's calendar date, regardless of whether
    # "now" falls inside its check-in/check-out window — this is what an
    # employee sees as "my assigned shift" on the dashboard.
    assigned_shift: ShiftWindowDetail | None = None
    current_shift: ShiftWindowDetail | None = None
    previous_shift: ShiftWindowDetail | None = None
    upcoming_shift: ShiftWindowDetail | None = None
