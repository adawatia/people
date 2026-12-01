const securityHeaders = {
  'content-security-policy': `default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; font-src 'self' data:; connect-src 'self'; worker-src 'self'; manifest-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'`,
  'referrer-policy': 'strict-origin-when-cross-origin',
  'x-content-type-options': 'nosniff',
  'x-frame-options': 'DENY',
  'permissions-policy': 'camera=(), microphone=(), geolocation=()'
}

// FastAPI's documentation pages load Swagger/ReDoc from jsDelivr. Keep this
// policy limited to docs HTML; application pages retain the self-only policy.
const apiDocsSecurityHeaders = {
  ...securityHeaders,
  'content-security-policy': `default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://fonts.googleapis.com; img-src 'self' data: https:; font-src 'self' data: https://fonts.gstatic.com; connect-src 'self'; worker-src 'self' blob:; manifest-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'`
}

export default defineNuxtConfig({
  modules: [
    '@nuxt/eslint',
    '@nuxt/ui',
    '@nuxt/icon',
    '@nuxt/image',
    '@nuxtjs/i18n',
    'nuxt-echarts',
    '@vite-pwa/nuxt'
  ],

  devtools: {
    enabled: true
  },

  css: ['~/assets/css/main.css'],

  colorMode: {
    storage: 'cookie'
  },

  runtimeConfig: {
    hrmsApiBase: import.meta.env.NUXT_HRMS_API_BASE || 'http://127.0.0.1:8000',
    // Extra origins allowed to send state-changing requests to the BFF (the
    // request's own host is always accepted). Needed only when the public
    // origin differs from what the BFF sees, e.g. behind a TLS-terminating
    // proxy or an additional hostname.
    hrmsAllowedOrigins: import.meta.env.NUXT_HRMS_ALLOWED_ORIGINS?.split(',').map((entry: string) => entry.trim()).filter(Boolean) || []
  },

  routeRules: {
    '/erp/docs': { headers: apiDocsSecurityHeaders },
    '/erp/redoc': { headers: apiDocsSecurityHeaders },
    '/docs': { headers: apiDocsSecurityHeaders },
    '/redoc': { headers: apiDocsSecurityHeaders },
    '/**': {
      headers: {
        ...securityHeaders,
        ...(import.meta.dev ? {} : { 'strict-transport-security': 'max-age=31536000; includeSubDomains' })
      }
    }
  },

  compatibilityDate: '2026-06-30',

  vite: {
    server: {
      // Cloudflare quick tunnels use a new hostname on each run. Vite applies
      // this list to its dev server; the suffix limits it to that domain.
      allowedHosts: ['.trycloudflare.com']
    }
  },

  // Keep owner-dashboard charts small: only register the chart primitives
  // used by the application. VChart is auto-imported by nuxt-echarts.
  echarts: {
    renderer: ['canvas', 'svg'],
    charts: ['BarChart', 'LineChart', 'PieChart'],
    components: ['GridComponent', 'LegendComponent', 'TooltipComponent', 'DataZoomComponent'],
    features: ['LabelLayout', 'UniversalTransition']
  },

  eslint: {
    config: {
      stylistic: {
        commaDangle: 'never',
        braceStyle: '1tbs'
      }
    }
  },

  i18n: {
    strategy: 'no_prefix',
    defaultLocale: 'en',
    langDir: 'locales',
    locales: [
      { code: 'en', name: 'English', language: 'en-IN', file: 'en.json' },
      { code: 'hi', name: 'हिन्दी', language: 'hi-IN', file: 'hi.json' }
    ],
    detectBrowserLanguage: {
      useCookie: true,
      cookieKey: 'hrms_locale',
      redirectOn: 'root'
    }
  },

  // Installed collections are served locally, matching the self-only CSP.
  // A slow icon request must not fall back to a blocked external API.
  icon: {
    provider: 'server',
    fallbackToApi: false,
    serverBundle: { collections: ['lucide', 'simple-icons'] }
  },

  pwa: {
    registerType: 'prompt',
    manifest: {
      name: 'HR365°',
      short_name: 'HR365°',
      description: 'Calm clarity for everyday work.',
      theme_color: '#1d613a',
      background_color: '#f7f9f7',
      display: 'standalone',
      orientation: 'any',
      start_url: '/',
      scope: '/',
      icons: [
        {
          src: '/icon-192.png',
          sizes: '192x192',
          type: 'image/png',
          purpose: 'any'
        },
        {
          src: '/icon-512.png',
          sizes: '512x512',
          type: 'image/png',
          purpose: 'any'
        },
        {
          src: '/icon-maskable-512.png',
          sizes: '512x512',
          type: 'image/png',
          purpose: 'maskable'
        }
      ]
    },
    workbox: {
      navigateFallback: '/offline.html',
      navigateFallbackDenylist: [/^\/erp(?:\/|$)/, /^\/api\//, /^\/docs$/, /^\/redoc$/, /^\/openapi\.json$/],
      globPatterns: ['**/*.{js,css,html,png,svg,ico,woff2}'],
      runtimeCaching: [
        {
          urlPattern: /^\/api\//,
          handler: 'NetworkOnly'
        },
        {
          urlPattern: /\.(?:png|jpg|jpeg|svg|gif|webp)$/,
          handler: 'StaleWhileRevalidate',
          options: {
            cacheName: 'hr365-media-cache',
            expiration: {
              maxEntries: 60,
              maxAgeSeconds: 30 * 24 * 60 * 60
            }
          }
        }
      ]
    },
    client: {
      installPrompt: true,
      periodicSyncForUpdates: 3600
    },
    devOptions: {
      enabled: false,
      suppressWarnings: true
    }
  }
})
