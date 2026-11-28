<script setup lang="ts">
useHead({ titleTemplate: '%s' })
const { t, locale, setLocale } = useI18n()
const route = useRoute()
const technical = computed(() => route.path === '/admin/login')
const recovery = computed(() => route.path === '/forgot-password')
const year = useState('auth-copyright-year', () => new Date().getFullYear())
const languageMenuItems = computed(() => [[
  { label: 'English', icon: locale.value === 'en' ? 'i-lucide-check' : undefined, onSelect: () => setLocale('en') },
  { label: 'हिन्दी (Hindi)', icon: locale.value === 'hi' ? 'i-lucide-check' : undefined, onSelect: () => setLocale('hi') }
]])
</script>

<template>
  <div
    class="auth-shell"
    :class="{ 'auth-shell--technical': technical }"
  >
    <header class="auth-header">
      <AuthBrand />
      <div class="auth-header-actions">
        <UDropdownMenu
          :items="languageMenuItems"
          :content="{ align: 'end' }"
        >
          <UTooltip :text="t('shell.switchLanguage')">
            <UButton
              icon="i-lucide-languages"
              color="neutral"
              variant="ghost"
              class="auth-theme-toggle"
              :aria-label="t('shell.switchLanguage')"
            />
          </UTooltip>
        </UDropdownMenu>
        <ClientOnly>
          <UTooltip :text="t('shell.toggleColorMode')">
            <UColorModeButton class="auth-theme-toggle" />
          </UTooltip>
          <template #fallback>
            <span
              class="auth-theme-toggle"
              aria-hidden="true"
            />
          </template>
        </ClientOnly>
      </div>
    </header>
    <main class="auth-main">
      <section
        v-if="!technical"
        class="auth-story"
        :aria-label="t('auth.storyAria')"
      >
        <div class="auth-story-copy">
          <h2>{{ t('auth.storyHeadline') }}</h2>
        </div>
        <AuthWorkdayArt :technical="technical" />
        <div class="auth-story-bottom">
          <span>{{ t('auth.storyFooterTag') }}</span>
          <span class="hr365-wordmark text-sm">
            <span class="hr365-wordmark-hr">HR</span><span class="hr365-wordmark-num">365</span><span class="hr365-wordmark-deg">°</span>
          </span>
        </div>
      </section>
      <section
        class="auth-form-region"
        :aria-label="technical ? t('auth.techRegionAria') : recovery ? t('auth.recoveryRegionAria') : t('auth.workforceRegionAria')"
      >
        <div class="auth-form-content">
          <slot />
        </div>
      </section>
    </main>
    <footer class="auth-footer">
      <span>© {{ year }} <a
        href="https://datlabs.in"
        target="_blank"
        rel="noopener noreferrer"
        class="underline-offset-4 hover:underline"
      >Datlabs</a>. {{ t('auth.allRightsReserved') }}</span>
      <a
        href="https://datlabs.in"
        target="_blank"
        rel="noopener noreferrer"
        aria-label="Datlabs website (datlabs.in)"
        class="auth-footer-maker"
      >
        <img
          src="/brand/lockup-light.svg"
          alt="Datlabs"
          class="auth-datlabs-light h-6 w-auto"
          width="90"
          height="24"
        >
        <img
          src="/brand/lockup-dark.svg"
          alt="Datlabs"
          class="auth-datlabs-dark h-6 w-auto"
          width="90"
          height="24"
        >
      </a>
    </footer>
  </div>
</template>
