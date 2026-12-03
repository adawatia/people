<script setup lang="ts">
const { t } = useI18n()
const workspace = useWorkspace()

useSeoMeta({ title: () => t('help.title') })

const faqSearch = ref('')

const guides = computed(() => [
  {
    key: 'attendance',
    title: t('help.guides.attendance.title'),
    description: t('help.guides.attendance.description'),
    icon: 'i-lucide-calendar-check-2',
    to: '/attendance'
  },
  {
    key: 'leave',
    title: t('help.guides.leave.title'),
    description: t('help.guides.leave.description'),
    icon: 'i-lucide-calendar-days',
    to: '/leaves'
  },
  {
    key: 'approvals',
    title: t('help.guides.approvals.title'),
    description: t('help.guides.approvals.description'),
    icon: 'i-lucide-clipboard-check',
    to: '/approvals'
  },
  {
    key: 'security',
    title: t('help.guides.security.title'),
    description: t('help.guides.security.description'),
    icon: 'i-lucide-shield-check',
    to: '/settings'
  }
])

const faqs = computed(() => [
  { label: t('help.faqs.q1.q'), content: t('help.faqs.q1.a') },
  { label: t('help.faqs.q2.q'), content: t('help.faqs.q2.a') },
  { label: t('help.faqs.q3.q'), content: t('help.faqs.q3.a') },
  { label: t('help.faqs.q4.q'), content: t('help.faqs.q4.a') },
  { label: t('help.faqs.q5.q'), content: t('help.faqs.q5.a') }
])

const filteredFaqs = computed(() => {
  const query = faqSearch.value.trim().toLocaleLowerCase()
  if (!query) return faqs.value
  return faqs.value.filter(item =>
    item.label.toLocaleLowerCase().includes(query) || item.content.toLocaleLowerCase().includes(query)
  )
})

const shortcuts = computed(() => [
  { keys: 'Ctrl / ⌘ + K', description: t('help.shortcuts.search') },
  { keys: 'Enter', description: t('help.shortcuts.openFirst') },
  { keys: 'Esc', description: t('help.shortcuts.closeModal') }
])
</script>

<template>
  <div class="people-page space-y-6">
    <div class="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
      <div>
        <h1 class="text-2xl font-semibold tracking-tight sm:text-3xl">
          {{ t('help.title') }}
        </h1>
        <p class="mt-1.5 max-w-2xl text-sm text-muted">
          {{ t('help.subtitle') }}
        </p>
      </div>
      <UInput
        v-model="faqSearch"
        icon="i-lucide-search"
        :placeholder="t('help.searchPlaceholder')"
        class="w-full sm:w-72"
      />
    </div>

    <section class="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      <NuxtLink
        v-for="guide in guides"
        :key="guide.key"
        :to="workspace.link(guide.to)"
        class="people-card workforce-panel flex flex-col justify-between gap-3 p-4 transition-colors hover:border-primary/50"
      >
        <div class="flex items-start gap-3">
          <span class="people-icon people-icon--forest size-9 shrink-0">
            <UIcon
              :name="guide.icon"
              class="size-4"
            />
          </span>
          <div class="min-w-0">
            <h2 class="text-sm font-semibold">
              {{ guide.title }}
            </h2>
            <p class="mt-1 text-xs leading-5 text-muted">
              {{ guide.description }}
            </p>
          </div>
        </div>
        <span class="inline-flex items-center gap-1 text-xs font-semibold text-primary">
          {{ t('help.openPage') }}
          <UIcon
            name="i-lucide-arrow-right"
            class="size-3.5"
          />
        </span>
      </NuxtLink>
    </section>

    <div class="grid gap-6 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
      <section class="people-card workforce-panel p-5">
        <h2 class="text-base font-semibold">
          {{ t('help.faqHeading') }}
        </h2>
        <p class="mt-1 text-xs text-muted">
          {{ t('help.faqSubtitle') }}
        </p>
        <UAccordion
          v-if="filteredFaqs.length"
          class="mt-4"
          :items="filteredFaqs"
        />
        <p
          v-else
          class="mt-6 text-sm text-muted"
        >
          {{ t('help.noFaqResults') }}
        </p>
      </section>

      <div class="space-y-5">
        <section class="people-card workforce-panel p-5">
          <h2 class="text-base font-semibold">
            {{ t('help.shortcutsHeading') }}
          </h2>
          <dl class="mt-4 space-y-3">
            <div
              v-for="shortcut in shortcuts"
              :key="shortcut.keys"
              class="flex items-center justify-between gap-3 text-sm"
            >
              <dt class="text-muted">
                {{ shortcut.description }}
              </dt>
              <dd class="shrink-0 rounded border border-[var(--people-border)] bg-[var(--people-canvas)] px-2 py-0.5 font-mono text-xs font-semibold">
                {{ shortcut.keys }}
              </dd>
            </div>
          </dl>
        </section>

        <section class="people-card workforce-panel p-5">
          <div class="flex items-start gap-3">
            <span class="people-icon people-icon--blue size-9 shrink-0">
              <UIcon
                name="i-lucide-headset"
                class="size-4"
              />
            </span>
            <div>
              <h2 class="text-base font-semibold">
                {{ t('help.supportHeading') }}
              </h2>
              <p class="mt-1 text-xs leading-5 text-muted">
                {{ t('help.supportBody') }}
              </p>
              <a
                href="https://datlabs.in"
                target="_blank"
                rel="noopener noreferrer"
                class="mt-2.5 inline-flex items-center gap-1 text-xs font-semibold text-primary underline-offset-4 hover:underline"
              >
                datlabs.in
                <UIcon
                  name="i-lucide-external-link"
                  class="size-3"
                />
              </a>
            </div>
          </div>
        </section>
      </div>
    </div>
  </div>
</template>
