<script setup lang="ts">
import type { EmployeePage } from '#shared/types/employee'
import type { PaginatedResponse } from '#shared/types/pagination'
import type {
  ApprovalFlow,
  ApprovalFlowAssignment,
  ApprovalFlowPreviewResponse,
  ApproverType,
  FlowScopeType,
  RequesterRole,
  WorkflowType
} from '#shared/types/approval-flow'

interface BuilderStep {
  uid: number
  approver_type: ApproverType
  specific_employee_id?: number
  label: string
}

const { t } = useI18n()
useSeoMeta({ title: () => t('nav.workflows') })

const auth = useAuth()
const api = useHrmsApi()
const toast = useToast()

const canManage = computed(() => auth.hasPermission('workflow.manage'))
const isOrgScope = computed(() => auth.scopeType.value === 'ORGANIZATION')

const WORKFLOW_TYPES: WorkflowType[] = ['LEAVE', 'LEAVE_CANCELLATION', 'WORK_ARRANGEMENT', 'OVERTIME']
const APPROVER_TYPES: ApproverType[] = [
  'REPORTING_MANAGER',
  'SKIP_LEVEL_MANAGER',
  'DEPARTMENT_MANAGER',
  'UNIT_HR',
  'ORG_HR',
  'SPECIFIC_EMPLOYEE'
]
const REQUESTER_ROLES: RequesterRole[] = ['ANY', 'EMPLOYEE', 'DEPARTMENT_MANAGER', 'HR_ADMIN']

const activeWorkflow = ref<WorkflowType>('LEAVE')
const studioTab = ref<'rules' | 'builder'>('rules')
const editingFlowId = ref<number | null>(null)
const saving = ref(false)
const deletingFlowId = ref<number | null>(null)
const deletingRuleId = ref<number | null>(null)
const dragIndex = ref<number | null>(null)

let stepCounter = 1
function nextUid() {
  stepCounter += 1
  return stepCounter
}

const form = reactive({
  name: '',
  description: '',
  template_only: false,
  scope_type: (isOrgScope.value ? 'ORGANIZATION' : 'UNIT') as FlowScopeType,
  scope_id: 0,
  unit_filter: 0,
  requester_role: 'ANY' as RequesterRole,
  steps: [
    { uid: 1, approver_type: 'REPORTING_MANAGER' as ApproverType, specific_employee_id: undefined, label: 'Reporting Manager' },
    { uid: 2, approver_type: 'DEPARTMENT_MANAGER' as ApproverType, specific_employee_id: undefined, label: 'Department Manager' },
    { uid: 3, approver_type: 'UNIT_HR' as ApproverType, specific_employee_id: undefined, label: 'Unit HR' }
  ] as BuilderStep[]
})
stepCounter = 10

const { data: flows, pending: pendingFlows, error: flowsError, refresh: refreshFlows } = useAsyncData(
  'approval-flows-list',
  async () => {
    if (!canManage.value) return [] as ApprovalFlow[]
    return await api.request<ApprovalFlow[]>('approval-flows/')
  },
  { watch: [canManage] }
)

const { data: assignments, pending: pendingAssignments, error: assignmentsError, refresh: refreshAssignments } = useAsyncData(
  'approval-flow-assignments',
  async () => {
    if (!canManage.value) return [] as ApprovalFlowAssignment[]
    return await api.request<ApprovalFlowAssignment[]>('approval-flows/assignments')
  },
  { watch: [canManage] }
)

async function refreshAll() {
  await Promise.all([refreshFlows(), refreshAssignments()])
}

const flowsForWorkflow = computed(() => (flows.value || []).filter(flow => flow.workflow_type === activeWorkflow.value))
const rulesForWorkflow = computed(() => {
  const rank: Record<FlowScopeType, number> = { DEPARTMENT: 0, UNIT: 1, ORGANIZATION: 2 }
  return (assignments.value || [])
    .filter(rule => rule.workflow_type === activeWorkflow.value)
    .slice()
    .sort((a, b) => rank[a.scope_type] - rank[b.scope_type] || a.requester_role.localeCompare(b.requester_role))
})

