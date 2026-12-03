<script setup lang="ts">
import type { ApprovalFlowPreviewResponse } from '#shared/types/approval-flow'

const employeeId = defineModel<number | undefined>('employeeId', { default: undefined })
const searchTerm = defineModel<string>('searchTerm', { default: '' })

defineProps<{
  employeeOptions: { id: number, label: string }[]
  loadingEmployees: boolean
  previewLoading: boolean
  previewError: string
  previewResult: ApprovalFlowPreviewResponse | null
}>()

const { t } = useI18n()
</script>

<template>
  <section class="people-card workforce-panel space-y-4 p-5">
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
        v-model="employeeId"
        v-model:search-term="searchTerm"
        :items="employeeOptions"
        value-key="id"
        label-key="label"
        :loading="loadingEmployees"
        :placeholder="t('workflows.fields.selectEmployee')"
        class="w-full"
      />
    </UFormField>

    <UAlert
      v-if="previewError"
      color="error"
      variant="soft"
      icon="i-lucide-alert-circle"
      :title="previewError"
    />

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
</template>
