<script setup lang="ts">
import type { ApprovalFlow } from '#shared/types/approval-flow'

const props = defineProps<{
  flows: ApprovalFlow[]
  pending: boolean
  hasFlows: boolean
  error: unknown
  templateMenu: (flow: ApprovalFlow) => { label: string, icon: string, color?: 'error', onSelect: () => void }[][]
}>()

const { t } = useI18n()
</script>

<template>
  <section class="people-card workforce-panel space-y-4 p-5">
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
      v-if="props.pending && !props.hasFlows"
      class="space-y-2"
    >
      <USkeleton class="h-16 rounded-xl" />
      <USkeleton class="h-16 rounded-xl" />
    </div>

    <UAlert
      v-else-if="props.error"
      color="error"
      variant="soft"
      icon="i-lucide-circle-alert"
      :title="t('workflows.loadError')"
    />

    <UAlert
      v-else-if="props.flows.length === 0"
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
        v-for="flow in props.flows"
        :key="flow.id"
        class="rounded-xl border border-[var(--people-border)] bg-[var(--people-canvas)] p-3.5 mobile-record"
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
            :items="props.templateMenu(flow)"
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
</template>
