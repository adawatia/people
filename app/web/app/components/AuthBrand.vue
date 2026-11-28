<script setup lang="ts">
const { t } = useI18n()
const route = useRoute()
const isTechnical = computed(() => route.path.startsWith('/admin'))
const brandLink = computed(() => (isTechnical.value ? '/admin/login' : '/login'))
const brandLabel = computed(() => (isTechnical.value ? t('auth.brandTechnical') : t('auth.brandSignIn')))
</script>

<template>
  <NuxtLink
    :to="brandLink"
    class="auth-brand"
    :aria-label="brandLabel"
  >
    <EmploiLogo :size="38" />
  </NuxtLink>
</template>
