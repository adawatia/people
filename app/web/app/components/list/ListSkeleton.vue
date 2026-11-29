<script setup lang="ts">
withDefaults(defineProps<{
  variant?: 'cards' | 'table' | 'rows'
  count?: number
}>(), {
  variant: 'rows',
  count: 4
})
</script>

<template>
  <div
    v-if="variant === 'cards'"
    class="mt-6 grid gap-4 xl:grid-cols-2"
    aria-hidden="true"
  >
    <div
      v-for="index in count"
      :key="index"
      class="people-card p-5 sm:p-6"
    >
      <div class="flex items-start justify-between gap-3">
        <div class="flex items-center gap-3">
          <USkeleton class="size-10 shrink-0 rounded-full" />
          <div class="space-y-2">
            <USkeleton class="h-4 w-32" />
            <USkeleton class="h-3 w-20" />
          </div>
        </div>
        <USkeleton class="h-6 w-20 rounded-full" />
      </div>
      <USkeleton class="mt-4 h-20 w-full rounded-xl" />
      <div class="mt-4 space-y-2">
        <USkeleton class="h-3 w-28" />
        <USkeleton class="h-4 w-3/4" />
      </div>
      <div class="mt-5 flex justify-end gap-2">
        <USkeleton class="h-9 w-20 rounded-lg" />
        <USkeleton class="h-9 w-28 rounded-lg" />
      </div>
    </div>
  </div>

  <div
    v-else-if="variant === 'table'"
    aria-hidden="true"
  >
    <div class="hidden divide-y divide-[var(--people-border)] md:block">
      <div
        v-for="index in count"
        :key="index"
        class="flex items-center justify-between gap-4 px-5 py-4"
      >
        <div class="flex min-w-0 flex-1 items-center gap-3">
          <USkeleton class="size-9 shrink-0 rounded-full" />
          <div class="min-w-0 flex-1 space-y-2">
            <USkeleton class="h-4 w-44 max-w-full" />
            <USkeleton class="h-3 w-28" />
          </div>
        </div>
        <USkeleton class="h-4 w-24" />
        <USkeleton class="h-4 w-28" />
        <USkeleton class="h-6 w-20 rounded-full" />
      </div>
    </div>
    <div class="divide-y divide-[var(--people-border)] md:hidden">
      <div
        v-for="index in count"
        :key="index"
        class="flex items-start gap-3 p-4"
      >
        <USkeleton class="size-10 shrink-0 rounded-full" />
        <div class="min-w-0 flex-1 space-y-2">
          <div class="flex items-center justify-between gap-2">
            <USkeleton class="h-4 w-32" />
            <USkeleton class="h-5 w-16 rounded-full" />
          </div>
          <USkeleton class="h-3 w-24" />
          <USkeleton class="h-3 w-40" />
        </div>
      </div>
    </div>
  </div>

  <div
    v-else
    class="divide-y divide-[var(--people-border)]"
    aria-hidden="true"
  >
    <div
      v-for="index in count"
      :key="index"
      class="flex items-center justify-between gap-4 p-4 sm:px-5"
    >
      <div class="min-w-0 flex-1 space-y-2">
        <USkeleton class="h-4 w-48 max-w-full" />
        <USkeleton class="h-3 w-32" />
      </div>
      <USkeleton class="h-6 w-20 shrink-0 rounded-full" />
    </div>
  </div>
</template>
