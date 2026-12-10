from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from core.pagination import PaginatedResponse
from utils.image_validation import validate_image_source

# Elevated business roles (``Employee.role`` remains the compatibility mirror of
# this value; "EMPLOYEE" means "no elevation").
BusinessRole = Literal["EMPLOYEE", "DEPARTMENT_MANAGER", "HR_ADMIN", "ORGANIZATION_OWNER"]

# Where a business role applies. HR admins are configured as either UNIT
# (default) or ORGANIZATION; managers are DEPARTMENT; organization owners are
# always ORGANIZATION.
AccessScope = Literal["SELF", "DEPARTMENT", "UNIT", "ORGANIZATION"]

ERP_INTERNAL_EMPLOYEE_FIELDS = (
    "unit_id", "department_id", "designation_id", "shift_id", "reporting_manager_id", "user_id", "access_scope_id"
)


def _erp_employee_schema(schema: dict) -> None:
    properties = schema.get("properties", {})
    for field in ERP_INTERNAL_EMPLOYEE_FIELDS:
        properties.pop(field, None)
    if "required" in schema:
        schema["required"] = [field for field in schema["required"] if field not in ERP_INTERNAL_EMPLOYEE_FIELDS]
    schema["example"] = {
        "employee_code": "EMP001",
        "role": "EMPLOYEE",
        "first_name": "Rahul",
        "phone_number": "9876543210",
        "username": "rahul.sharma",
        "initial_password": "StrongPassword@123",
        "unit_erp_id": "UNIT-LDH",
        "department_erp_id": "DEPT-ENG",
        "designation_erp_id": "DESIG-SWE",
        "shift_erp_id": "SHIFT-GEN",
        "reporting_manager_erp_id": "EMP-MGR-001",
        "create_user_account": True,
    }


class ShiftRead(BaseModel):
    id: int
    unit_id: int | None
    name: str
    start_time: str
    end_time: str
    grace_minutes: int
    break_minutes: int
    is_cross_midnight: bool
    is_active: bool
    model_config = ConfigDict(from_attributes=True)


class EmployeeBase(BaseModel):
    employee_code: str
    role: BusinessRole = "EMPLOYEE"
    first_name: str
    last_name: str | None = None
    official_email: str | None = None
    personal_email: str | None = None
    photo_url: str | None = None
    phone_number: str | None = None
    date_of_birth: date | None = None
    gender: str | None = None
    marital_status: str | None = None
    blood_group: str | None = None

    # Emergency Contact
    emergency_contact_name: str | None = None
    emergency_contact_phone: str | None = None
    emergency_contact_relation: str | None = None

    # Address
    current_address: str | None = None
    permanent_address: str | None = None

    # Identity / Statutory
    pan_number: str | None = None
    aadhaar_number: str | None = None

    # Bank Details
    bank_name: str | None = None
    bank_account_number: str | None = None
    bank_ifsc_code: str | None = None

    # Employment details
    designation: str | None = None
    designation_id: int | None = None
    date_of_joining: date | None = None
    employment_type: str = "PERMANENT"
    status: str = "ACTIVE"
    biometric_id: str | None = None
    overtime_eligible: bool = True

    @field_validator("photo_url")
    @classmethod
    def validate_photo(cls, value: str | None) -> str | None:
        return validate_image_source(value, field_name="photo_url")


class EmployeeCreate(EmployeeBase):
    erp_id: str | None = None
    user_id: int | None = None
    department_id: int | None = None
    unit_id: int | None = None
    shift_id: int | None = None
    reporting_manager_id: int | None = None
    monthly_salary: float | None = None
    # Optional explicit authorization assignment. When omitted, ``role`` drives
    # the defaults (unit HR, department manager, organization owner).
    business_role: BusinessRole | None = None
    access_scope: AccessScope | None = None
    access_scope_id: int | None = None


class EmployeeOnboardingCreate(EmployeeCreate):
    """Employee HR record plus its required portal-account provisioning."""

    unit_erp_id: str | None = Field(default=None, min_length=1)
    department_erp_id: str | None = Field(default=None, min_length=1)
    designation_erp_id: str | None = Field(default=None, min_length=1)
    shift_erp_id: str | None = Field(default=None, min_length=1)
    reporting_manager_erp_id: str | None = Field(default=None, min_length=1)
    # These fields shadow the internal CRUD identifiers inherited from
    # EmployeeCreate so ERP payloads cannot submit HRMS surrogate keys.
    unit_id: None = None
    department_id: None = None
    designation_id: None = None
    shift_id: None = None
    reporting_manager_id: None = None
    user_id: None = None
    create_user_account: bool = True
    username: str | None = None
    initial_password: str | None = None
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra=_erp_employee_schema,
    )

    @model_validator(mode="before")
    @classmethod
    def reject_internal_ids(cls, value):
        if isinstance(value, dict) and any(field in value for field in ERP_INTERNAL_EMPLOYEE_FIELDS):
            raise ValueError("ERP employee payloads must use ERP identity fields, not HRMS internal IDs")
        return value


