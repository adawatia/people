<script setup lang="ts">
const props = defineProps<{ status?: string | null }>()
const { t } = useI18n()

const config = computed(() => {
  const values: Record<string, { label: string, icon: string, class: string }> = {
    PRESENT: { label: t('status.PRESENT'), icon: 'i-lucide-circle-check', class: 'bg-[var(--people-mint)] text-emerald-800 dark:text-emerald-200' },
    ABSENT: { label: t('status.ABSENT'), icon: 'i-lucide-circle-x', class: 'bg-rose-100 text-rose-800 dark:bg-rose-950/60 dark:text-rose-200' },
    HALF_DAY: { label: t('status.HALF_DAY'), icon: 'i-lucide-circle-dot-dashed', class: 'bg-[var(--people-peach)] text-amber-800 dark:text-amber-200' },
    ON_LEAVE: { label: t('status.ON_LEAVE'), icon: 'i-lucide-calendar-heart', class: 'bg-[var(--people-forest)] text-[var(--people-forest-ink)]' },
    HOLIDAY: { label: t('status.HOLIDAY'), icon: 'i-lucide-party-popper', class: 'bg-sky-100 text-sky-800 dark:bg-sky-950/60 dark:text-sky-200' },
    WEEKLY_OFF: { label: t('status.WEEKLY_OFF'), icon: 'i-lucide-coffee', class: 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200' },
    MISSED_PUNCH: { label: t('status.MISSED_PUNCH'), icon: 'i-lucide-triangle-alert', class: 'bg-amber-100 text-amber-900 dark:bg-amber-950/60 dark:text-amber-200' },
    WORK_FROM_HOME: { label: t('status.WORK_FROM_HOME'), icon: 'i-lucide-house-wifi', class: 'bg-cyan-100 text-cyan-800 dark:bg-cyan-950/60 dark:text-cyan-200' }
  }
  const normalized = props.status ? props.status.toUpperCase() : ''
  return values[normalized] || { label: normalized ? normalized.replaceAll('_', ' ') : '—', icon: 'i-lucide-circle', class: 'bg-muted/10 text-muted' }
})
</script>

<template>
  <span
    class="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold"
    :class="config.class"
  >
    <UIcon
      :name="config.icon"
      class="size-3.5"
    />
    {{ config.label }}
  </span>
</template>
