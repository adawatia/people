<script setup lang="ts">
import type { ApprovalFlowAssignment, FlowScopeType } from '#shared/types/approval-flow'

const props = defineProps<{
  rules: ApprovalFlowAssignment[]
  pending: boolean
  hasAssignments: boolean
  error: unknown
  ruleMenu: (rule: ApprovalFlowAssignment) => { label: string, icon: string, color?: 'error', onSelect: () => void }[][]
  scopeBadgeColor: (scope: FlowScopeType) => 'primary' | 'info' | 'warning' | 'neutral'
}>()

const emit = defineEmits<{
  openBuilder: []
  openAssign: []
}>()

const { t } = useI18n()
</script>

<template>
  <div class="space-y-4">
    <UAlert
      color="info"
      variant="soft"
      icon="i-lucide-refresh-cw"
      :title="t('workflows.erpBannerTitle')"
      :description="t('workflows.erpBannerDescription')"
    />

    <section class="people-card workforce-panel space-y-4 p-5">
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
          @click="emit('openBuilder')"
        >
          {{ t('workflows.tabs.builder') }}
        </UButton>
      </div>

      <div
        v-if="props.pending && !props.hasAssignments"
        class="space-y-2.5"
      >
        <USkeleton
          v-for="n in 3"
          :key="n"
          class="h-20 rounded-xl"
        />
      </div>

      <UAlert
        v-else-if="props.error"
        color="error"
        variant="soft"
        icon="i-lucide-circle-alert"
        :title="t('workflows.loadError')"
      />

      <div
        v-else-if="props.rules.length === 0"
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
            @click="emit('openAssign')"
          >
            {{ t('workflows.assignFlow') }}
          </UButton>
          <UButton
            size="sm"
            color="neutral"
            variant="outline"
            icon="i-lucide-plus"
            @click="emit('openBuilder')"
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
          v-for="rule in props.rules"
          :key="rule.id"
          class="flex flex-col justify-between gap-3 rounded-xl border border-[var(--people-border)] bg-[var(--people-canvas)] p-4 transition hover:border-primary/40 mobile-record"
        >
          <div class="mobile-record-heading flex items-start justify-between gap-3">
            <div class="space-y-1.5">
              <div class="flex flex-wrap items-center gap-1.5">
                <UBadge
                  :label="rule.scope_name || t(`workflows.scopes.${rule.scope_type}`)"
                  :color="props.scopeBadgeColor(rule.scope_type)"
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
              :items="props.ruleMenu(rule)"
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
</template>
