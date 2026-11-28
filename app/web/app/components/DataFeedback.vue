<script setup lang="ts">
defineProps<{ pending?: boolean, error?: unknown, hasData?: boolean }>()
const { t } = useI18n()
</script>

<template>
  <p
    v-if="pending || (error && hasData)"
    class="people-data-feedback"
    role="status"
    aria-live="polite"
  >
    {{ pending ? hasData ? t('common.updatingResults') : t('common.loadingResults') : t('common.staleResults') }}
  </p>
</template>