class EmployeeUpdate(BaseModel):
    role: BusinessRole | None = None
    access_scope: AccessScope | None = None
    access_scope_id: int | None = None
    first_name: str | None = None
    last_name: str | None = None
    official_email: str | None = None
    personal_email: str | None = None
    photo_url: str | None = None
    phone_number: str | None = None
    date_of_birth: date | None = None
    gender: str | None = None
    marital_status: str | None = None
    blood_group: str | None = None

    emergency_contact_name: str | None = None
    emergency_contact_phone: str | None = None
    emergency_contact_relation: str | None = None

    current_address: str | None = None
    permanent_address: str | None = None

    pan_number: str | None = None
    aadhaar_number: str | None = None

    bank_name: str | None = None
    bank_account_number: str | None = None
    bank_ifsc_code: str | None = None

    designation: str | None = None
    designation_id: int | None = None
    date_of_joining: date | None = None
    employment_type: str | None = None
    status: str | None = None
    biometric_id: str | None = None
    department_id: int | None = None
    unit_id: int | None = None
    shift_id: int | None = None
    reporting_manager_id: int | None = None
    overtime_eligible: bool | None = None
    monthly_salary: float | None = None
    exit_date: date | None = None
    exit_reason: str | None = None

    @field_validator("photo_url")
    @classmethod
    def validate_photo(cls, value: str | None) -> str | None:
        return validate_image_source(value, field_name="photo_url")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "role": "EMPLOYEE",
                "first_name": "Rahul",
                "last_name": "Sharma",
                "official_email": "rahul.sharma@example.com",
                "personal_email": "rahul.personal@example.com",
                "phone_number": "9876543210",
                "date_of_birth": "1992-04-15",
                "gender": "MALE",
                "marital_status": "MARRIED",
                "blood_group": "O+",
                "emergency_contact_name": "Priya Sharma",
                "emergency_contact_phone": "9876501234",
                "emergency_contact_relation": "Spouse",
                "current_address": "Andheri East, Mumbai",
                "permanent_address": "Jaipur, Rajasthan",
                "pan_number": "ABCDE1234F",
                "aadhaar_number": "123456789012",
                "bank_name": "Example Bank",
                "bank_account_number": "123456789012",
                "bank_ifsc_code": "EXMP0001234",
                "designation": "Senior Engineer",
                "designation_id": 1,
                "date_of_joining": "2026-09-20",
                "employment_type": "PERMANENT",
                "status": "ACTIVE",
                "biometric_id": "BIO-EMP001",
                "overtime_eligible": True,
                "department_id": 1,
                "unit_id": 1,
                "shift_id": None,
                "reporting_manager_id": None,
                "monthly_salary": None,
                "exit_date": None,
                "exit_reason": None,
            }
        }
    )


class EmployeeUpsert(EmployeeUpdate):
    employee_code: str | None = None
    username: str | None = None
    initial_password: str | None = None
    erp_id: str | None = None
    unit_erp_id: str | None = Field(default=None, min_length=1)
    department_erp_id: str | None = Field(default=None, min_length=1)
    designation_erp_id: str | None = Field(default=None, min_length=1)
    shift_erp_id: str | None = Field(default=None, min_length=1)
    reporting_manager_erp_id: str | None = Field(default=None, min_length=1)
    unit_id: None = None
    department_id: None = None
    designation_id: None = None
    shift_id: None = None
    reporting_manager_id: None = None

    # Catch stale ERP payloads (notably the retired ``business_role`` input)
    # instead of silently accepting a role assignment that HRMS ignores.
    model_config = ConfigDict(extra="forbid", json_schema_extra=_erp_employee_schema)

    @model_validator(mode="before")
    @classmethod
    def reject_internal_ids(cls, value):
        if isinstance(value, dict) and any(field in value for field in ERP_INTERNAL_EMPLOYEE_FIELDS):
            raise ValueError("ERP employee payloads must use ERP identity fields, not HRMS internal IDs")
        return value