// Multi-scope directory lists for guided bulk assignment modal
const assignModalOpen = ref(false)
const assigning = ref(false)
const assignForm = reactive({
  flow_id: undefined as number | undefined,
  scope_type: (isOrgScope.value ? 'DEPARTMENT' : 'UNIT') as FlowScopeType,
  unit_filter: 0,
  scope_ids: [] as number[],
  requester_role: 'EMPLOYEE' as RequesterRole
})

const { data: unitsPage } = useLazyAsyncData(
  'workflow-units-lookup',
  async () => {
    if (!canManage.value) return { items: [], total: 0, page: 1, page_size: 200, total_pages: 0, has_next: false, has_prev: false } satisfies PaginatedResponse<{ id: number, name: string }>
    return await api.request<PaginatedResponse<{ id: number, name: string }>>('org/units', {
      query: { page: 1, page_size: 200 }
    })
  },
  { watch: [canManage] }
)

const { data: departmentsPage } = useLazyAsyncData(
  'workflow-departments-lookup',
  async () => {
    if (!canManage.value) return { items: [], total: 0, page: 1, page_size: 200, total_pages: 0, has_next: false, has_prev: false } satisfies PaginatedResponse<{ id: number, name: string, unit_id?: number }>
    return await api.request<PaginatedResponse<{ id: number, name: string, unit_id?: number }>>('org/departments', {
      query: { page: 1, page_size: 200, unit_id: assignForm.unit_filter || undefined }
    })
  },
  { watch: [canManage, () => assignForm.unit_filter] }
)

const unitMenuOptions = computed(() => (unitsPage.value?.items || []).map(item => ({ id: item.id, label: item.name })))
const departmentMenuOptions = computed(() => (departmentsPage.value?.items || []).map(item => ({ id: item.id, label: item.name })))

const templateSelectOptions = computed(() => flowsForWorkflow.value.map(flow => ({
  label: `${flow.name} (v${flow.version} · ${flow.steps.length})`,
  value: flow.id
})))

// Searchable employee options for SPECIFIC_EMPLOYEE steps & simulator (separate search states)
const employeeSearch = ref('')
const debouncedEmployeeSearch = ref('')
let employeeSearchTimer: ReturnType<typeof setTimeout> | null = null
watch(employeeSearch, (val) => {
  if (employeeSearchTimer) clearTimeout(employeeSearchTimer)
  employeeSearchTimer = setTimeout(() => {
    debouncedEmployeeSearch.value = val.trim()
  }, 200)
})
const { data: employeePage, pending: loadingEmployees } = useLazyAsyncData(
  'workflow-employee-picker',
  (_app, { signal }) => api.request<EmployeePage>('employees/', {
    query: { status: 'ACTIVE', page: 1, page_size: 25, search: debouncedEmployeeSearch.value || undefined },
    signal
  }),
  { watch: [debouncedEmployeeSearch] }
)

const employeeOptions = computed(() => (employeePage.value?.items || []).map(emp => ({
  id: emp.id,
  label: `${emp.full_name || `${emp.first_name} ${emp.last_name || ''}`.trim()} (${emp.employee_code})`
})))

const simulatorEmployeeSearch = ref('')
const debouncedSimSearch = ref('')
let simSearchTimer: ReturnType<typeof setTimeout> | null = null
watch(simulatorEmployeeSearch, (val) => {
  if (simSearchTimer) clearTimeout(simSearchTimer)
  simSearchTimer = setTimeout(() => {
    debouncedSimSearch.value = val.trim()
  }, 200)
})
const { data: simulatorEmployeePage, pending: loadingSimulatorEmployees } = useLazyAsyncData(
  'workflow-simulator-employee-picker',
  (_app, { signal }) => api.request<EmployeePage>('employees/', {
    query: { status: 'ACTIVE', page: 1, page_size: 25, search: debouncedSimSearch.value || undefined },
    signal
  }),
  { watch: [debouncedSimSearch] }
)

const simulatorEmployeeOptions = computed(() => (simulatorEmployeePage.value?.items || []).map(emp => ({
  id: emp.id,
  label: `${emp.full_name || `${emp.first_name} ${emp.last_name || ''}`.trim()} (${emp.employee_code})`
})))

