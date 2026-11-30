from datetime import datetime

from pydantic import BaseModel, ConfigDict, field_validator

from utils.image_validation import validate_image_source


class OrganizationBase(BaseModel):
    name: str
    short_name: str | None = None
    industry: str | None = None
    address_line1: str | None = None
    address_line2: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    postal_code: str | None = None
    phone: str | None = None
    email: str | None = None
    website: str | None = None
    tax_id: str | None = None


class OrganizationCreate(OrganizationBase):
    pass


class OrganizationUpdate(BaseModel):
    name: str | None = None
    short_name: str | None = None
    industry: str | None = None
    address_line1: str | None = None
    address_line2: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    postal_code: str | None = None
    phone: str | None = None
    email: str | None = None
    website: str | None = None
    tax_id: str | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("Organization name cannot be empty")
        return stripped

    @field_validator(
        "short_name",
        "industry",
        "address_line1",
        "address_line2",
        "city",
        "state",
        "country",
        "postal_code",
        "phone",
        "email",
        "website",
        "tax_id",
    )
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None


class OrganizationBrandingUpdate(BaseModel):
    logo_url: str | None = None

    @field_validator("logo_url")
    @classmethod
    def validate_logo(cls, value: str | None) -> str | None:
        return validate_image_source(value, field_name="logo_url")


class OrganizationRead(OrganizationBase):
    id: int
    erp_id: str | None = None
    logo_url: str | None = None
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


class DepartmentBase(BaseModel):
    name: str
    code: str | None = None
    is_active: bool = True


class DepartmentCreate(DepartmentBase):
    unit_id: int
    model_config = ConfigDict(
        json_schema_extra={"example": {"name": "Engineering", "code": "ENG", "unit_id": 1, "is_active": True}}
    )


class DepartmentUpdate(BaseModel):
    name: str | None = None
    code: str | None = None
    is_active: bool | None = None
    model_config = ConfigDict(json_schema_extra={"example": {"name": "Engineering", "is_active": False}})


class DepartmentUpsert(DepartmentUpdate):
    unit_id: int | None = None


class DepartmentRead(DepartmentBase):
    id: int
    erp_id: str | None = None
    unit_id: int
    unit_is_active: bool | None = None
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


class UnitBase(BaseModel):
    name: str
    code: str | None = None
    address_line1: str | None = None
    address_line2: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    postal_code: str | None = None
    is_active: bool = True


class UnitCreate(UnitBase):
    model_config = ConfigDict(
        json_schema_extra={"example": {"name": "Mumbai Unit", "code": "MUM", "city": "Mumbai", "is_active": True}}
    )


class UnitUpdate(BaseModel):
    name: str | None = None
    code: str | None = None
    address_line1: str | None = None
    address_line2: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    postal_code: str | None = None
    is_active: bool | None = None
    model_config = ConfigDict(json_schema_extra={"example": {"name": "Mumbai Unit", "is_active": False}})


class UnitRead(UnitBase):
    id: int
    erp_id: str | None = None
    organization_id: int
    created_at: datetime
    updated_at: datetime
    departments: list[DepartmentRead] = []
    model_config = ConfigDict(from_attributes=True)
