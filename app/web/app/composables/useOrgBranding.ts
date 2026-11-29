import type { Organization } from '#shared/types/organization'

export interface OrgBrandingState {
  name: string
  logoUrl: string | null
  loaded: boolean
}

export function useOrgBranding() {
  const api = useHrmsApi()
  const state = useState<OrgBrandingState>('people-org-branding', () => ({
    name: '',
    logoUrl: null,
    loaded: false
  }))

  function setBranding(org: Pick<Organization, 'name' | 'logo_url'> | null) {
    if (!org) {
      state.value = { name: '', logoUrl: null, loaded: true }
      return
    }
    state.value = {
      name: org.name || '',
      logoUrl: org.logo_url || null,
      loaded: true
    }
  }

  async function refreshBranding() {
    try {
      const org = await api.request<Organization>('org/organization')
      setBranding(org)
    } catch {
      state.value = { ...state.value, loaded: true }
    }
  }

  return {
    branding: state,
    setBranding,
    refreshBranding
  }
}
