<script setup lang="ts">
import { parseDate } from '@internationalized/date'
import { formatDateEntry, parseDateEntry } from '~/utils/dateEntry'
import type { DatePrecision } from '~/utils/dateEntry'

const props = withDefaults(defineProps<{
  modelValue: string
  label: string
  precision?: DatePrecision
  min?: string
  max?: string
  required?: boolean
  disabled?: boolean
  calendar?: boolean
  draft?: boolean
}>(), { precision: 'date', calendar: true })
const emit = defineEmits<{ 'update:modelValue': [value: string] }>()
const { t } = useI18n()
const toggle = useTemplateRef('toggle')
const calendarPanel = useTemplateRef('calendarPanel')
const hintId = useId()
const open = ref(false)
const edited = ref(false)
const focused = ref(false)
const text = ref(formatDateEntry(props.modelValue, props.precision))
const format = computed(() => ({ date: 'DD/MM/YYYY', month: 'MM/YYYY', year: 'YYYY' }[props.precision]))
const parsed = computed(() => parseDateEntry(text.value, props.precision))
const valid = computed(() => !props.disabled && parsed.value !== undefined && (!props.required || Boolean(parsed.value))
  && (!parsed.value || ((!props.min || parsed.value >= props.min) && (!props.max || parsed.value <= props.max))))

function calendarValue(value?: string) {
  const iso = value && parseDateEntry(value, props.precision)
  if (!iso) return
  return parseDate(props.precision === 'year' ? `${iso}-01-01` : props.precision === 'month' ? `${iso}-01` : iso)
}

watch(() => props.modelValue, (value) => {
  if (edited.value && !value && text.value && !valid.value && !props.draft) return
  if (value !== text.value && value !== parsed.value) text.value = formatDateEntry(value, props.precision)
  if (!value && !text.value) edited.value = false
})

function onInput(value: string) {
  text.value = value
  if (props.draft) emit('update:modelValue', value)
}

function commit() {
  edited.value = true
  if (valid.value && parsed.value !== undefined) {
    const value = parsed.value
    text.value = formatDateEntry(value, props.precision)
    if (value !== props.modelValue) emit('update:modelValue', value)
  } else if (!props.disabled && props.precision === 'date') {
    // Existing request forms validate ISO values. Invalidate their model while an edit is invalid.
    emit('update:modelValue', props.draft ? text.value : '')
  }
}

async function toggleCalendar() {
  if (open.value) {
    closeCalendar()
    return
  }
  open.value = true
  await nextTick()
  calendarPanel.value?.querySelector<HTMLElement>('[data-selected][tabindex="0"], [tabindex="0"]')?.focus()
}

function closeCalendar() {
  open.value = false
  toggle.value?.$el?.focus()
}

function select(value: unknown) {
  if (!value || typeof value !== 'object' || !('calendar' in value)) return
  text.value = formatDateEntry(value.toString().slice(0, props.precision === 'year' ? 4 : props.precision === 'month' ? 7 : 10), props.precision)
  commit()
  closeCalendar()
}
function onEscape(event: KeyboardEvent) {
  if (!open.value) return
  event.preventDefault()
  event.stopPropagation()
  closeCalendar()
}
</script>

<template>
  <div
    class="period-field"
    @keydown.esc="onEscape"
  >
    <UFormField
      :label="label"
      :required="required"
    >
      <div class="min-w-0">
        <UInput
          :model-value="text"
          :placeholder="format"
          :aria-describedby="hintId"
          :aria-invalid="edited && !disabled && !valid"
          :disabled="disabled"
          autocomplete="off"
          autocapitalize="off"
          :spellcheck="false"
          class="w-full min-w-0"
          :ui="{ trailing: 'pe-1' }"
          @update:model-value="onInput"
          @focus="focused = true"
          @blur="focused = false; commit()"
          @keydown.enter.prevent="commit"
        >
          <template
            v-if="calendar"
            #trailing
          >
            <UTooltip :text="t('common.chooseCalendarDate')">
              <UButton
                ref="toggle"
                type="button"
                icon="i-lucide-calendar-days"
                color="neutral"
                variant="link"
                class="min-h-9 min-w-9 justify-center"
                :aria-label="t('common.chooseCalendarDate') + ': ' + label"
                :aria-expanded="open"
                :disabled="disabled"
                @mousedown.prevent
                @click="toggleCalendar"
              />
            </UTooltip>
          </template>
        </UInput>
      </div>
    </UFormField>
    <p
      :id="hintId"
      class="mt-1 text-xs"
      :class="edited && !disabled && !valid ? 'text-error' : 'text-muted'"
      :style="focused || (edited && !disabled && !valid) ? undefined : { position: 'absolute', width: '1px', height: '1px', overflow: 'hidden', clipPath: 'inset(50%)' }"
    >
      {{ edited && !disabled && !valid ? t('common.invalidDateEntry', { format }) : t('common.dateFormatHint', { format }) }}
    </p>
    <div
      v-if="open"
      ref="calendarPanel"
      class="period-calendar"
    >
      <UCalendar
        :type="precision"
        :model-value="calendarValue(parsed)"
        :min-value="calendarValue(min)"
        :max-value="calendarValue(max)"
        @update:model-value="select"
      />
    </div>
  </div>
</template>
