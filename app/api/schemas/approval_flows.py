from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

WorkflowType = Literal["LEAVE", "LEAVE_CANCELLATION", "WORK_ARRANGEMENT", "OVERTIME"]
FlowScopeType = Literal["ORGANIZATION", "UNIT", "DEPARTMENT"]
RequesterRole = Literal["ANY", "EMPLOYEE", "DEPARTMENT_MANAGER", "HR_ADMIN", "ORGANIZATION_OWNER"]
ApproverType = Literal[
    "REPORTING_MANAGER",
    "SKIP_LEVEL_MANAGER",
    "SPECIFIC_EMPLOYEE",
    "DEPARTMENT_MANAGER",
    "UNIT_HR",
    "ORG_HR",
]


class ApprovalFlowStepIn(BaseModel):
    approver_type: ApproverType
    specific_employee_id: int | None = None
    label: str | None = Field(default=None, max_length=120)

    @model_validator(mode="after")
    def validate_specific_employee(self) -> ApprovalFlowStepIn:
        if self.approver_type == "SPECIFIC_EMPLOYEE" and not self.specific_employee_id:
            raise ValueError("specific_employee_id is required when approver_type is SPECIFIC_EMPLOYEE")
        if self.approver_type != "SPECIFIC_EMPLOYEE":
            self.specific_employee_id = None
        if self.label is not None:
            self.label = self.label.strip() or None
        return self


class ApprovalFlowStepRead(BaseModel):
    id: int
    step_order: int
    approver_type: ApproverType
    specific_employee_id: int | None = None
    specific_employee_name: str | None = None
    specific_employee_code: str | None = None
    label: str | None = None
    model_config = ConfigDict(from_attributes=True)


class ApprovalFlowCreate(BaseModel):
    workflow_type: WorkflowType
    name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=400)
    scope_type: FlowScopeType = "ORGANIZATION"
    scope_id: int | None = None
    requester_role: RequesterRole = "ANY"
    designation_id: int | None = None
    template_only: bool = False
    steps: list[ApprovalFlowStepIn] = Field(min_length=1, max_length=10)

    @model_validator(mode="after")
    def validate_scope(self) -> ApprovalFlowCreate:
        self.name = self.name.strip()
        if self.description is not None:
            self.description = self.description.strip() or None
        if self.template_only:
            return self
        if self.scope_type == "ORGANIZATION":
            self.scope_id = None
        elif not self.scope_id:
            raise ValueError("scope_id is required for UNIT and DEPARTMENT flow scopes")
        return self


class ApprovalFlowUpdate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=400)
    is_active: bool = True
    steps: list[ApprovalFlowStepIn] = Field(min_length=1, max_length=10)

    @model_validator(mode="after")
    def clean_fields(self) -> ApprovalFlowUpdate:
        self.name = self.name.strip()
        if self.description is not None:
            self.description = self.description.strip() or None
        return self


class ApprovalFlowRead(BaseModel):
    id: int
    workflow_type: WorkflowType
    name: str
    description: str | None = None
    scope_type: FlowScopeType
    scope_id: int | None = None
    scope_name: str | None = None
    is_active: bool
    version: int
    assignments_count: int = 0
    created_at: datetime
    updated_at: datetime
    steps: list[ApprovalFlowStepRead] = Field(default_factory=list)
    model_config = ConfigDict(from_attributes=True)


class ApprovalFlowAssignmentBulkCreate(BaseModel):
    workflow_type: WorkflowType
    flow_id: int
    scope_type: FlowScopeType = "ORGANIZATION"
    scope_ids: list[int] = Field(default_factory=list)
    requester_role: RequesterRole = "ANY"
    designation_id: int | None = None

    @model_validator(mode="after")
    def validate_targets(self) -> ApprovalFlowAssignmentBulkCreate:
        if self.scope_type == "ORGANIZATION":
            self.scope_ids = []
        elif not self.scope_ids:
            raise ValueError("At least one unit or department must be selected")
        return self


class ApprovalFlowAssignmentRead(BaseModel):
    id: int
    workflow_type: WorkflowType
    flow_id: int
    flow_name: str
    flow_version: int
    flow_steps: list[ApprovalFlowStepRead] = Field(default_factory=list)
    scope_type: FlowScopeType
    scope_id: int | None = None
    scope_name: str | None = None
    requester_role: RequesterRole
    designation_id: int | None = None
    designation_name: str | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ApprovalFlowPreviewRequest(BaseModel):
    workflow_type: WorkflowType
    employee_id: int | None = None
    unit_id: int | None = None
    department_id: int | None = None
    requester_role: RequesterRole = "ANY"
    designation_id: int | None = None


class ApprovalPreviewStep(BaseModel):
    step_order: int
    approver_type: ApproverType
    label: str | None = None
    resolved_employee_id: int | None = None
    resolved_employee_name: str | None = None
    resolved_employee_code: str | None = None
    status: Literal["WILL_RUN", "AUTO_SKIP", "FALLBACK_HR"]
    reason: str | None = None


class ApprovalFlowPreviewResponse(BaseModel):
    flow_id: int | None = None
    flow_name: str
    scope_type: FlowScopeType | Literal["BUILTIN_DEFAULT"]
    matched_rule_summary: str | None = None
    steps: list[ApprovalPreviewStep] = Field(default_factory=list)


class ApprovalStepExecutionRead(BaseModel):
    id: int
    step_order: int
    approver_type: str
    label: str | None = None
    status: str
    resolved_approver_employee_id: int | None = None
    resolved_approver_name: str | None = None
    acted_by_employee_id: int | None = None
    acted_by_name: str | None = None
    acted_at: datetime | None = None
    remarks: str | None = None
    model_config = ConfigDict(from_attributes=True)


class ApprovalInstanceSummary(BaseModel):
    id: int
    entity_type: str
    entity_id: int
    flow_name: str
    current_step_order: int | None = None
    total_steps: int
    status: str
    current_step_label: str | None = None
    current_approver_type: str | None = None
    can_current_user_act: bool = False
    steps: list[ApprovalStepExecutionRead] = Field(default_factory=list)
    model_config = ConfigDict(from_attributes=True)


class PendingApprovalCounts(BaseModel):
    total: int = 0
    leave: int = 0
    work_arrangement: int = 0
    overtime: int = 0
