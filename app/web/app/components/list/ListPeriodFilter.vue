<script setup lang="ts">
import { datePresets, formatDateEntry } from '~/utils/dateEntry'

const props = defineProps<{ month: string, from: string, to: string, hasRange: boolean, label: string }>()
const emit = defineEmits<{ month: [month: string], range: [from: string, to: string] }>()
const { t } = useI18n()
const editingRange = ref(false)
const rangeId = useId()
const toggle = useTemplateRef('toggle')
const presets = computed(() => datePresets())

function isSelected(preset: { key: string, from: string, to: string }) {
  if (props.hasRange) return props.from === preset.from && props.to === preset.to
  return (preset.key === 'thisMonth' || preset.key === 'lastMonth') && props.month === preset.from.slice(0, 7)
}

function selectPreset(preset: { key: string, from: string, to: string }) {
  if (preset.key === 'thisMonth' || preset.key === 'lastMonth') selectMonth(preset.from.slice(0, 7))
  else {
    emit('range', preset.from, preset.to)
    editingRange.value = false
  }
}

function selectMonth(month: string) {
  if (!month) return
  emit('month', month)
  editingRange.value = false
}

function applyRange(from: string, to: string) {
  emit('range', from, to)
  editingRange.value = false
  nextTick(() => toggle.value?.$el?.focus())
}

watch(() => props.hasRange, () => {
  editingRange.value = false
})
</script>

<template>
  <div class="period-filter">
    <div
      class="period-preset-bar"
      role="group"
      :aria-label="t('common.choosePeriod')"
    >
      <UButton
        v-for="preset in presets"
        :key="preset.key"
        type="button"
        size="sm"
        :color="isSelected(preset) ? 'primary' : 'neutral'"
        :variant="isSelected(preset) ? 'soft' : 'outline'"
        :aria-pressed="isSelected(preset)"
        @click="selectPreset(preset)"
      >
        {{ t(`common.${preset.key}`) }}
      </UButton>
    </div>
    <div class="flex flex-wrap items-end gap-2">
      <ListDateEntry
        v-if="!hasRange"
        :model-value="month"
        :label="label"
        precision="month"
        min="2000-01"
        max="2100-12"
        @update:model-value="selectMonth"
      />
      <span
        v-else
        class="text-sm tabular-nums"
        role="status"
      >
        {{ formatDateEntry(from) }} – {{ formatDateEntry(to) }}
      </span>
      <UButton
        ref="toggle"
        type="button"
        color="neutral"
        variant="outline"
        icon="i-lucide-calendar-range"
        :aria-expanded="editingRange"
        :aria-controls="editingRange ? rangeId : undefined"
        @click="editingRange = !editingRange"
      >
        {{ t('common.customRange') }}
      </UButton>
      <UButton
        v-if="hasRange"
        type="button"
        color="neutral"
        variant="ghost"
        @click="selectMonth(month)"
      >
        {{ t('common.useMonth') }}
      </UButton>
    </div>
    <ListDateRange
      v-if="editingRange"
      :id="rangeId"
      :from="from"
      :to="to"
      required
      expanded
      @apply="applyRange"
    />
  </div>
</template>
