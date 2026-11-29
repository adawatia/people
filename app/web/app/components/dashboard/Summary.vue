<script setup lang="ts">
export interface DashboardSummaryItem {
  label: string
  value: string | number
  icon: string
  note?: string
  tone?: 'forest' | 'mint' | 'blue' | 'yellow' | 'peach' | 'rose'
  to?: string
}

defineProps<{
  items: DashboardSummaryItem[]
  variant?: 'workforce' | 'executive' | 'technical' | 'compact' | 'paired'
  label?: string
  pending?: boolean
  unavailable?: boolean
}>()
const numberFormat = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 20 })
const displayValue = (value: number | string) => typeof value === 'number' ? numberFormat.format(value) : value
const toneClassMap: Record<NonNullable<DashboardSummaryItem['tone']>, string> = {
  forest: 'people-icon--forest',
  mint: 'people-icon--mint',
  blue: 'people-icon--blue',
  yellow: 'people-icon--yellow',
  peach: 'people-icon--peach',
  rose: 'people-icon--rose'
}
function toneClass(tone?: DashboardSummaryItem['tone']) {
  return toneClassMap[tone ?? 'forest']
}
</script>

<template>
  <dl
    class="dashboard-summary"
    :class="{
      'dashboard-summary--compact': variant === 'compact',
      'dashboard-summary--workforce': !variant || variant === 'workforce',
      'dashboard-summary--technical': variant === 'technical',
      'dashboard-summary--executive': variant === 'executive',
      'dashboard-summary--paired': variant === 'paired'
    }"
    :aria-label="label || 'Dashboard summary'"
    :aria-busy="pending"
  >
    <div
      v-for="item in items"
      :key="item.label"
      class="dashboard-summary-item"
      :class="{ 'dashboard-summary-item--link': Boolean(item.to) }"
    >
      <NuxtLink
        v-if="item.to"
        :to="item.to"
        class="dashboard-summary-link"
      >
        <div class="dashboard-summary-head">
          <dt>{{ item.label }}</dt>
          <span
            class="dashboard-summary-badge people-icon"
            :class="toneClass(item.tone)"
            aria-hidden="true"
          >
            <UIcon
              :name="item.icon"
              class="size-4"
            />
          </span>
        </div>
        <dd>
          <USkeleton
            v-if="pending && unavailable"
            class="h-8 w-16"
          />
          <template v-else>
            {{ unavailable ? '—' : displayValue(item.value) }}
          </template>
          <small
            v-if="item.note && !unavailable"
            class="dashboard-description"
          >{{ item.note }}</small>
        </dd>
      </NuxtLink>
      <template v-else>
        <div class="dashboard-summary-head">
          <dt>{{ item.label }}</dt>
          <span
            class="dashboard-summary-badge people-icon"
            :class="toneClass(item.tone)"
            aria-hidden="true"
          >
            <UIcon
              :name="item.icon"
              class="size-4"
            />
          </span>
        </div>
        <dd>
          <USkeleton
            v-if="pending && unavailable"
            class="h-8 w-16"
          />
          <template v-else>
            {{ unavailable ? '—' : displayValue(item.value) }}
          </template>
          <small
            v-if="item.note && !unavailable"
            class="dashboard-description"
          >{{ item.note }}</small>
        </dd>
      </template>
    </div>
  </dl>
</template>