const scopeOptions = computed(() => {
  const options: { label: string, value: FlowScopeType }[] = []
  if (isOrgScope.value) options.push({ label: t('workflows.scopes.ORGANIZATION'), value: 'ORGANIZATION' })
  options.push({ label: t('workflows.scopes.UNIT'), value: 'UNIT' })
  options.push({ label: t('workflows.scopes.DEPARTMENT'), value: 'DEPARTMENT' })
  return options
})

const roleOptions = computed(() => REQUESTER_ROLES.map(role => ({
  label: t(`workflows.roles.${role}`),
  value: role
})))

const approverOptions = computed(() => APPROVER_TYPES.map(type => ({
  label: t(`workflow.approverTypes.${type}`),
  value: type
})))

const presets = computed(() => [
  {
    key: 'emp_dept_hr',
    label: t('workflows.presets.empDeptHr'),
    steps: [
      { approver_type: 'REPORTING_MANAGER' as ApproverType, label: t('workflow.approverTypes.REPORTING_MANAGER') },
      { approver_type: 'DEPARTMENT_MANAGER' as ApproverType, label: t('workflow.approverTypes.DEPARTMENT_MANAGER') },
      { approver_type: 'UNIT_HR' as ApproverType, label: t('workflow.approverTypes.UNIT_HR') }
    ]
  },
  {
    key: 'direct_hr',
    label: t('workflows.presets.directHr'),
    steps: [
      { approver_type: 'UNIT_HR' as ApproverType, label: t('workflow.approverTypes.UNIT_HR') }
    ]
  },
  {
    key: 'manager_only',
    label: t('workflows.presets.managerOnly'),
    steps: [
      { approver_type: 'REPORTING_MANAGER' as ApproverType, label: t('workflow.approverTypes.REPORTING_MANAGER') }
    ]
  },
  {
    key: 'dept_org_hr',
    label: t('workflows.presets.deptOrgHr'),
    steps: [
      { approver_type: 'DEPARTMENT_MANAGER' as ApproverType, label: t('workflow.approverTypes.DEPARTMENT_MANAGER') },
      { approver_type: 'ORG_HR' as ApproverType, label: t('workflow.approverTypes.ORG_HR') }
    ]
  }
])

function applyPreset(preset: { label: string, steps: { approver_type: ApproverType, label: string }[] }) {
  if (!form.name.trim()) form.name = `${t(`workflows.types.${activeWorkflow.value}`)} — ${preset.label}`
  form.steps = preset.steps.map(step => ({
    uid: nextUid(),
    approver_type: step.approver_type,
    specific_employee_id: undefined,
    label: step.label
  }))
}

function insertStepAt(index: number) {
  if (form.steps.length >= 10) return
  form.steps.splice(index, 0, {
    uid: nextUid(),
    approver_type: 'UNIT_HR',
    specific_employee_id: undefined,
    label: t('workflow.approverTypes.UNIT_HR')
  })
}

function moveStep(index: number, delta: number) {
  const target = index + delta
  if (target < 0 || target >= form.steps.length) return
  const next = [...form.steps]
  const [moved] = next.splice(index, 1)
  if (!moved) return
  next.splice(target, 0, moved)
  form.steps = next
}

function onStepDragStart(index: number) {
  dragIndex.value = index
}

function onStepDrop(targetIndex: number) {
  if (dragIndex.value === null || dragIndex.value === targetIndex) {
    dragIndex.value = null
    return
  }
  const next = [...form.steps]
  const [moved] = next.splice(dragIndex.value, 1)
  if (moved) {
    next.splice(targetIndex, 0, moved)
    form.steps = next
  }
  dragIndex.value = null
}

function duplicateStep(index: number) {
  if (form.steps.length >= 10) return
  const item = form.steps[index]
  if (!item) return
  form.steps.splice(index + 1, 0, { ...item, uid: nextUid() })
}

function removeStep(index: number) {
  if (form.steps.length <= 1) return
  form.steps.splice(index, 1)
}

