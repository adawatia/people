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

// Searchable employee options for SPECIFIC_EMPLOYEE steps & simulator
const employeeSearch = ref('')
const { data: employeePage, pending: loadingEmployees } = useLazyAsyncData(
  'workflow-employee-picker',
  () => api.request<EmployeePage>('employees/', {
    query: { status: 'ACTIVE', page: 1, page_size: 25, search: employeeSearch.value.trim() || undefined }
  }),
  { watch: [employeeSearch] }
)

const employeeOptions = computed(() => (employeePage.value?.items || []).map(emp => ({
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
  form.steps = flow.steps.map(step => ({
    uid: nextUid(),
    approver_type: step.approver_type,
    specific_employee_id: step.specific_employee_id ?? undefined,
    label: step.label || t(`workflow.approverTypes.${step.approver_type}`)
  }))
  studioTab.value = 'builder'
}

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
const previewResult = ref<ApprovalFlowPreviewResponse | null>(null)

async function runPreview() {
  if (!simulatorEmployeeId.value) return
  previewLoading.value = true
  try {
    previewResult.value = await api.request<ApprovalFlowPreviewResponse>('approval-flows/preview', {
      method: 'POST',
      body: {
        workflow_type: activeWorkflow.value,
        employee_id: simulatorEmployeeId.value
      }
    })
  } catch {
    previewResult.value = null
  } finally {
    previewLoading.value = false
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
        <div
          data-page-tabs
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
      <div
        v-if="studioTab === 'rules'"
        class="space-y-4"
      >
        <UAlert
          color="info"
          variant="soft"
          icon="i-lucide-refresh-cw"
          :title="t('workflows.erpBannerTitle')"
          :description="t('workflows.erpBannerDescription')"
        />

        <section class="people-card space-y-4 p-5">
          <div class="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 class="text-base font-semibold">
                {{ t('workflows.rulesHeading') }}
              </h2>
              <p class="mt-0.5 text-xs text-muted">
                {{ t('workflows.rulesSubtitle') }}
              </p>
            </div>
            <UButton
              size="sm"
              variant="soft"
              icon="i-lucide-workflow"
              @click="studioTab = 'builder'"
            >
              {{ t('workflows.tabs.builder') }}
            </UButton>
          </div>

          <div
            v-if="pendingAssignments && !assignments"
            class="space-y-2.5"
          >
            <USkeleton
              v-for="n in 3"
              :key="n"
              class="h-20 rounded-xl"
            />
          </div>

          <UAlert
            v-else-if="assignmentsError"
            color="error"
            variant="soft"
            icon="i-lucide-circle-alert"
            :title="t('workflows.loadError')"
          />

          <div
            v-else-if="rulesForWorkflow.length === 0"
            class="rounded-xl border border-dashed border-[var(--people-border)] p-6 text-center"
          >
            <UIcon
              name="i-lucide-git-fork"
              class="mx-auto size-7 text-muted"
            />
            <p class="mt-2 text-sm font-semibold">
              {{ t('workflows.noRulesTitle') }}
            </p>
            <p class="mx-auto mt-1 max-w-md text-xs text-muted">
              {{ t('workflows.noRulesDescription') }}
            </p>
            <div class="mt-4 flex flex-wrap justify-center gap-2">
              <UButton
                size="sm"
                icon="i-lucide-git-branch-plus"
                @click="openAssignModal()"
              >
                {{ t('workflows.assignFlow') }}
              </UButton>
              <UButton
                size="sm"
                color="neutral"
                variant="outline"
                icon="i-lucide-plus"
                @click="studioTab = 'builder'"
              >
                {{ t('workflows.createHeading') }}
              </UButton>
            </div>
          </div>

          <div
            v-else
            class="grid gap-3 md:grid-cols-2"
          >
            <article
              v-for="rule in rulesForWorkflow"
              :key="rule.id"
              class="flex flex-col justify-between gap-3 rounded-xl border border-[var(--people-border)] bg-[var(--people-canvas)] p-4 transition hover:border-primary/40"
            >
              <div class="flex items-start justify-between gap-3">
                <div class="space-y-1.5">
                  <div class="flex flex-wrap items-center gap-1.5">
                    <UBadge
                      :label="rule.scope_name || t(`workflows.scopes.${rule.scope_type}`)"
                      :color="scopeBadgeColor(rule.scope_type)"
                      variant="soft"
                      size="xs"
                    />
                    <UBadge
                      :label="t(`workflows.roles.${rule.requester_role}`)"
                      color="neutral"
                      variant="outline"
                      size="xs"
                    />
                  </div>
                  <div class="flex flex-wrap items-center gap-2">
                    <h3 class="text-sm font-semibold">
                      {{ rule.flow_name }}
                    </h3>
                    <span class="text-xs text-muted">v{{ rule.flow_version }}</span>
                  </div>
                </div>
                <UDropdownMenu
                  :items="ruleMenu(rule)"
                  :content="{ align: 'end' }"
                >
                  <UTooltip :text="t('workflow.actions.moreOptions')">
                    <UButton
                      icon="i-lucide-ellipsis-vertical"
                      color="neutral"
                      variant="ghost"
                      size="xs"
                      :aria-label="t('workflow.actions.moreOptions')"
                    />
                  </UTooltip>
                </UDropdownMenu>
              </div>

              <div class="flex flex-wrap items-center gap-1.5">
                <template
                  v-for="(step, idx) in rule.flow_steps"
                  :key="step.id || idx"
                >
                  <span class="inline-flex items-center gap-1 rounded-md border border-[var(--people-border)] bg-[var(--people-surface)] px-2 py-0.5 text-xs">
                    <span class="font-semibold text-primary">{{ idx + 1 }}.</span>
                    <span>{{ step.label || t(`workflow.approverTypes.${step.approver_type}`) }}</span>
                  </span>
                  <UIcon
                    v-if="idx < rule.flow_steps.length - 1"
                    name="i-lucide-chevron-right"
                    class="size-3.5 text-muted"
                  />
                </template>
              </div>
            </article>
          </div>
        </section>
      </div>

      <!-- TAB 2: Interactive Flow Builder & Live Simulator -->
      <div
        v-else
        class="grid gap-5 xl:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]"
      >
        <section class="people-card space-y-4 p-5">
          <div class="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 class="text-base font-semibold">
                {{ editingFlowId ? t('workflows.editHeading') : t('workflows.createHeading') }}
              </h2>
              <p class="mt-0.5 text-xs text-muted">
                {{ editingFlowId ? t('workflows.editTemplateHint') : t('workflows.builderHint') }}
              </p>
            </div>
            <div class="flex flex-wrap gap-1.5">
              <UTooltip
                v-for="preset in presets"
                :key="preset.key"
                :text="t('workflows.applyPresetTooltip')"
              >
                <UButton
                  size="xs"
                  color="neutral"
                  variant="soft"
                  icon="i-lucide-sparkles"
                  @click="applyPreset(preset)"
                >
                  {{ preset.label }}
                </UButton>
              </UTooltip>
            </div>
          </div>

          <div class="grid gap-3 sm:grid-cols-2">
            <UFormField
              :label="t('workflows.fields.name')"
              required
            >
              <UInput
                v-model="form.name"
                :placeholder="t('workflows.fields.namePlaceholder')"
                class="w-full"
              />
            </UFormField>
            <UFormField :label="t('workflows.fields.description')">
              <UInput
                v-model="form.description"
                :placeholder="t('workflows.fields.descriptionPlaceholder')"
                class="w-full"
              />
            </UFormField>

            <label
              v-if="!editingFlowId"
              class="flex cursor-pointer items-start gap-2.5 rounded-xl border border-[var(--people-border)] p-3 sm:col-span-2"
            >
              <UCheckbox v-model="form.template_only" />
              <span class="text-xs font-medium text-muted">
                {{ t('workflows.saveAsTemplateOnly') }}
              </span>
            </label>

            <template v-if="!editingFlowId && !form.template_only">
              <UFormField :label="t('workflows.fields.scope')">
                <USelect
                  v-model="form.scope_type"
                  :items="scopeOptions"
                  class="w-full"
                  @update:model-value="form.scope_id = 0"
                />
              </UFormField>
              <UFormField :label="t('workflows.fields.requesterRole')">
                <USelect
                  v-model="form.requester_role"
                  :items="roleOptions"
                  class="w-full"
                />
              </UFormField>
              <UFormField
                v-if="form.scope_type === 'UNIT'"
                :label="t('workflows.fields.unit')"
                required
                class="sm:col-span-2"
              >
                <RemoteSelect
                  v-model="form.scope_id"
                  endpoint="org/units"
                  :label="t('workflows.fields.selectUnit')"
                />
              </UFormField>
              <template v-if="form.scope_type === 'DEPARTMENT'">
                <UFormField :label="t('workflows.fields.unit')">
                  <RemoteSelect
                    v-model="form.unit_filter"
                    endpoint="org/units"
                    :label="t('workflows.fields.allUnits')"
                    clearable
                  />
                </UFormField>
                <UFormField
                  :label="t('workflows.fields.department')"
                  required
                >
                  <RemoteSelect
                    v-model="form.scope_id"
                    endpoint="org/departments"
                    :label="t('workflows.fields.selectDepartment')"
                    :filters="{ unit_id: form.unit_filter || undefined }"
                  />
                </UFormField>
              </template>
            </template>
          </div>

          <div class="space-y-2.5 pt-2">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p class="text-xs font-semibold uppercase tracking-wide text-muted">
                  {{ t('workflows.stepsHeading') }} ({{ form.steps.length }})
                </p>
                <p class="text-xs text-muted">
                  {{ t('workflows.dragHint') }}
                </p>
              </div>
              <UButton
                size="xs"
                variant="soft"
                icon="i-lucide-plus"
                :disabled="form.steps.length >= 10"
                @click="insertStepAt(form.steps.length)"
              >
                {{ t('workflows.addStep') }}
              </UButton>
            </div>

            <div class="space-y-1.5">
              <div
                v-for="(step, idx) in form.steps"
                :key="step.uid"
                draggable="true"
                class="space-y-1.5"
                @dragstart="onStepDragStart(idx)"
                @dragover.prevent
                @drop="onStepDrop(idx)"
              >
                <div
                  class="rounded-xl border border-[var(--people-border)] bg-[var(--people-canvas)] p-3.5 transition"
                  :class="dragIndex === idx ? 'border-primary opacity-75' : 'hover:border-primary/40'"
                >
                  <div class="flex items-center justify-between gap-2">
                    <div class="flex items-center gap-2">
                      <UIcon
                        name="i-lucide-grip-vertical"
                        class="size-4 cursor-grab text-muted"
                      />
                      <UBadge
                        :label="`${t('workflows.step')} ${idx + 1}`"
                        color="primary"
                        variant="soft"
                        size="xs"
                      />
                      <span class="text-xs font-semibold text-muted">
                        {{ step.label || t(`workflow.approverTypes.${step.approver_type}`) }}
                      </span>
                    </div>
                    <div class="flex items-center gap-1">
                      <UTooltip :text="t('workflows.actions.moveUp')">
                        <UButton
                          icon="i-lucide-arrow-up"
                          color="neutral"
                          variant="ghost"
                          size="xs"
                          :disabled="idx === 0"
                          :aria-label="t('workflows.actions.moveUp')"
                          @click="moveStep(idx, -1)"
                        />
                      </UTooltip>
                      <UTooltip :text="t('workflows.actions.moveDown')">
                        <UButton
                          icon="i-lucide-arrow-down"
                          color="neutral"
                          variant="ghost"
                          size="xs"
                          :disabled="idx === form.steps.length - 1"
                          :aria-label="t('workflows.actions.moveDown')"
                          @click="moveStep(idx, 1)"
                        />
                      </UTooltip>
                      <UDropdownMenu
                        :items="stepMenuItems(idx)"
                        :content="{ align: 'end' }"
                      >
                        <UTooltip :text="t('workflow.actions.moreOptions')">
                          <UButton
                            icon="i-lucide-ellipsis-vertical"
                            color="neutral"
                            variant="ghost"
                            size="xs"
                            :aria-label="t('workflow.actions.moreOptions')"
                          />
                        </UTooltip>
                      </UDropdownMenu>
                    </div>
                  </div>
                  <div class="mt-3 grid gap-2.5 sm:grid-cols-2">
                    <UFormField :label="t('workflows.fields.approverRole')">
                      <USelect
                        v-model="step.approver_type"
                        :items="approverOptions"
                        class="w-full"
                      />
                    </UFormField>
                    <UFormField :label="t('workflows.fields.stepLabel')">
                      <UInput
                        v-model="step.label"
                        :placeholder="t(`workflow.approverTypes.${step.approver_type}`)"
                        class="w-full"
                      />
                    </UFormField>
                    <UFormField
                      v-if="step.approver_type === 'SPECIFIC_EMPLOYEE'"
                      class="sm:col-span-2"
                      :label="t('workflows.fields.specificEmployee')"
                      required
                    >
                      <USelectMenu
                        v-model="step.specific_employee_id"
                        v-model:search-term="employeeSearch"
                        :items="employeeOptions"
                        value-key="id"
                        label-key="label"
                        :loading="loadingEmployees"
                        :placeholder="t('workflows.fields.selectEmployee')"
                        class="w-full"
                      />
                    </UFormField>
                  </div>
                </div>

                <div
                  v-if="idx < form.steps.length - 1"
                  class="flex items-center justify-center py-0.5"
                >
                  <UTooltip :text="t('workflows.insertStepHere')">
                    <UButton
                      size="xs"
                      color="neutral"
                      variant="ghost"
                      icon="i-lucide-plus-circle"
                      :disabled="form.steps.length >= 10"
                      :aria-label="t('workflows.insertStepHere')"
                      @click="insertStepAt(idx + 1)"
                    />
                  </UTooltip>
                </div>
              </div>
            </div>
          </div>

          <div class="flex flex-wrap justify-end gap-2 border-t border-[var(--people-border)] pt-4">
            <UButton
              v-if="editingFlowId"
              color="neutral"
              variant="soft"
              @click="resetBuilder"
            >
              {{ t('common.cancel') }}
            </UButton>
            <UButton
              icon="i-lucide-save"
              :loading="saving"
              :disabled="saving"
              @click="saveFlow"
            >
              {{ editingFlowId ? t('workflows.updateFlow') : t('workflows.saveFlow') }}
            </UButton>
          </div>
        </section>

        <div class="space-y-5">
          <section class="people-card space-y-4 p-5">
            <div>
              <h2 class="text-base font-semibold">
                {{ t('workflows.simulatorHeading') }}
              </h2>
              <p class="mt-0.5 text-xs text-muted">
                {{ t('workflows.simulatorSubtitle') }}
              </p>
            </div>
            <UFormField :label="t('workflows.fields.testEmployee')">
              <USelectMenu
                v-model="simulatorEmployeeId"
                v-model:search-term="employeeSearch"
                :items="employeeOptions"
                value-key="id"
                label-key="label"
                :loading="loadingEmployees"
                :placeholder="t('workflows.fields.selectEmployee')"
                class="w-full"
              />
            </UFormField>

            <div
              v-if="previewLoading"
              class="space-y-2"
            >
              <USkeleton class="h-12 rounded-xl" />
              <USkeleton class="h-12 rounded-xl" />
            </div>

            <div
              v-else-if="previewResult"
              class="space-y-2.5"
            >
              <div class="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-[var(--people-canvas)] px-3 py-2">
                <span class="text-xs font-semibold">{{ previewResult.flow_name }}</span>
                <UBadge
                  :label="previewResult.scope_type === 'BUILTIN_DEFAULT' ? 'Default' : t(`workflows.scopes.${previewResult.scope_type}`)"
                  color="primary"
                  variant="soft"
                  size="xs"
                />
              </div>
              <p
                v-if="previewResult.matched_rule_summary"
                class="text-xs text-muted"
              >
                <span class="font-semibold">{{ t('workflows.matchedRuleLabel') }}:</span>
                {{ previewResult.matched_rule_summary }}
              </p>
              <ol class="space-y-2">
                <li
                  v-for="pstep in previewResult.steps"
                  :key="pstep.step_order"
                  class="flex items-start justify-between gap-2 rounded-xl border border-[var(--people-border)] px-3 py-2 text-xs"
                >
                  <div>
                    <p class="font-semibold">
                      {{ pstep.step_order }}. {{ pstep.label || t(`workflow.approverTypes.${pstep.approver_type}`) }}
                    </p>
                    <p class="mt-0.5 text-muted">
                      <template v-if="pstep.resolved_employee_name">
                        {{ pstep.resolved_employee_name }}<span v-if="pstep.resolved_employee_code"> ({{ pstep.resolved_employee_code }})</span>
                      </template>
                      <template v-else-if="pstep.reason">
                        {{ pstep.reason }}
                      </template>
                    </p>
                  </div>
                  <StatusBadge :status="pstep.status" />
                </li>
              </ol>
            </div>
          </section>

          <section class="people-card space-y-4 p-5">
            <div class="flex items-center justify-between gap-2">
              <div>
                <h2 class="text-base font-semibold">
                  {{ t('workflows.templatesHeading') }}
                </h2>
                <p class="mt-0.5 text-xs text-muted">
                  {{ t('workflows.activeFlowsSubtitle') }}
                </p>
              </div>
            </div>

            <div
              v-if="pendingFlows && !flows"
              class="space-y-2"
            >
              <USkeleton class="h-16 rounded-xl" />
              <USkeleton class="h-16 rounded-xl" />
            </div>

            <UAlert
              v-else-if="flowsError"
              color="error"
              variant="soft"
              icon="i-lucide-circle-alert"
              :title="t('workflows.loadError')"
            />

            <UAlert
              v-else-if="flowsForWorkflow.length === 0"
              color="info"
              variant="soft"
              icon="i-lucide-info"
              :title="t('workflows.noFlowsTitle')"
              :description="t('workflows.noFlowsDescription')"
            />

            <div
              v-else
              class="space-y-2.5"
            >
              <article
                v-for="flow in flowsForWorkflow"
                :key="flow.id"
                class="rounded-xl border border-[var(--people-border)] bg-[var(--people-canvas)] p-3.5"
              >
                <div class="flex items-start justify-between gap-2">
                  <div>
                    <div class="flex flex-wrap items-center gap-2">
                      <h3 class="text-sm font-semibold">
                        {{ flow.name }}
                      </h3>
                      <UBadge
                        :label="t('workflows.ruleCount', { count: flow.assignments_count || 0 })"
                        color="primary"
                        variant="soft"
                        size="xs"
                      />
                    </div>
                    <p
                      v-if="flow.description"
                      class="mt-1 text-xs text-muted"
                    >
                      {{ flow.description }}
                    </p>
                  </div>
                  <UDropdownMenu
                    :items="templateMenu(flow)"
                    :content="{ align: 'end' }"
                  >
                    <UTooltip :text="t('workflow.actions.moreOptions')">
                      <UButton
                        icon="i-lucide-ellipsis-vertical"
                        color="neutral"
                        variant="ghost"
                        size="xs"
                        :aria-label="t('workflow.actions.moreOptions')"
                      />
                    </UTooltip>
                  </UDropdownMenu>
                </div>
                <div class="mt-2.5 flex flex-wrap items-center gap-1.5">
                  <template
                    v-for="(step, sIdx) in flow.steps"
                    :key="step.id || sIdx"
                  >
                    <span class="rounded-md border border-[var(--people-border)] bg-[var(--people-surface)] px-2 py-0.5 text-xs">
                      {{ sIdx + 1 }}. {{ step.label || t(`workflow.approverTypes.${step.approver_type}`) }}
                    </span>
                    <UIcon
                      v-if="sIdx < flow.steps.length - 1"
                      name="i-lucide-chevron-right"
                      class="size-3.5 text-muted"
                    />
                  </template>
                </div>
              </article>
            </div>
          </section>
        </div>
      </div>
    </template>

    <!-- Guided Multi-Department + Role Assignment Modal -->
    <UModal
      v-model:open="assignModalOpen"
      :title="t('workflows.assignHeading')"
      :description="t('workflows.assignSubtitle')"
    >
      <template #body>
        <div class="space-y-4">
          <UAlert
            v-if="flowsForWorkflow.length === 0"
            color="warning"
            variant="soft"
            icon="i-lucide-info"
            :title="t('workflows.noFlowsTitle')"
            :description="t('workflows.noFlowsDescription')"
          >
            <template #actions>
              <UButton
                size="xs"
                @click="assignModalOpen = false; studioTab = 'builder'"
              >
                {{ t('workflows.createHeading') }}
              </UButton>
            </template>
          </UAlert>

          <UFormField
            :label="t('workflows.fields.flowTemplate')"
            required
          >
            <USelect
              v-model="assignForm.flow_id"
              :items="templateSelectOptions"
              :placeholder="t('workflows.fields.selectTemplate')"
              class="w-full"
            />
          </UFormField>

          <div class="grid gap-3 sm:grid-cols-2">
            <UFormField :label="t('workflows.fields.scope')">
              <USelect
                v-model="assignForm.scope_type"
                :items="scopeOptions"
                class="w-full"
                @update:model-value="assignForm.scope_ids = []"
              />
            </UFormField>
            <UFormField :label="t('workflows.fields.requesterRole')">
              <USelect
                v-model="assignForm.requester_role"
                :items="roleOptions"
                class="w-full"
              />
            </UFormField>
          </div>

          <UFormField
            v-if="assignForm.scope_type === 'UNIT'"
            :label="t('workflows.fields.units')"
            required
          >
            <USelectMenu
              v-model="assignForm.scope_ids"
              :items="unitMenuOptions"
              value-key="id"
              label-key="label"
              multiple
              :placeholder="t('workflows.fields.selectUnits')"
              class="w-full"
            />
          </UFormField>

          <template v-if="assignForm.scope_type === 'DEPARTMENT'">
            <UFormField :label="t('workflows.fields.unit')">
              <RemoteSelect
                v-model="assignForm.unit_filter"
                endpoint="org/units"
                :label="t('workflows.fields.allUnits')"
                clearable
              />
            </UFormField>
            <UFormField
              :label="t('workflows.fields.departments')"
              required
            >
              <USelectMenu
                v-model="assignForm.scope_ids"
                :items="departmentMenuOptions"
                value-key="id"
                label-key="label"
                multiple
                :placeholder="t('workflows.fields.selectDepartments')"
                class="w-full"
              />
            </UFormField>
          </template>
        </div>
      </template>
      <template #footer>
        <div class="flex justify-end gap-2">
          <UButton
            color="neutral"
            variant="ghost"
            @click="assignModalOpen = false"
          >
            {{ t('common.cancel') }}
          </UButton>
          <UButton
            icon="i-lucide-check"
            :loading="assigning"
            :disabled="assigning || flowsForWorkflow.length === 0"
            @click="submitAssignment"
          >
            {{ t('workflows.applyAssignment') }}
          </UButton>
        </div>
      </template>
    </UModal>
  </div>
</template>
