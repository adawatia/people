<script setup lang="ts">
import type { AttendanceCorrection } from '#shared/types/attendance'

defineProps<{
  items: AttendanceCorrection[]
}>()
</script>

<template>
  <section class="mt-6">
    <h3 class="font-semibold">
      Correction requests
    </h3>
    <UEmpty
      v-if="!items.length"
      title="No correction requests"
    />
    <article
      v-for="item in items"
      :key="item.id"
      class="flex items-center justify-between gap-3 border-b border-default py-3 mobile-record"
    >
      <div class="min-w-0">
        <p class="text-sm font-medium">
          {{ item.reason }}
        </p>
      </div>
      <div class="flex shrink-0 items-center gap-2">
        <StatusBadge
          :status="item.status"
          :tooltip="item.rejection_reason || (item.requested_at ? `Requested: ${item.requested_at.slice(0, 10)}` : undefined)"
        />
      </div>
    </article>
  </section>
</template>