function stepMenuItems(index: number) {
  return [
    [
      { label: t('workflows.actions.moveUp'), icon: 'i-lucide-arrow-up', disabled: index === 0, onSelect: () => moveStep(index, -1) },
      { label: t('workflows.actions.moveDown'), icon: 'i-lucide-arrow-down', disabled: index === form.steps.length - 1, onSelect: () => moveStep(index, 1) },
      { label: t('workflows.actions.duplicate'), icon: 'i-lucide-copy-plus', disabled: form.steps.length >= 10, onSelect: () => duplicateStep(index) }
    ],
    [
      { label: t('workflows.actions.removeStep'), icon: 'i-lucide-trash-2', disabled: form.steps.length <= 1, onSelect: () => removeStep(index) }
    ]
  ]
}

function resetBuilder() {
  editingFlowId.value = null
  form.name = ''
  form.description = ''
  form.template_only = false
  form.scope_type = isOrgScope.value ? 'ORGANIZATION' : 'UNIT'
  form.scope_id = 0
  form.unit_filter = 0
  form.requester_role = 'ANY'
  form.steps = [
    { uid: nextUid(), approver_type: 'REPORTING_MANAGER', specific_employee_id: undefined, label: t('workflow.approverTypes.REPORTING_MANAGER') },
    { uid: nextUid(), approver_type: 'DEPARTMENT_MANAGER', specific_employee_id: undefined, label: t('workflow.approverTypes.DEPARTMENT_MANAGER') },
    { uid: nextUid(), approver_type: 'UNIT_HR', specific_employee_id: undefined, label: t('workflow.approverTypes.UNIT_HR') }
  ]
}

function startEditFlow(flow: ApprovalFlow) {
  activeWorkflow.value = flow.workflow_type
  editingFlowId.value = flow.id
  form.name = flow.name
  form.description = flow.description || ''
  form.scope_type = flow.scope_type
  form.scope_id = flow.scope_id || 0
  form.unit_filter = 0
  form.requester_role = 'ANY'
  form.template_only = false
  form.steps = flow.steps.map(step => ({
    uid: nextUid(),
    approver_type: step.approver_type,
    specific_employee_id: step.specific_employee_id ?? undefined,
    label: step.label || t(`workflow.approverTypes.${step.approver_type}`)
  }))
  studioTab.value = 'builder'
}

watch(() => form.unit_filter, () => {
  if (form.scope_type === 'DEPARTMENT') {
    form.scope_id = 0
  }
})

watch(() => assignForm.unit_filter, () => {
  assignForm.scope_ids = []
})

function openFlowFromRule(rule: ApprovalFlowAssignment) {
  const match = (flows.value || []).find(f => f.id === rule.flow_id)
  if (match) {
    startEditFlow(match)
  } else {
    studioTab.value = 'builder'
  }
}

function openAssignModal(preselectFlow?: ApprovalFlow) {
  assignForm.flow_id = preselectFlow?.id ?? flowsForWorkflow.value[0]?.id
  assignForm.scope_type = 'DEPARTMENT'
  assignForm.unit_filter = 0
  assignForm.scope_ids = []
  assignForm.requester_role = 'EMPLOYEE'
  assignModalOpen.value = true
}

async function submitAssignment() {
  if (assigning.value) return
  if (!assignForm.flow_id) {
    toast.add({ title: t('workflows.validation.templateRequired'), color: 'warning' })
    return
  }
  if (assignForm.scope_type !== 'ORGANIZATION' && assignForm.scope_ids.length === 0) {
    toast.add({ title: t('workflows.validation.targetsRequired'), color: 'warning' })
    return
  }
  assigning.value = true
  try {
    const created = await api.request<ApprovalFlowAssignment[]>('approval-flows/assignments', {
      method: 'POST',
      body: {
        workflow_type: activeWorkflow.value,
        flow_id: assignForm.flow_id,
        scope_type: assignForm.scope_type,
        scope_ids: assignForm.scope_type === 'ORGANIZATION' ? [] : assignForm.scope_ids,
        requester_role: assignForm.requester_role
      }
    })
    toast.add({
      title: t('workflows.toasts.assigned', { count: created.length }),
      color: 'success',
      icon: 'i-lucide-circle-check'
    })
    assignModalOpen.value = false
    await refreshAll()
    if (simulatorEmployeeId.value) await runPreview()
  } catch (requestError) {
    const candidate = requestError as { data?: { statusMessage?: string } }
    toast.add({ title: t('workflows.toasts.assignError'), description: candidate.data?.statusMessage || '', color: 'error' })
  } finally {
    assigning.value = false
  }
}

