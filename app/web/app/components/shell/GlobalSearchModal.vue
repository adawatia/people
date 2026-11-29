<script setup lang="ts">
export interface ShellSearchItem {
  label: string
  icon: string
  to: string
}

const open = defineModel<boolean>('open', { default: false })
const query = defineModel<string>('query', { default: '' })

defineProps<{
  workspaceLabel: string
  results: ShellSearchItem[]
}>()

const emit = defineEmits<{
  select: [item: ShellSearchItem]
}>()

const { t } = useI18n()
</script>

<template>
  <UModal
    v-model:open="open"
    :title="t('shell.searchTitle')"
    :description="t('shell.searchDescription')"
  >
    <template #body>
      <section class="platform-search">
        <UInput
          v-model="query"
          icon="i-lucide-search"
          :placeholder="t('shell.searchPages')"
          autocomplete="off"
          autofocus
          size="lg"
          class="w-full"
          @keydown.enter="results[0] && emit('select', results[0])"
        />
        <p class="mt-3 text-xs text-muted">
          {{ t('shell.searchingWorkspace', { workspace: workspaceLabel }) }}
        </p>
        <div
          v-if="results.length"
          class="mt-4 grid max-h-80 gap-1 overflow-y-auto"
        >
          <button
            v-for="item in results"
            :key="item.to"
            type="button"
            class="flex min-h-12 w-full items-center gap-3 rounded-xl px-3 text-left text-sm font-medium transition-colors hover:bg-muted/10 focus-visible:outline-2 focus-visible:outline-offset-0 focus-visible:outline-primary"
            @click="emit('select', item)"
          >
            <UIcon
              :name="item.icon"
              class="size-5 shrink-0 text-muted"
            />
            <span class="min-w-0 flex-1 truncate">{{ item.label }}</span>
            <UIcon
              name="i-lucide-arrow-right"
              class="size-4 text-muted"
            />
          </button>
        </div>
        <div
          v-else
          class="mt-4 rounded-xl border border-dashed border-[var(--people-border)] px-4 py-8 text-center"
          role="status"
        >
          <p class="font-semibold">
            {{ t('shell.noMatchingPages') }}
          </p>
          <p class="mt-1 text-sm text-muted">
            {{ t('shell.tryAnotherPage') }}
          </p>
        </div>
      </section>
    </template>
  </UModal>
</template>
