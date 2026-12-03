<script setup lang="ts">
import type { FlowScopeType, RequesterRole } from '#shared/types/approval-flow'

const open = defineModel<boolean>('open', { default: false })
const assignForm = defineModel<{
  flow_id: number | undefined
  scope_type: FlowScopeType
  unit_filter: number
  scope_ids: number[]
  requester_role: RequesterRole
}>('assignForm', { required: true })

const props = defineProps<{
  flowsCount: number
  templateSelectOptions: { label: string, value: number }[]
  scopeOptions: { label: string, value: FlowScopeType }[]
  roleOptions: { label: string, value: RequesterRole }[]
  unitMenuOptions: { id: number, label: string }[]
  departmentMenuOptions: { id: number, label: string }[]
  assigning: boolean
}>()

const emit = defineEmits<{
  openBuilder: []
  submit: []
}>()

const { t } = useI18n()
</script>

<template>
  <UModal
    v-model:open="open"
    class="people-form-modal"
    :title="t('workflows.assignHeading')"
    :description="t('workflows.assignSubtitle')"
  >
    <template #body>
      <div class="space-y-4">
        <UAlert
          v-if="props.flowsCount === 0"
          color="warning"
          variant="soft"
          icon="i-lucide-info"
          :title="t('workflows.noFlowsTitle')"
          :description="t('workflows.noFlowsDescription')"
        >
          <template #actions>
            <UButton
              size="xs"
              @click="open = false; emit('openBuilder')"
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
            :items="props.templateSelectOptions"
            :placeholder="t('workflows.fields.selectTemplate')"
            class="w-full"
          />
        </UFormField>

        <div class="grid gap-3 sm:grid-cols-2">
          <UFormField :label="t('workflows.fields.scope')">
            <USelect
              v-model="assignForm.scope_type"
              :items="props.scopeOptions"
              class="w-full"
              @update:model-value="assignForm.scope_ids = []"
            />
          </UFormField>
          <UFormField :label="t('workflows.fields.requesterRole')">
            <USelect
              v-model="assignForm.requester_role"
              :items="props.roleOptions"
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
            :items="props.unitMenuOptions"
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
              :items="props.departmentMenuOptions"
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
          @click="open = false"
        >
          {{ t('common.cancel') }}
        </UButton>
        <UButton
          icon="i-lucide-check"
          :loading="props.assigning"
          :disabled="props.assigning || props.flowsCount === 0"
          @click="emit('submit')"
        >
          {{ t('workflows.applyAssignment') }}
        </UButton>
      </div>
    </template>
  </UModal>
</template>
