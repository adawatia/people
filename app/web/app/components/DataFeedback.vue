<script setup lang="ts">
defineProps<{ pending?: boolean, error?: unknown, hasData?: boolean }>()
const { t } = useI18n()
</script>

<template>
  <div
    v-if="pending || (error && hasData)"
    role="status"
    aria-live="polite"
  >
    <div
      v-if="pending && hasData"
      class="mb-3 h-0.5 w-full overflow-hidden rounded-full bg-primary/15"
    >
      <div class="people-progress-bar h-full w-2/5 rounded-full bg-primary" />
    </div>
    <span
      v-if="pending"
      class="sr-only"
    >
      {{ hasData ? t('common.updatingResults') : t('common.loadingResults') }}
    </span>
    <p
      v-else-if="error && hasData"
      class="people-data-feedback"
    >
      {{ t('common.staleResults') }}
    </p>
  </div>
</template>
