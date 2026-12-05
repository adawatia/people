<script setup lang="ts">
import { parseDate } from '@internationalized/date'
import type { DateValue } from '@internationalized/date'
import { isValidListDateRange } from '~/composables/useListDateRange'
import { datePresets, formatDateEntry, parseDateEntry } from '~/utils/dateEntry'

const props = defineProps<{
  from: string
  to: string
  required?: boolean
  maxDays?: number
  expanded?: boolean
}>()
const emit = defineEmits<{ apply: [from: string, to: string] }>()
const { t } = useI18n()
const draftFrom = ref(props.from)
const draftTo = ref(props.to)
const fromValue = computed(() => parseDateEntry(draftFrom.value))
const toValue = computed(() => parseDateEntry(draftTo.value))
const open = ref(false)
const showEditor = ref(false)
const toggle = useTemplateRef('toggle')
const editorToggle = useTemplateRef('editorToggle')
const panel = useTemplateRef('panel')
const id = useId()
const presets = computed(() => datePresets())
const changed = computed(() => fromValue.value !== props.from || toValue.value !== props.to)
const error = computed(() => {
  const from = fromValue.value
  const to = toValue.value
  if (from === undefined || to === undefined || !isValidListDateRange(from, to)) return t('common.invalidDateRange')
  if (props.required && (!from || !to)) return t('common.bothDatesRequired')
  if (from && to && props.maxDays && (Date.parse(to) - Date.parse(from)) / 86_400_000 > props.maxDays) {
    return t('common.dateRangeLimit', { days: props.maxDays })
  }
  return undefined
})

const calendarRange = computed(() => fromValue.value && toValue.value && fromValue.value <= toValue.value
  ? { start: parseDate(fromValue.value), end: parseDate(toValue.value) }
  : null)

watch(() => [props.from, props.to] as const, ([from, to]) => {
  draftFrom.value = from
  draftTo.value = to
})

function setRange(value: { from: string, to: string }) {
  draftFrom.value = value.from
  draftTo.value = value.to
}

function closeCalendar() {
  open.value = false
  toggle.value?.$el?.focus()
}

async function toggleCalendar() {
  if (open.value) {
    closeCalendar()
    return
  }
  open.value = true
  await nextTick()
  panel.value?.querySelector<HTMLElement>('[data-selected][tabindex="0"], [tabindex="0"]')?.focus()
}

function selectRange(value: { start?: DateValue, end?: DateValue } | null) {
  if (!value?.start || !value.end) return
  setRange({ from: value.start.toString().slice(0, 10), to: value.end.toString().slice(0, 10) })
  closeCalendar()
}

function apply() {
  if (!error.value && fromValue.value !== undefined && toValue.value !== undefined) {
    emit('apply', fromValue.value, toValue.value)
    showEditor.value = false
    nextTick(() => editorToggle.value?.$el?.focus())
  }
}
function onEscape(event: KeyboardEvent) {
  if (!open.value && !showEditor.value) return
  event.preventDefault()
  event.stopPropagation()
  if (open.value) closeCalendar()
  else {
    showEditor.value = false
    draftFrom.value = props.from
    draftTo.value = props.to
    nextTick(() => editorToggle.value?.$el?.focus())
  }
}
</script>

<template>
  <fieldset
    data-list-date-range
    class="min-w-0"
    :aria-describedby="error ? id : undefined"
    @keydown.esc="onEscape"
  >
    <legend class="sr-only">
      {{ t('common.dateRange') }}
    </legend>
    <UButton
      v-if="!props.expanded"
      ref="editorToggle"
      type="button"
      color="neutral"
      variant="outline"
      icon="i-lucide-calendar-range"
      class="min-h-10 max-w-full justify-start text-left"
      :aria-expanded="showEditor"
      @click="showEditor = !showEditor"
    >
      <span class="min-w-0 whitespace-normal">{{ t('common.dateRange') }}: {{ from || to ? `${formatDateEntry(from) || '…'} – ${formatDateEntry(to) || '…'}` : t('common.allDates') }}</span>
    </UButton>
    <div
      v-if="props.expanded || showEditor"
      class="period-range-editor space-y-3"
    >
      <div
        class="period-presets"
        role="group"
        :aria-label="t('common.choosePeriod')"
      >
        <UButton
          v-for="preset in presets"
          :key="preset.key"
          type="button"
          size="sm"
          :color="fromValue === preset.from && toValue === preset.to ? 'primary' : 'neutral'"
          :variant="fromValue === preset.from && toValue === preset.to ? 'soft' : 'outline'"
          :aria-pressed="fromValue === preset.from && toValue === preset.to"
          @click="setRange(preset)"
        >
          {{ t(`common.${preset.key}`) }}
        </UButton>
        <UButton
          ref="toggle"
          type="button"
          icon="i-lucide-calendar-range"
          size="sm"
          color="neutral"
          variant="outline"
          :aria-expanded="open"
          @click="toggleCalendar"
        >
          {{ t('common.openRangeCalendar') }}
        </UButton>
      </div>
      <div
        v-if="open"
        ref="panel"
        class="period-calendar"
      >
        <UCalendar
          range
          :model-value="calendarRange"
          @update:model-value="selectRange"
        />
      </div>
      <div class="period-fields">
        <ListDateEntry
          v-model="draftFrom"
          :label="t('common.fromDate')"
          :calendar="false"
          draft
        />
        <ListDateEntry
          v-model="draftTo"
          :label="t('common.toDate')"
          :calendar="false"
          draft
        />
        <UButton
          type="button"
          color="neutral"
          variant="outline"
          :disabled="Boolean(error) || !changed"
          @click="apply"
        >
          {{ t('common.applyDates') }}
        </UButton>
      </div>
      <p
        v-if="error"
        :id="id"
        class="text-sm text-error"
        role="alert"
      >
        {{ error }}
      </p>
    </div>
  </fieldset>
</template>
