export default defineAppConfig({
  ui: {
    button: { slots: { base: 'max-md:min-h-11' } },
    input: { slots: { base: 'max-md:min-h-11' } },
    select: { slots: { base: 'max-md:min-h-11' } },
    selectMenu: { slots: { base: 'max-md:min-h-11' } },
    modal: { slots: { content: 'max-h-[90dvh]', body: 'overflow-y-auto', close: 'max-md:min-h-11 max-md:min-w-11' } },
    drawer: { slots: { content: 'max-h-[90dvh]', body: 'overflow-y-auto' } },
    colors: {
      primary: 'brand',
      neutral: 'slate',
      success: 'emerald',
      warning: 'amber',
      error: 'rose',
      info: 'sky'
    }
  }
})
