<script setup lang="ts">
const { t, locale, setLocale } = useI18n()
</script>

<template>
  <section class="people-card workforce-panel space-y-4 p-5 sm:p-6">
    <div>
      <h2 class="text-base font-semibold">
        {{ t('settings.language.title') }}
      </h2>
      <p class="mt-1 text-sm text-muted">
        {{ t('settings.language.description') }}
      </p>
    </div>
    <div class="flex flex-wrap gap-2">
      <UButton
        v-for="item in [{ code: 'en', label: 'English' }, { code: 'hi', label: 'हिन्दी' }]"
        :key="item.code"
        :variant="locale === item.code ? 'soft' : 'outline'"
        :color="locale === item.code ? 'primary' : 'neutral'"
        size="sm"
        @click="setLocale(item.code as 'en' | 'hi')"
      >
        {{ item.label }}
      </UButton>
    </div>
  </section>
</template>