async function removeRule(rule: ApprovalFlowAssignment) {
  if (deletingRuleId.value) return
  deletingRuleId.value = rule.id
  try {
    await api.request(`approval-flows/assignments/${rule.id}`, { method: 'DELETE' })
    toast.add({ title: t('workflows.toasts.ruleRemoved'), color: 'success' })
    await refreshAll()
    if (simulatorEmployeeId.value) await runPreview()
  } catch (requestError) {
    const candidate = requestError as { data?: { statusMessage?: string } }
    toast.add({ title: t('workflows.toasts.deleteError'), description: candidate.data?.statusMessage || '', color: 'error' })
  } finally {
    deletingRuleId.value = null
  }
}

async function saveFlow() {
  if (saving.value) return
  if (form.name.trim().length < 2) {
    toast.add({ title: t('workflows.validation.nameRequired'), color: 'warning' })
    return
  }
  if (!editingFlowId.value && !form.template_only && form.scope_type !== 'ORGANIZATION' && !form.scope_id) {
    toast.add({ title: t('workflows.validation.scopeRequired'), color: 'warning' })
    return
  }
  const invalidSpecific = form.steps.some(step => step.approver_type === 'SPECIFIC_EMPLOYEE' && !step.specific_employee_id)
  if (invalidSpecific) {
    toast.add({ title: t('workflows.validation.employeeRequired'), color: 'warning' })
    return
  }

  saving.value = true
  try {
    const stepsPayload = form.steps.map(step => ({
      approver_type: step.approver_type,
      specific_employee_id: step.approver_type === 'SPECIFIC_EMPLOYEE' ? step.specific_employee_id : null,
      label: step.label?.trim() || null
    }))
    if (editingFlowId.value) {
      await api.request(`approval-flows/${editingFlowId.value}`, {
        method: 'PUT',
        body: {
          name: form.name.trim(),
          description: form.description.trim() || null,
          is_active: true,
          steps: stepsPayload
        }
      })
      toast.add({ title: t('workflows.toasts.updated'), color: 'success', icon: 'i-lucide-circle-check' })
    } else {
      await api.request('approval-flows/', {
        method: 'POST',
        body: {
          workflow_type: activeWorkflow.value,
          name: form.name.trim(),
          description: form.description.trim() || null,
          template_only: form.template_only,
          scope_type: form.scope_type,
          scope_id: form.template_only || form.scope_type === 'ORGANIZATION' ? null : form.scope_id,
          requester_role: form.requester_role,
          steps: stepsPayload
        }
      })
      toast.add({ title: t('workflows.toasts.created'), color: 'success', icon: 'i-lucide-circle-check' })
    }
    resetBuilder()
    await refreshAll()
    if (simulatorEmployeeId.value) await runPreview()
  } catch (requestError) {
    const candidate = requestError as { data?: { statusMessage?: string } }
    toast.add({ title: t('workflows.toasts.saveError'), description: candidate.data?.statusMessage || '', color: 'error' })
  } finally {
    saving.value = false
  }
}

async function deleteFlow(flow: ApprovalFlow) {
  if (deletingFlowId.value) return
  deletingFlowId.value = flow.id
  try {
    await api.request(`approval-flows/${flow.id}`, { method: 'DELETE' })
    toast.add({ title: t('workflows.toasts.deleted'), color: 'success' })
    if (editingFlowId.value === flow.id) resetBuilder()
    await refreshAll()
    if (simulatorEmployeeId.value) await runPreview()
  } catch (requestError) {
    const candidate = requestError as { data?: { statusMessage?: string } }
    toast.add({ title: t('workflows.toasts.deleteError'), description: candidate.data?.statusMessage || '', color: 'error' })
  } finally {
    deletingFlowId.value = null
  }
}

// Live Flow Simulator
const simulatorEmployeeId = ref<number | undefined>(undefined)
const previewLoading = ref(false)
const previewError = ref('')
const previewResult = ref<ApprovalFlowPreviewResponse | null>(null)
let previewAbort: AbortController | null = null

