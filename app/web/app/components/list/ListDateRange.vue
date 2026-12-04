<script setup lang="ts">
import { isValidListDateRange } from '~/composables/useListDateRange'

const props = defineProps<{ from: string, to: string }>()
const emit = defineEmits<{ apply: [from: string, to: string] }>()
const { t } = useI18n()
const draftFrom = ref(props.from)
const draftTo = ref(props.to)
const valid = computed(() => isValidListDateRange(draftFrom.value, draftTo.value))
const changed = computed(() => draftFrom.value !== props.from || draftTo.value !== props.to)

watch(() => [props.from, props.to] as const, ([from, to]) => {
  draftFrom.value = from
  draftTo.value = to
})
</script>

<template>
  <fieldset
    data-list-date-range
    class="flex min-w-0 flex-wrap items-end gap-2"
  >
    <legend class="sr-only">
      {{ t('common.dateRange') }}
    </legend>
    <UFormField :label="t('common.fromDate')">
      <UInput
        v-model="draftFrom"
        type="date"
        class="w-full"
      />
    </UFormField>
    <UFormField :label="t('common.toDate')">
      <UInput
        v-model="draftTo"
        type="date"
        class="w-full"
      />
    </UFormField>
    <UButton
      color="neutral"
      variant="outline"
      :disabled="!valid || !changed"
      @click="emit('apply', draftFrom, draftTo)"
    >
      {{ t('common.applyDates') }}
    </UButton>
    <p
      v-if="!valid"
      class="w-full text-sm text-error"
      role="alert"
    >
      {{ t('common.invalidDateRange') }}
    </p>
  </fieldset>
</template>
