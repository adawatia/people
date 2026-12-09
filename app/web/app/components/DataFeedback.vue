<script setup lang="ts">
defineProps<{ pending?: boolean, error?: unknown, hasData?: boolean }>()
const { t } = useI18n()
</script>

<template>
  <div
    role="status"
    aria-live="polite"
  >
    <div
      class="h-0.5 w-full overflow-hidden rounded-full bg-primary/15 transition-opacity duration-200"
      :class="pending && hasData ? 'opacity-100' : 'opacity-0 pointer-events-none'"
      aria-hidden="true"
    >
      <div
        v-if="pending && hasData"
        class="people-progress-bar h-full w-2/5 rounded-full bg-primary"
      />
    </div>
    <span
      v-if="pending"
      class="sr-only"
    >
      {{ hasData ? t('common.updatingResults') : t('common.loadingResults') }}
    </span>
    <p
      v-if="error && hasData"
      class="people-data-feedback"
    >
      {{ t('common.staleResults') }}
    </p>
  </div>
</template>
