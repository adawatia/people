// @ts-check
import withNuxt from './.nuxt/eslint.config.mjs'
import betterTailwindcss from 'eslint-plugin-better-tailwindcss'
import { getDefaultAttributes } from 'eslint-plugin-better-tailwindcss/api/defaults'

// Explicit classes from mobile-workspace.css stay outside Tailwind layers so
// responsive structural rules can override existing page utility classes.
const workspaceClasses = [
  '^profile-identity$',
  '^profile-avatar$',
  '^profile-summary$',
  '^form-actions$',
  '^list-controls$',
  '^list-controls--inset$',
  '^list-controls--simple$',
  '^list-controls--quick-only$',
  '^list-controls-active$',
  '^list-controls-desktop$',
  '^list-controls-fields$',
  '^list-controls-footer$',
  '^list-controls-quick$',
  '^list-controls-search$',
  '^list-controls-toolbar$',
  '^list-pagination-options$',
  '^list-controls-(chips|chips-label|chip)$',
  '^profile-details-grid$',
  '^profile-details-group$',
  '^profile-detail$',
  '^profile-detail-label$',
  '^profile-detail-value$',
  '^leave-request-fields$',
  '^leave-balance-summary$',
  '^leave-balance-estimate$',
  '^workforce-banner-actions$',
  '^list-pagination-summary$',
  '^mobile-employee-link$',
  '^mobile-record$',
  '^mobile-record-facts$',
  '^mobile-record-heading$',
  '^notification-heading$',
  '^notification-error$',
  '^notification-error-icon$',
  '^notification-error-copy$',
  '^notification-retry$',
  '^organization-profile-card$',
  '^organization-identity$',
  '^organization-logo$',
  '^organization-logo-fallback$',
  '^organization-logo-skeleton$',
  '^organization-copy$',
  '^organization-name$',
  '^organization-code$',
  '^organization-code-value$',
  '^organization-description$',
  '^organization-actions$',
  '^organization-form-(dialog|overlay)$',
  '^(period-(calendar|field|fields|presets|filter|preset-bar|range-editor)|remote-options)$',
  '^pwa-banner(--auth)?$',
  '^people-form-modal$',
  '^platform-desktop-control$',
  '^platform-mobile-brand$',
  '^platform-mobile-links$',
  '^platform-mobile-nav$',
  '^platform-mobile-preferences$',
  '^platform-mobile-preference$',
  '^platform-mobile-preference-value$',
  '^platform-mobile-tab-list$',
  '^platform-mobile-workspace$',
  '^platform-mobile-workspace--label$',
  '^record-card$',
  '^record-card-action-group$',
  '^record-card-actions$',
  '^record-card-body$',
  '^record-card-facts$',
  '^record-card-identity$',
  '^record-card-label$',
  '^record-card-note$',
  '^record-card-person$',
  '^record-card-status$',
  '^record-card-value$',
  '^workforce-banner$',
  '^workforce-details$',
  '^workforce-panel$'
]

export default withNuxt(
  betterTailwindcss.configs['correctness-error'],
  {
    rules: {
      'better-tailwindcss/no-unknown-classes': ['error', { ignore: workspaceClasses }]
    },
    settings: {
      'better-tailwindcss': {
        entryPoint: 'app/assets/css/main.css',
        detectComponentClasses: true,
        attributes: [
          ...getDefaultAttributes(),
          ['^v-bind:ui$', [{ match: 'objectValues' }]]
        ]
      }
    }
  },
  {
    files: ['app/pages/reports/index.vue'],
    rules: {
      // Defined in pages.css outside Tailwind layers so pinned table styles
      // retain precedence over the shared page table defaults.
      'better-tailwindcss/no-unknown-classes': ['error', {
        ignore: [...workspaceClasses, '^people-(matrix-(scroll|table|day)|sticky-(left|right|left-inner)|day-pill|mobile-pill|leave-(emp|type))$']
      }]
    }
  }
)