class EmployeeBulkUpsertItem(EmployeeUpsert):
    """One ERP employee in a bulk upsert.

    ``erp_id`` is the identity: it is required here because a bulk request has
    no per-item URL to carry it, and every item is matched against
    ``Employee.erp_id`` using the same item-level rules as every bulk upsert.
    """

    erp_id: str


class EmployeeBulkUpsert(BaseModel):
    """A page of ERP employee upserts for a single bulk call."""

    employees: list[EmployeeBulkUpsertItem] = Field(..., min_length=1, max_length=1000)


class EmployeeDeactivateRequest(BaseModel):
    exit_date: date | None = None
    exit_reason: str | None = None


class EmployeeWorkHistoryRead(BaseModel):
    id: int
    employee_id: int
    unit_id: int | None = None
    department_id: int | None = None
    designation_id: int | None = None
    from_date: date
    to_date: date | None = None
    remarks: str | None = None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class EmployeeDirectoryRead(BaseModel):
    """Safe directory projection for normal authenticated users.

    Statutory IDs, bank data, private contact details and compensation are
    intentionally absent.  Those fields stay available only to ERP-facing
    administration flows and must not leak through the people directory.
    """

    id: int
    employee_code: str
    role: BusinessRole
    first_name: str
    last_name: str | None = None
    official_email: str | None = None
    photo_url: str | None = None
    designation: str | None = None
    designation_id: int | None = None
    date_of_joining: date | None = None
    employment_type: str
    status: str
    department_id: int | None = None
    unit_id: int | None = None
    shift_id: int | None = None
    reporting_manager_id: int | None = None
    overtime_eligible: bool
    full_name: str | None = None
    department_name: str | None = None
    unit_name: str | None = None
    shift_name: str | None = None
    designation_name: str | None = None
    reporting_manager_name: str | None = None
    model_config = ConfigDict(from_attributes=True)


class EmployeeRead(EmployeeBase):
    id: int
    erp_id: str | None = None
    user_id: int | None = None
    department_id: int | None = None
    unit_id: int | None = None
    shift_id: int | None = None
    reporting_manager_id: int | None = None
    monthly_salary: float | None = None
    exit_date: date | None = None
    exit_reason: str | None = None
    created_at: datetime
    updated_at: datetime | None = None

    # Resolved authorization identity (ERP/integration facing).
    business_role: BusinessRole | None = None
    access_scope: AccessScope = "SELF"
    access_scope_id: int | None = None

    # Nested / derived readable names
    full_name: str | None = None
    department_name: str | None = None
    unit_name: str | None = None
    shift_name: str | None = None
    designation_name: str | None = None
    reporting_manager_name: str | None = None

    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "employee_code": "EMP001",
                "role": "EMPLOYEE",
                "first_name": "Rahul",
                "last_name": "Sharma",
                "official_email": "rahul.sharma@example.com",
                "personal_email": None,
                "phone_number": "9876543210",
                "date_of_birth": "1992-04-15",
                "gender": "MALE",
                "marital_status": "MARRIED",
                "blood_group": "O+",
                "emergency_contact_name": "Priya Sharma",
                "emergency_contact_phone": "9876501234",
                "emergency_contact_relation": "Spouse",
                "current_address": "Andheri East, Mumbai",
                "permanent_address": "Jaipur, Rajasthan",
                "pan_number": "ABCDE1234F",
                "aadhaar_number": None,
                "bank_name": "Example Bank",
                "bank_account_number": None,
                "bank_ifsc_code": None,
                "designation": "Senior Engineer",
                "designation_id": 1,
                "date_of_joining": "2026-09-20",
                "employment_type": "PERMANENT",
                "status": "ACTIVE",
                "biometric_id": "BIO-EMP001",
                "overtime_eligible": True,
                "id": 1,
                "user_id": 5,
                "department_id": 1,
                "unit_id": 1,
                "shift_id": None,
                "reporting_manager_id": None,
                "monthly_salary": None,
                "exit_date": None,
                "exit_reason": None,
                "created_at": "2026-09-20T23:49:36.607372+05:30",
                "updated_at": "2026-09-20T23:49:36.607377+05:30",
                "full_name": "Rahul Sharma",
                "department_name": "Engineering",
                "unit_name": "Mumbai Unit",
                "shift_name": None,
                "designation_name": "Senior Engineer",
                "reporting_manager_name": None,
            }
        },
    )


class PaginatedEmployeesResponse(PaginatedResponse[EmployeeDirectoryRead]):
    pass
