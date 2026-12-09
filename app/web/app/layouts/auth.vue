<script setup lang="ts">
useHead({ titleTemplate: '%s' })
const route = useRoute()
const technical = computed(() => route.path === '/admin/login')
const recovery = computed(() => route.path === '/forgot-password')
const year = useState('auth-copyright-year', () => new Date().getFullYear())
</script>

<template>
  <div
    class="auth-shell"
    :class="{ 'auth-shell--technical': technical }"
  >
    <header class="auth-header">
      <AuthBrand />
      <div class="auth-header-actions">
        <ClientOnly>
          <UColorModeButton class="auth-theme-toggle" />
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
        aria-label="About HR365°"
      >
        <div class="auth-story-copy">
          <h2>A little more clarity. Every workday.</h2>
        </div>
        <AuthWorkdayArt :technical="technical" />
        <div class="auth-story-bottom">
          <span>Made for the everyday</span>
          <span class="hr365-wordmark text-sm">
            <span class="hr365-wordmark-hr">HR</span><span class="hr365-wordmark-num">365</span><span class="hr365-wordmark-deg">°</span>
          </span>
        </div>
      </section>
      <section
        class="auth-form-region"
        :aria-label="technical ? 'Technical sign-in' : recovery ? 'Account recovery' : 'Workforce sign-in'"
      >
        <div class="auth-form-content">
          <p
            v-if="!technical"
            class="auth-mobile-kicker"
          >
            A little more clarity. Every workday.
          </p>
          <slot />
          <ClientOnly>
            <PwaUpdatePrompt inline-on-mobile />
          </ClientOnly>
        </div>
      </section>
    </main>
    <footer class="auth-footer">
      <span>© {{ year }} <a
        href="https://datlabs.in"
        target="_blank"
        rel="noopener noreferrer"
        class="underline-offset-4 hover:underline"
      >Datlabs</a>. All rights reserved.</span>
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