async function runPreview() {
  if (!simulatorEmployeeId.value) return
  previewAbort?.abort()
  previewAbort = new AbortController()
  const { signal } = previewAbort
  previewLoading.value = true
  previewError.value = ''
  try {
    previewResult.value = await api.request<ApprovalFlowPreviewResponse>('approval-flows/preview', {
      method: 'POST',
      signal,
      body: {
        workflow_type: activeWorkflow.value,
        employee_id: simulatorEmployeeId.value
      }
    })
  } catch (err) {
    if ((err as { name?: string })?.name === 'AbortError') return
    previewResult.value = null
    previewError.value = extractApiError(err, t('workflows.loadError'))
  } finally {
    if (!signal.aborted) {
      previewLoading.value = false
    }
  }
}

watch([simulatorEmployeeId, activeWorkflow], () => {
  if (simulatorEmployeeId.value) void runPreview()
})

function ruleMenu(rule: ApprovalFlowAssignment) {
  return [
    [
      { label: t('workflows.actions.createInBuilder'), icon: 'i-lucide-pencil', onSelect: () => openFlowFromRule(rule) }
    ],
    [
      { label: t('workflows.actions.removeRule'), icon: 'i-lucide-unlink', disabled: deletingRuleId.value === rule.id, onSelect: () => removeRule(rule) }
    ]
  ]
}

function templateMenu(flow: ApprovalFlow) {
  return [
    [
      { label: t('workflows.actions.editFlow'), icon: 'i-lucide-pencil', onSelect: () => startEditFlow(flow) },
      { label: t('workflows.assignFlow'), icon: 'i-lucide-git-branch-plus', onSelect: () => openAssignModal(flow) }
    ],
    [
      { label: t('workflows.actions.deleteFlow'), icon: 'i-lucide-trash-2', disabled: deletingFlowId.value === flow.id, onSelect: () => deleteFlow(flow) }
    ]
  ]
}

function scopeBadgeColor(scopeType: FlowScopeType) {
  if (scopeType === 'DEPARTMENT') return 'info'
  if (scopeType === 'UNIT') return 'warning'
  return 'primary'
}
</script>

