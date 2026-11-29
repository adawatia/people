export type WorkflowType = 'LEAVE' | 'LEAVE_CANCELLATION' | 'WORK_ARRANGEMENT' | 'OVERTIME'
export type FlowScopeType = 'ORGANIZATION' | 'UNIT' | 'DEPARTMENT'
export type RequesterRole = 'ANY' | 'EMPLOYEE' | 'DEPARTMENT_MANAGER' | 'HR_ADMIN'
export type ApproverType
  = | 'REPORTING_MANAGER'
    | 'SKIP_LEVEL_MANAGER'
    | 'SPECIFIC_EMPLOYEE'
    | 'DEPARTMENT_MANAGER'
    | 'UNIT_HR'
    | 'ORG_HR'

export interface ApprovalFlowStep {
  id?: number
  step_order?: number
  approver_type: ApproverType
  specific_employee_id?: number | null
  specific_employee_name?: string | null
  specific_employee_code?: string | null
  label?: string | null
}

export interface ApprovalFlow {
  id: number
  workflow_type: WorkflowType
  name: string
  description?: string | null
  scope_type: FlowScopeType
  scope_id?: number | null
  scope_name?: string | null
  is_active: boolean
  version: number
  assignments_count?: number
  created_at: string
  updated_at: string
  steps: ApprovalFlowStep[]
}

export interface ApprovalFlowAssignment {
  id: number
  workflow_type: WorkflowType
  flow_id: number
  flow_name: string
  flow_version: number
  flow_steps: ApprovalFlowStep[]
  scope_type: FlowScopeType
  scope_id?: number | null
  scope_name?: string | null
  requester_role: RequesterRole
  designation_id?: number | null
  designation_name?: string | null
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface ApprovalFlowAssignmentBulkCreate {
  workflow_type: WorkflowType
  flow_id: number
  scope_type: FlowScopeType
  scope_ids: number[]
  requester_role: RequesterRole
  designation_id?: number | null
}

export interface ApprovalStepExecution {
  id: number
  step_order: number
  approver_type: string
  label?: string | null
  status: string
  resolved_approver_employee_id?: number | null
  resolved_approver_name?: string | null
  acted_by_employee_id?: number | null
  acted_by_name?: string | null
  acted_at?: string | null
  remarks?: string | null
}

export interface ApprovalInstanceSummary {
  id: number
  entity_type: string
  entity_id: number
  flow_name: string
  current_step_order?: number | null
  total_steps: number
  status: string
  current_step_label?: string | null
  current_approver_type?: string | null
  can_current_user_act: boolean
  steps: ApprovalStepExecution[]
}

export interface ApprovalPreviewStep {
  step_order: number
  approver_type: ApproverType
  label?: string | null
  resolved_employee_id?: number | null
  resolved_employee_name?: string | null
  resolved_employee_code?: string | null
  status: 'WILL_RUN' | 'AUTO_SKIP' | 'FALLBACK_HR'
  reason?: string | null
}

export interface ApprovalFlowPreviewResponse {
  flow_id?: number | null
  flow_name: string
  scope_type: FlowScopeType | 'BUILTIN_DEFAULT'
  matched_rule_summary?: string | null
  steps: ApprovalPreviewStep[]
}

export interface PendingApprovalCounts {
  total: number
  leave: number
  work_arrangement: number
  overtime: number
}
