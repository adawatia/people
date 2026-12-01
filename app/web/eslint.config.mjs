// @ts-check
import withNuxt from './.nuxt/eslint.config.mjs'
import betterTailwindcss from 'eslint-plugin-better-tailwindcss'
import { getDefaultAttributes } from 'eslint-plugin-better-tailwindcss/api/defaults'

export default withNuxt(
  betterTailwindcss.configs['correctness-error'],
  {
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
        ignore: ['^people-(matrix-(scroll|table|day)|sticky-(left|right|left-inner)|day-pill|mobile-pill|leave-(emp|type))$']
      }]
    }
  }
)
