<script setup lang="ts">
import { en, hi } from '@nuxt/ui/locale'

const { locale } = useI18n()
const route = useRoute()
const nuxtUiLocale = computed(() => locale.value === 'hi' ? hi : en)

useHead({
  htmlAttrs: {
    lang: () => locale.value || 'en'
  },
  meta: [
    { name: 'viewport', content: 'width=device-width, initial-scale=1, viewport-fit=cover, interactive-widget=resizes-content' },
    { name: 'theme-color', content: '#1d613a' }
  ],
  link: [
    { rel: 'icon', href: '/favicon.ico', sizes: '48x48' },
    { rel: 'icon', href: '/favicon.svg', type: 'image/svg+xml' },
    { rel: 'apple-touch-icon', href: '/apple-touch-icon.png' }
  ]
})

useSeoMeta({
  titleTemplate: title => title ? `${title} · HR365°` : 'HR365° · HRMS',
  description: 'HR365° is the calm, modern workspace for attendance, leave and employee operations.',
  ogTitle: 'HR365° — HR made calm',
  ogDescription: 'HR365° is the calm, modern workspace for attendance, leave and employee operations.',
  ogImage: '/og-image.png',
  twitterCard: 'summary_large_image',
  twitterImage: '/og-image.png'
})
</script>

<template>
  <UApp :locale="nuxtUiLocale">
    <NuxtPwaManifest />
    <NuxtLoadingIndicator />
    <NuxtLayout>
      <NuxtPage />
    </NuxtLayout>
    <ClientOnly>
      <PwaUpdatePrompt v-if="route.meta.layout !== 'auth'" />
    </ClientOnly>
  </UApp>
</template>
