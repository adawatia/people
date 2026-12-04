<script setup lang="ts">
const props = defineProps<{
  organizationName: string
  currentLogoUrl?: string | null
  saving: boolean
}>()

const open = defineModel<boolean>('open', { default: false })
const logoInput = defineModel<string>('logoInput', { default: '' })

const emit = defineEmits<{
  save: [value: string | null]
}>()

const { t } = useI18n()
const toast = useToast()
const uploadId = useId()
const logoPreviewBroken = ref(false)

const logoPreviewSrc = computed(() => {
  const trimmed = logoInput.value.trim()
  if (!trimmed) return null
  if (/^https:\/\/.+/i.test(trimmed)) return trimmed
  if (/^\/(?!\/)/.test(trimmed)) return trimmed
  if (/^data:image\/(png|jpeg|jpg|webp);base64,[A-Za-z0-9+/=\s]+$/i.test(trimmed)) return trimmed
  return null
})

watch(logoPreviewSrc, () => {
  logoPreviewBroken.value = false
})

function handleLogoFileChange(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  if (!['image/png', 'image/jpeg', 'image/webp'].includes(file.type)) {
    toast.add({ title: t('organization.branding.invalidFileType'), color: 'warning' })
    input.value = ''
    return
  }
  if (file.size > 250 * 1024) {
    toast.add({ title: t('organization.branding.fileTooLarge'), color: 'warning' })
    input.value = ''
    return
  }
  const reader = new FileReader()
  reader.onload = () => {
    if (typeof reader.result === 'string') {
      logoInput.value = reader.result
    }
    input.value = ''
  }
  reader.onerror = () => {
    toast.add({ title: t('organization.branding.invalidFileType'), color: 'error' })
    input.value = ''
  }
  reader.readAsDataURL(file)
}

function submitLogo() {
  const trimmed = logoInput.value.trim()
  if (trimmed && !logoPreviewSrc.value) {
    toast.add({ title: t('organization.branding.saveError'), description: t('organization.branding.invalidFileType'), color: 'error' })
    return
  }
  emit('save', trimmed || null)
}
</script>

<template>
  <UModal
    v-model:open="open"
    class="organization-form-dialog"
    scrollable
    :transition="false"
    :ui="{ overlay: 'organization-form-overlay' }"
    :title="t('organization.branding.modalTitle')"
    :description="t('organization.branding.modalDescription')"
  >
    <template #body>
      <div class="space-y-4">
        <div class="flex items-center gap-3 rounded-xl border border-[var(--people-border)] bg-[var(--people-canvas)] p-3.5">
          <span class="grid size-12 shrink-0 place-items-center overflow-hidden rounded-xl border border-[var(--people-border)] bg-[var(--people-surface)] text-primary">
            <img
              v-if="logoPreviewSrc && !logoPreviewBroken"
              :src="logoPreviewSrc"
              :alt="props.organizationName || 'Company logo'"
              class="size-full object-contain p-1"
              @error="logoPreviewBroken = true"
            >
            <UIcon
              v-else
              name="i-lucide-building-2"
              class="size-5"
            />
          </span>
          <div class="min-w-0">
            <p class="text-xs font-medium text-muted">
              {{ t('organization.branding.previewLabel') }}
            </p>
            <p class="truncate text-sm font-semibold">
              {{ props.organizationName }}
            </p>
          </div>
        </div>

        <div class="space-y-1.5">
          <label
            :for="uploadId"
            class="block text-sm font-medium"
          >
            {{ t('organization.branding.uploadLabel') }}
          </label>
          <input
            :id="uploadId"
            type="file"
            accept="image/png,image/jpeg,image/webp"
            class="block min-h-11 w-full cursor-pointer rounded-lg border border-[var(--people-border)] bg-[var(--people-canvas)] px-3 py-2 text-xs text-muted file:mr-3 file:cursor-pointer file:rounded-md file:border-0 file:bg-primary file:px-3 file:py-1.5 file:text-xs file:font-semibold file:text-white"
            @change="handleLogoFileChange"
          >
        </div>

        <UFormField :label="t('organization.branding.urlLabel')">
          <UInput
            v-model="logoInput"
            :placeholder="t('organization.branding.urlPlaceholder')"
            class="w-full"
          />
        </UFormField>
      </div>
    </template>
    <template #footer>
      <div class="flex w-full flex-wrap items-center justify-between gap-2">
        <UButton
          v-if="props.currentLogoUrl"
          color="error"
          variant="ghost"
          icon="i-lucide-trash-2"
          :disabled="props.saving"
          @click="emit('save', null)"
        >
          {{ t('organization.branding.removeLogo') }}
        </UButton>
        <div class="ml-auto flex flex-wrap justify-end gap-2">
          <UButton
            color="neutral"
            variant="ghost"
            @click="open = false"
          >
            {{ t('common.cancel') }}
          </UButton>
          <UButton
            icon="i-lucide-check"
            :loading="props.saving"
            :disabled="props.saving"
            @click="submitLogo"
          >
            {{ t('organization.branding.saveLogo') }}
          </UButton>
        </div>
      </div>
    </template>
  </UModal>
</template>
