<script setup lang="ts">
import type { Organization } from '#shared/types/organization'

const props = defineProps<{
  organization: Organization
  saving: boolean
}>()

const open = defineModel<boolean>('open', { default: false })

export interface OrganizationDetailsPayload {
  name: string
  short_name: string | null
  industry: string | null
  address_line1: string | null
  address_line2: string | null
  city: string | null
  state: string | null
  country: string | null
  postal_code: string | null
  phone: string | null
  email: string | null
  website: string | null
  tax_id: string | null
}

const emit = defineEmits<{
  save: [payload: OrganizationDetailsPayload]
}>()

const form = reactive({
  name: '',
  short_name: '',
  industry: '',
  address_line1: '',
  address_line2: '',
  city: '',
  state: '',
  country: '',
  postal_code: '',
  phone: '',
  email: '',
  website: '',
  tax_id: ''
})

watch(open, (isOpen) => {
  if (!isOpen) return
  form.name = props.organization.name || ''
  form.short_name = props.organization.short_name || ''
  form.industry = props.organization.industry || ''
  form.address_line1 = props.organization.address_line1 || ''
  form.address_line2 = props.organization.address_line2 || ''
  form.city = props.organization.city || ''
  form.state = props.organization.state || ''
  form.country = props.organization.country || ''
  form.postal_code = props.organization.postal_code || ''
  form.phone = props.organization.phone || ''
  form.email = props.organization.email || ''
  form.website = props.organization.website || ''
  form.tax_id = props.organization.tax_id || ''
}, { immediate: true })

const nameError = computed(() => form.name.trim() ? '' : 'Organization name is required.')

const clean = (value: string) => value.trim() || null

function submit() {
  if (nameError.value || props.saving) return
  emit('save', {
    name: form.name.trim(),
    short_name: clean(form.short_name),
    industry: clean(form.industry),
    address_line1: clean(form.address_line1),
    address_line2: clean(form.address_line2),
    city: clean(form.city),
    state: clean(form.state),
    country: clean(form.country),
    postal_code: clean(form.postal_code),
    phone: clean(form.phone),
    email: clean(form.email),
    website: clean(form.website),
    tax_id: clean(form.tax_id)
  })
}
</script>

<template>
  <UModal
    v-model:open="open"
    class="organization-form-dialog"
    scrollable
    :transition="false"
    title="Edit organization details"
    description="Update company profile, address, and contact information."
    :ui="{ overlay: 'organization-form-overlay', content: 'max-w-2xl' }"
  >
    <template #body>
      <form
        id="organization-details-form"
        class="grid gap-4 sm:grid-cols-2"
        @submit.prevent="submit"
      >
        <UFormField
          label="Organization name"
          required
          :error="nameError || undefined"
        >
          <UInput
            v-model="form.name"
            placeholder="e.g. DATLABS"
            class="w-full"
          />
        </UFormField>
        <UFormField label="Organization code">
          <UInput
            v-model="form.short_name"
            placeholder="e.g. DAT"
            class="w-full"
          />
        </UFormField>
        <UFormField label="Industry">
          <UInput
            v-model="form.industry"
            placeholder="e.g. Technology"
            class="w-full"
          />
        </UFormField>
        <UFormField label="Tax ID">
          <UInput
            v-model="form.tax_id"
            placeholder="GSTIN / PAN / Tax ID"
            class="w-full"
          />
        </UFormField>
        <UFormField
          label="Address line 1"
          class="sm:col-span-2"
        >
          <UInput
            v-model="form.address_line1"
            placeholder="Street address"
            class="w-full"
          />
        </UFormField>
        <UFormField
          label="Address line 2"
          class="sm:col-span-2"
        >
          <UInput
            v-model="form.address_line2"
            placeholder="Area, landmark, or suite"
            class="w-full"
          />
        </UFormField>
        <UFormField label="City">
          <UInput
            v-model="form.city"
            placeholder="City"
            class="w-full"
          />
        </UFormField>
        <UFormField label="State">
          <UInput
            v-model="form.state"
            placeholder="State"
            class="w-full"
          />
        </UFormField>
        <UFormField label="Country">
          <UInput
            v-model="form.country"
            placeholder="Country"
            class="w-full"
          />
        </UFormField>
        <UFormField label="Postal code">
          <UInput
            v-model="form.postal_code"
            placeholder="Postal code"
            class="w-full"
          />
        </UFormField>
        <UFormField label="Phone">
          <UInput
            v-model="form.phone"
            placeholder="+91 98765 43210"
            class="w-full"
          />
        </UFormField>
        <UFormField label="Email">
          <UInput
            v-model="form.email"
            type="email"
            placeholder="contact@company.com"
            class="w-full"
          />
        </UFormField>
        <UFormField
          label="Website"
          class="sm:col-span-2"
        >
          <UInput
            v-model="form.website"
            placeholder="company.com"
            class="w-full"
          />
        </UFormField>
      </form>
    </template>
    <template #footer>
      <div class="flex w-full flex-wrap items-center justify-between gap-3">
        <span
          v-if="organization.erp_id"
          class="text-xs text-muted"
        >
          ERP ID: <span class="font-mono">{{ organization.erp_id }}</span>
        </span>
        <div class="ml-auto flex flex-wrap items-center justify-end gap-2">
          <UButton
            color="neutral"
            variant="ghost"
            class="max-sm:min-h-11"
            :disabled="saving"
            @click="open = false"
          >
            Cancel
          </UButton>
          <UButton
            type="submit"
            form="organization-details-form"
            icon="i-lucide-check"
            class="max-sm:min-h-11"
            :loading="saving"
            :disabled="saving || Boolean(nameError)"
          >
            Save details
          </UButton>
        </div>
      </div>
    </template>
  </UModal>
</template>
