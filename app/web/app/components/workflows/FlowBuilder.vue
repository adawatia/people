<script setup lang="ts">
import type {
  ApproverType,
  FlowScopeType,
  RequesterRole
} from '#shared/types/approval-flow'

export interface BuilderStep {
  uid: number
  approver_type: ApproverType
  specific_employee_id?: number
  label: string
}

export interface BuilderPreset {
  key: string
  label: string
  steps: { approver_type: ApproverType, label: string }[]
}

const form = defineModel<{
  name: string
  description: string
  scope_type: FlowScopeType
  unit_filter: number
  scope_id: number
  requester_role: RequesterRole
  template_only: boolean
  steps: BuilderStep[]
}>('form', { required: true })

const employeeSearch = defineModel<string>('employeeSearch', { default: '' })

const props = defineProps<{
  editingFlowId: number | null
  saving: boolean
  dragIndex: number | null
  presets: BuilderPreset[]
  scopeOptions: { label: string, value: FlowScopeType }[]
  roleOptions: { label: string, value: RequesterRole }[]
  approverOptions: { label: string, value: ApproverType }[]
  employeeOptions: { id: number, label: string }[]
  loadingEmployees: boolean
  stepMenuItems: (idx: number) => { label: string, icon: string, disabled?: boolean, color?: 'error', onSelect: () => void }[][]
}>()

const emit = defineEmits<{
  applyPreset: [preset: BuilderPreset]
  insertStep: [index: number]
  moveStep: [index: number, delta: number]
  dragStart: [index: number]
  dropStep: [index: number]
  reset: []
  save: []
}>()

const { t } = useI18n()
</script>

<template>
  <section class="people-card workforce-panel space-y-4 p-5">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h2 class="text-base font-semibold">
          {{ props.editingFlowId ? t('workflows.editHeading') : t('workflows.createHeading') }}
        </h2>
        <p class="mt-0.5 text-xs text-muted">
          {{ props.editingFlowId ? t('workflows.editTemplateHint') : t('workflows.builderHint') }}
        </p>
      </div>
      <div class="flex flex-wrap gap-1.5">
        <UTooltip
          v-for="preset in props.presets"
          :key="preset.key"
          :text="t('workflows.applyPresetTooltip')"
        >
          <UButton
            size="xs"
            color="neutral"
            variant="soft"
            icon="i-lucide-sparkles"
            @click="emit('applyPreset', preset)"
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
        v-if="!props.editingFlowId"
        class="flex cursor-pointer items-start gap-2.5 rounded-xl border border-[var(--people-border)] p-3 sm:col-span-2"
      >
        <UCheckbox v-model="form.template_only" />
        <span class="text-xs font-medium text-muted">
          {{ t('workflows.saveAsTemplateOnly') }}
        </span>
      </label>

      <template v-if="!props.editingFlowId && !form.template_only">
        <UFormField :label="t('workflows.fields.scope')">
          <USelect
            v-model="form.scope_type"
            :items="props.scopeOptions"
            class="w-full"
            @update:model-value="form.scope_id = 0"
          />
        </UFormField>
        <UFormField :label="t('workflows.fields.requesterRole')">
          <USelect
            v-model="form.requester_role"
            :items="props.roleOptions"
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
          @click="emit('insertStep', form.steps.length)"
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
          @dragstart="emit('dragStart', idx)"
          @dragover.prevent
          @drop="emit('dropStep', idx)"
        >
          <div
            class="rounded-xl border border-[var(--people-border)] bg-[var(--people-canvas)] p-3.5 transition"
            :class="props.dragIndex === idx ? 'border-primary opacity-75' : 'hover:border-primary/40'"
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
                    @click="emit('moveStep', idx, -1)"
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
                    @click="emit('moveStep', idx, 1)"
                  />
                </UTooltip>
                <UDropdownMenu
                  :items="props.stepMenuItems(idx)"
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
                  :items="props.approverOptions"
                  class="w-full"
                  @update:model-value="step.approver_type !== 'SPECIFIC_EMPLOYEE' && (step.specific_employee_id = undefined)"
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
                  :items="props.employeeOptions"
                  value-key="id"
                  label-key="label"
                  :loading="props.loadingEmployees"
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
                @click="emit('insertStep', idx + 1)"
              />
            </UTooltip>
          </div>
        </div>
      </div>
    </div>

    <div class="flex flex-wrap justify-end gap-2 border-t border-[var(--people-border)] pt-4">
      <UButton
        v-if="props.editingFlowId"
        color="neutral"
        variant="soft"
        @click="emit('reset')"
      >
        {{ t('common.cancel') }}
      </UButton>
      <UButton
        icon="i-lucide-save"
        :loading="props.saving"
        :disabled="props.saving"
        @click="emit('save')"
      >
        {{ props.editingFlowId ? t('workflows.updateFlow') : t('workflows.saveFlow') }}
      </UButton>
    </div>
  </section>
</template>