<template>
  <div class="people-page space-y-5">
    <div class="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
      <div>
        <h1 class="text-2xl font-semibold tracking-tight sm:text-3xl">
          {{ t('workflows.title') }}
        </h1>
        <p class="mt-1.5 max-w-2xl text-sm text-muted">
          {{ t('workflows.subtitle') }}
        </p>
      </div>
      <div
        v-if="canManage"
        class="flex flex-wrap items-center gap-2"
      >
        <UButton
          v-if="editingFlowId && studioTab === 'builder'"
          color="neutral"
          variant="outline"
          icon="i-lucide-plus"
          @click="resetBuilder"
        >
          {{ t('workflows.newFlow') }}
        </UButton>
        <UButton
          icon="i-lucide-git-branch-plus"
          @click="openAssignModal()"
        >
          {{ t('workflows.assignFlow') }}
        </UButton>
      </div>
    </div>

    <UAlert
      v-if="!canManage"
      color="warning"
      variant="soft"
      icon="i-lucide-shield-alert"
      :title="t('workflows.noAccessTitle')"
      :description="t('workflows.noAccessDescription')"
    />

    <template v-else>
      <div class="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <label class="mobile-tab-select">
          <span class="sr-only">Workflow type</span>
          <select
            :value="activeWorkflow"
            @change="activeWorkflow = ($event.target as HTMLSelectElement).value as WorkflowType; resetBuilder()"
          >
            <option
              v-for="wf in WORKFLOW_TYPES"
              :key="wf"
              :value="wf"
            >
              {{ t(`workflows.types.${wf}`) }} ({{ (assignments || []).filter(r => r.workflow_type === wf).length }})
            </option>
          </select>
        </label>
        <div
          data-page-tabs
          data-page-tabs-mobile-select
          class="flex gap-2 overflow-x-auto border-b border-[var(--people-border)]"
        >
          <button
            v-for="wf in WORKFLOW_TYPES"
            :key="wf"
            type="button"
            class="flex shrink-0 items-center gap-2 border-b-2 px-3 py-2 text-xs font-semibold sm:text-sm"
            :class="activeWorkflow === wf ? 'border-primary text-primary' : 'border-transparent text-muted'"
            :aria-pressed="activeWorkflow === wf"
            @click="activeWorkflow = wf; resetBuilder()"
          >
            <span>{{ t(`workflows.types.${wf}`) }}</span>
            <UBadge
              :label="String((assignments || []).filter(r => r.workflow_type === wf).length)"
              :color="activeWorkflow === wf ? 'primary' : 'neutral'"
              variant="soft"
              size="xs"
            />
          </button>
        </div>

        <div class="inline-flex shrink-0 rounded-xl border border-[var(--people-border)] bg-[var(--people-surface)] p-1">
          <button
            type="button"
            class="inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition sm:text-sm"
            :class="studioTab === 'rules' ? 'bg-primary text-white shadow-xs' : 'text-muted hover:text-[var(--people-text)]'"
            @click="studioTab = 'rules'"
          >
            <UIcon
              name="i-lucide-table-properties"
              class="size-4"
            />
            <span>{{ t('workflows.tabs.rules') }}</span>
          </button>
          <button
            type="button"
            class="inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition sm:text-sm"
            :class="studioTab === 'builder' ? 'bg-primary text-white shadow-xs' : 'text-muted hover:text-[var(--people-text)]'"
            @click="studioTab = 'builder'"
          >
            <UIcon
              name="i-lucide-workflow"
              class="size-4"
            />
            <span>{{ t('workflows.tabs.builder') }}</span>
          </button>
        </div>
      </div>

      <!-- TAB 1: Approval Rules Matrix -->
      <WorkflowsRulesMatrix
        v-if="studioTab === 'rules'"
        :rules="rulesForWorkflow"
        :pending="pendingAssignments"
        :has-assignments="Boolean(assignments)"
        :error="assignmentsError"
        :rule-menu="ruleMenu"
        :scope-badge-color="scopeBadgeColor"
        @open-builder="studioTab = 'builder'"
        @open-assign="openAssignModal()"
      />

      <!-- TAB 2: Interactive Flow Builder & Live Simulator -->
      <div
        v-else
        class="grid gap-5 xl:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]"
      >
        <WorkflowsFlowBuilder
          v-model:form="form"
          v-model:employee-search="employeeSearch"
          :editing-flow-id="editingFlowId"
          :saving="saving"
          :drag-index="dragIndex"
          :presets="presets"
          :scope-options="scopeOptions"
          :role-options="roleOptions"
          :approver-options="approverOptions"
          :employee-options="employeeOptions"
          :loading-employees="loadingEmployees"
          :step-menu-items="stepMenuItems"
          @apply-preset="applyPreset"
          @insert-step="insertStepAt"
          @move-step="moveStep"
          @drag-start="onStepDragStart"
          @drop-step="onStepDrop"
          @reset="resetBuilder"
          @save="saveFlow"
        />

        <div class="space-y-5">
          <WorkflowsFlowSimulator
            v-model:employee-id="simulatorEmployeeId"
            v-model:search-term="simulatorEmployeeSearch"
            :employee-options="simulatorEmployeeOptions"
            :loading-employees="loadingSimulatorEmployees"
            :preview-loading="previewLoading"
            :preview-error="previewError"
            :preview-result="previewResult"
          />

          <WorkflowsFlowTemplateList
            :flows="flowsForWorkflow"
            :pending="pendingFlows"
            :has-flows="Boolean(flows)"
            :error="flowsError"
            :template-menu="templateMenu"
          />
        </div>
      </div>
    </template>

    <WorkflowsAssignModal
      v-model:open="assignModalOpen"
      v-model:assign-form="assignForm"
      :flows-count="flowsForWorkflow.length"
      :template-select-options="templateSelectOptions"
      :scope-options="scopeOptions"
      :role-options="roleOptions"
      :unit-menu-options="unitMenuOptions"
      :department-menu-options="departmentMenuOptions"
      :assigning="assigning"
      @open-builder="studioTab = 'builder'"
      @submit="submitAssignment"
    />
  </div>
</template>
